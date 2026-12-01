from django.contrib import messages
from django.core.exceptions import ValidationError
from django.core.paginator import Paginator
from django.db.models import Count, Q
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone
from django.views.decorators.http import require_http_methods
from catalogos.models import Grupo
from inscripcion.models import Alumno, Inscripcion
from .models import JornadaAsistencia, RegistroAsistencia
from .forms import FiltroAsistenciaForm, CabeceraAsistenciaForm, ListaAsistenciaFormSet
from .services import lista_inscritos, guardar_lista, resumen
from operaciones.politicas import comprobar_periodo
from usuarios.permisos import grupos_visibles,inscripciones_visibles


def homeAsistencia(request):
    form = FiltroAsistenciaForm(request.GET if request.GET else {'fecha': timezone.localdate()})
    grupos = Grupo.objects.none()
    fecha = timezone.localdate()
    if form.is_valid():
        fecha = form.cleaned_data['fecha']
        grupos = grupos_visibles(request.user).select_related('materia', 'periodo', 'docente').filter(periodo__fecha_inicio__lte=fecha, periodo__fecha_fin__gte=fecha).filter(Q(horarios__dia=fecha.isoweekday()) | Q(horarios__isnull=True)).distinct().order_by('nombre')
        if form.cleaned_data.get('periodo'): grupos = grupos.filter(periodo=form.cleaned_data['periodo'])
        if form.cleaned_data.get('q'):
            q = form.cleaned_data['q']
            grupos = grupos.filter(Q(nombre__icontains=q) | Q(materia__nombre__icontains=q))
    pagina = Paginator(grupos, 20).get_page(request.GET.get('page'))
    jornadas = {j.grupo_id: j for j in JornadaAsistencia.objects.filter(fecha=fecha, grupo_id__in=[g.pk for g in pagina]).prefetch_related('registros')}
    for grupo in pagina:
        grupo.jornada = jornadas.get(grupo.pk)
        grupo.resumen = resumen(grupo.jornada.registros.all()) if grupo.jornada else None
        grupo.nuevos_sin_capturar = max(0, len(lista_inscritos(grupo, fecha, grupo.jornada)) - grupo.resumen['total']) if grupo.jornada else 0
    filtros = request.GET.copy(); filtros.pop('page', None)
    return render(request, 'homeAsistencia.html', {'form': form, 'pagina': pagina, 'fecha': fecha, 'filtros': filtros.urlencode()})


@require_http_methods(['GET', 'POST'])
def capturarAsistencia(request, pk):
    grupo = get_object_or_404(Grupo.objects.select_related('materia', 'periodo', 'docente'), pk=pk)
    fecha_form = FiltroAsistenciaForm({'fecha': request.GET.get('fecha', timezone.localdate().isoformat())})
    if not fecha_form.is_valid():
        return render(request, 'fechaAsistenciaInvalida.html', {'form': fecha_form, 'grupo': grupo}, status=400)
    fecha = fecha_form.cleaned_data['fecha']
    jornada = JornadaAsistencia.objects.filter(grupo=grupo, fecha=fecha).first()
    if not jornada:
        try:
            JornadaAsistencia(grupo=grupo, fecha=fecha).clean()
        except ValidationError as error:
            return render(request, 'fechaAsistenciaInvalida.html', {'errores': error.messages, 'grupo': grupo}, status=400)
    inscripciones = lista_inscritos(grupo, fecha, jornada)
    existentes = {r.inscripcion_id: r for r in jornada.registros.all()} if jornada else {}
    inicial = [{'inscripcion': r.pk, 'estado': existentes[r.pk].estado if r.pk in existentes else 'pendiente', 'observacion': existentes[r.pk].observacion if r.pk in existentes else ''} for r in inscripciones]
    data = request.POST if request.method == 'POST' else None
    form = CabeceraAsistenciaForm(data, initial={'version': jornada.version if jornada else 0, 'observaciones': jornada.observaciones if jornada else ''})
    formset = ListaAsistenciaFormSet(data, initial=inicial, prefix='alumnos')
    if request.method == 'POST':
        validos = form.is_valid()
        validas_filas = formset.is_valid()
        if validos and validas_filas:
            try:
                jornada = guardar_lista(grupo, fecha, formset.cleaned_data, form.cleaned_data['version'], form.cleaned_data.get('observaciones', ''), form.cleaned_data.get('motivo', ''))
            except ValidationError as error:
                form.add_error(None, error.messages)
            else:
                messages.success(request, 'Lista de asistencia guardada. Los alumnos pendientes conservan ese estado.')
                return redirect(reverse('detalleAsistencia', args=[jornada.pk]))
    # Labels follow submitted IDs to avoid mislabelling rows if the roster changed.
    ids = []
    for fila in formset:
        valor = str(fila['inscripcion'].value())
        if valor.isdigit(): ids.append(int(valor))
    etiquetas = {r.pk:r for r in Inscripcion.objects.filter(grupo=grupo, pk__in=ids).select_related('alumno')}
    filas = [{'form': fila, 'inscripcion': etiquetas.get(int(str(fila['inscripcion'].value()))) if str(fila['inscripcion'].value()).isdigit() else None} for fila in formset]
    solo_consulta=False
    try: comprobar_periodo(grupo.periodo,'asistencia',jornada.pk if jornada else None)
    except ValidationError: solo_consulta=True
    return render(request, 'capturarAsistencia.html', {'grupo': grupo, 'solo_consulta':solo_consulta, 'fecha': fecha, 'jornada': jornada, 'form': form, 'formset': formset, 'filas': filas})


def detalleAsistencia(request, pk):
    jornada = get_object_or_404(JornadaAsistencia.objects.select_related('grupo__materia', 'grupo__periodo', 'grupo__docente'), pk=pk)
    registros = jornada.registros.select_related('inscripcion__alumno')
    pagina = Paginator(jornada.cambios.all(), 10).get_page(request.GET.get('page'))
    alumnos = {r.inscripcion_id: str(r.inscripcion.alumno) for r in registros}
    estados = dict(RegistroAsistencia.Estado.choices)
    for cambio in pagina:
        cambio.filas = [{'alumno': alumnos.get(fila['inscripcion'], f'Inscripción {fila["inscripcion"]}'), 'estado': estados.get(fila['estado'], fila['estado']), 'observacion': fila.get('observacion', '')} for fila in cambio.datos.get('registros', [])]
    return render(request, 'detalleAsistencia.html', {'jornada': jornada, 'registros': registros, 'resumen': resumen(registros), 'pagina': pagina})


def asistenciaAlumno(request, pk):
    alumno = get_object_or_404(Alumno, pk=pk)
    registros = RegistroAsistencia.objects.filter(inscripcion__alumno=alumno,inscripcion_id__in=inscripciones_visibles(request.user).values('pk')).select_related('jornada__grupo__materia', 'jornada__grupo__periodo')
    return render(request, 'asistenciaAlumno.html', {'alumno': alumno, 'resumen': resumen(registros), 'pagina': Paginator(registros.order_by('-jornada__fecha', 'jornada__grupo__nombre', 'pk'), 30).get_page(request.GET.get('page'))})
