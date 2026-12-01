from django.contrib import messages
from django.core.exceptions import ValidationError
from django.core.paginator import Paginator
from django.db.models import Q
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_http_methods
from catalogos.models import Periodo, Docente, Aula
from inscripcion.models import Alumno, Inscripcion
from .models import Horario
from .forms import HorarioForm
from .services import guardar_horario, eliminar_horario
from usuarios.permisos import grupos_visibles, alumnos_visibles

def homeHorarios(request):
    grupos = grupos_visibles(request.user)
    alumnos = alumnos_visibles(request.user)

    registros = Horario.objects.filter(
        grupo_id__in=grupos.values('pk')
    ).select_related(
        'grupo__materia',
        'grupo__aula',
        'grupo__docente',
        'grupo__periodo'
    )

    periodo, docente, aula, alumno = [
        request.GET.get(campo, '')
        for campo in ('periodo', 'docente', 'aula', 'alumno')
    ]

    grupo = request.GET.get('grupo', '')
    q = request.GET.get('q', '').strip()

    if grupo.isdigit():
        registros = registros.filter(grupo_id=grupo)

    if periodo.isdigit():
        registros = registros.filter(grupo__periodo_id=periodo)

    if docente.isdigit():
        registros = registros.filter(grupo__docente_id=docente)

    if aula.isdigit():
        registros = registros.filter(grupo__aula_id=aula)

    if alumno.isdigit():
        registros = registros.filter(
            grupo_id__in=Inscripcion.objects.filter(
                alumno_id=alumno,
                alumno_id__in=alumnos.values('pk'),
                estado='activa'
            ).values('grupo_id')
        )

    if q:
        registros = registros.filter(
            Q(grupo__nombre__icontains=q) |
            Q(grupo__materia__nombre__icontains=q)
        )

    # Vista semanal de horarios.
    # Organiza los bloques de lunes a domingo.
    semana = [
        {
            'numero': numero,
            'nombre': nombre,
            'bloques': []
        }
        for numero, nombre in Horario.Dia.choices
    ]

    # Conservar todos los bloques de cada día,
    # respetando los filtros y permisos del usuario.
    for bloque in registros:
        semana[bloque.dia - 1]['bloques'].append(bloque)

    filtros = request.GET.copy()
    filtros.pop('page', None)

    return render(request, 'homeHorarios.html', {
        'pagina': Paginator(registros, 30).get_page(
            request.GET.get('page')
        ),
        'semana': semana,
        'grupos': grupos.order_by('nombre'),
        'q': q,
        'grupo_id': grupo,
        'periodo_id': periodo,
        'docente_id': docente,
        'aula_id': aula,
        'alumno_id': alumno,
        'periodos': Periodo.objects.order_by('-fecha_inicio'),
        'docentes': Docente.objects.order_by('nombre'),
        'aulas': Aula.objects.order_by('nombre'),
        'alumnos': alumnos,
        'filtros': filtros.urlencode()
    })

@require_http_methods(['GET', 'POST'])
def crearHorario(request):
    form = HorarioForm(
        request.POST if request.method == 'POST' else None,
        initial={'grupo': request.GET.get('grupo')}
        if request.GET.get('grupo', '').isdigit()
        else None
    )

    if request.method == 'POST' and form.is_valid():
        try:
            guardar_horario(form.instance)
        except ValidationError as error:
            form.add_error(None, error)
        else:
            messages.success(
                request,
                'Bloque de horario registrado.'
            )
            return redirect('homeHorarios')

    return render(request, 'formularioHorario.html', {
        'form': form
    })

@require_http_methods(['GET', 'POST'])
def editarHorario(request, pk):
    registro = get_object_or_404(Horario, pk=pk)

    form = HorarioForm(
        request.POST if request.method == 'POST' else None,
        instance=registro
    )

    if request.method == 'POST' and form.is_valid():
        try:
            guardar_horario(form.instance)
        except ValidationError as error:
            form.add_error(None, error)
        else:
            messages.success(
                request,
                'Horario actualizado después de comprobar los cruces.'
            )
            return redirect('homeHorarios')

    return render(request, 'formularioHorario.html', {
        'form': form,
        'editando': True
    })

@require_http_methods(['GET', 'POST'])
def eliminarHorario(request, pk):
    registro = get_object_or_404(Horario, pk=pk)

    if request.method == 'POST':
        try:
            eliminar_horario(pk)
        except ValidationError as error:
            messages.error(request, ' '.join(error.messages))
            return redirect('homeHorarios')

        messages.success(
            request,
            'Bloque de horario eliminado.'
        )
        return redirect('homeHorarios')

    return render(request, 'eliminarHorario.html', {
        'registro': registro
    })