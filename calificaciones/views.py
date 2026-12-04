from decimal import Decimal, ROUND_HALF_UP
from django.conf import settings
from django.contrib import messages
from django.core.exceptions import ValidationError
from django.core.paginator import Paginator
from django.db.models import Q
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_http_methods
from catalogos.models import Grupo, Periodo
from inscripcion.models import Alumno, Inscripcion
from .models import Calificacion
from .forms import CalificacionForm
from .services import guardar_calificacion
from operaciones.politicas import comprobar_periodo
from usuarios.permisos import (
    inscripciones_visibles,
    grupos_visibles,
    puede_capturar_grupo
)


def base_inscripciones(usuario=None):
    base = (
        inscripciones_visibles(usuario)
        if usuario is not None
        else Inscripcion.objects.all()
    )

    return base.select_related(
        'alumno',
        'grupo__materia',
        'grupo__periodo',
        'calificacion'
    )


def _nota(inscripcion):
    try:
        return inscripcion.calificacion
    except Calificacion.DoesNotExist:
        return None


def resumen_evaluaciones(registros):
    resumen = {
        'total': 0,
        'completas': 0,
        'incompletas': 0,
        'aprobadas': 0,
        'no_aprobadas': 0,
        'canceladas': 0,
        'porcentaje_aprobacion': 0
    }

    for registro in registros:

        # Las inscripciones canceladas no afectan
        # los resultados de las evaluaciones activas.
        if registro.estado != Inscripcion.Estado.ACTIVA:
            resumen['canceladas'] += 1
            continue

        resumen['total'] += 1

        nota = _nota(registro)

        # Un cero es una calificacion valida.
        # Un parcial vacio representa una evaluacion pendiente.
        if nota is None or nota.promedio is None:
            resumen['incompletas'] += 1
            continue

        resumen['completas'] += 1

        if nota.situacion == 'Aprobada':
            resumen['aprobadas'] += 1
        else:
            resumen['no_aprobadas'] += 1

    if resumen['completas'] > 0:
        resumen['porcentaje_aprobacion'] = round(
            resumen['aprobadas'] /
            resumen['completas'] * 100,
            2
        )

    return resumen


def homeCalificaciones(request):
    grupos = grupos_visibles(request.user)

    registros = base_inscripciones(request.user)

    q = request.GET.get('q', '').strip()
    periodo = request.GET.get('periodo', '')
    grupo = request.GET.get('grupo', '')
    estado = request.GET.get('estado', 'activa')

    if q:
        for termino in q.split():
            registros = registros.filter(
                Q(alumno__matricula__icontains=termino) |
                Q(alumno__nombre__icontains=termino) |
                Q(alumno__apellidos__icontains=termino) |
                Q(grupo__nombre__icontains=termino) |
                Q(grupo__materia__nombre__icontains=termino)
            )

    if periodo.isdigit():
        registros = registros.filter(
            grupo__periodo_id=periodo
        )

    if grupo.isdigit():
        registros = registros.filter(grupo_id=grupo)

    if estado in Inscripcion.Estado.values:
        registros = registros.filter(estado=estado)

    # Resumen de evaluaciones.
    # Se conservan los permisos y filtros existentes.
    registros_resumen = registros.filter(
        grupo_id__in=grupos.values('pk')
    )

    resumen = resumen_evaluaciones(registros_resumen)

    # Organizar los resultados por grupo.
    registros_por_grupo = {}

    for registro in registros_resumen:
        grupo_pk = registro.grupo_id

        if grupo_pk not in registros_por_grupo:
            registros_por_grupo[grupo_pk] = {
                'grupo': registro.grupo,
                'registros': []
            }

        registros_por_grupo[grupo_pk]['registros'].append(
            registro
        )

    resumen_grupos = []

    for datos in registros_por_grupo.values():
        resumen_grupos.append({
            'grupo': datos['grupo'],
            'resumen': resumen_evaluaciones(
                datos['registros']
            )
        })

    resumen_grupos.sort(
        key=lambda fila: fila['grupo'].nombre
    )

    filtros = request.GET.copy()
    filtros.pop('page', None)

    pagina = Paginator(
        registros.order_by(
            'grupo__nombre',
            'alumno__apellidos',
            'pk'
        ),
        20
    ).get_page(request.GET.get('page'))

    for fila in pagina:
        fila.puede_capturar = puede_capturar_grupo(
            request.user,
            fila.grupo
        )

    return render(request, 'homeCalificaciones.html', {
        'pagina': pagina,
        'q': q,
        'periodo_id': periodo,
        'grupo_id': grupo,
        'estado': estado,
        'periodos': Periodo.objects.order_by('-fecha_inicio'),
        'grupos': grupos.order_by('nombre'),
        'filtros': filtros.urlencode(),
        'minima': settings.CALIFICACION_MINIMA_APROBATORIA,
        'resumen': resumen,
        'resumen_grupos': resumen_grupos
    })


@require_http_methods(['GET', 'POST'])
def capturarCalificacion(request, pk):
    inscripcion = get_object_or_404(
        base_inscripciones(request.user).select_related(
            'grupo__docente'
        ),
        pk=pk
    )

    if inscripcion.estado != Inscripcion.Estado.ACTIVA:
        messages.info(
            request,
            'La inscripción está cancelada. Puedes consultar '
            'sus resultados en el historial académico.'
        )
        return redirect(
            'historialAcademico',
            pk=inscripcion.alumno_id
        )

    registro = _nota(inscripcion)

    form = CalificacionForm(
        request.POST if request.method == 'POST' else None,
        instance=registro
    )

    if request.method == 'POST' and form.is_valid():
        try:
            guardar_calificacion(
                inscripcion.pk,
                form.cleaned_data,
                form.cleaned_data['version_esperada'],
                form.cleaned_data.get('motivo', '')
            )
        except ValidationError as error:
            form.add_error(None, error)
        else:
            messages.success(
                request,
                'Calificaciones guardadas. '
                'El historial académico está actualizado.'
            )
            return redirect(
                'historialAcademico',
                pk=inscripcion.alumno_id
            )

    solo_consulta = False

    try:
        comprobar_periodo(
            inscripcion.grupo.periodo,
            'calificacion',
            inscripcion.pk
        )
    except ValidationError:
        solo_consulta = True

    return render(request, 'capturarCalificacion.html', {
        'form': form,
        'solo_consulta': solo_consulta,
        'registro': inscripcion,
        'editando': bool(registro),
        'cambios': registro.cambios.all()[:10] if registro else [],
        'minima': settings.CALIFICACION_MINIMA_APROBATORIA
    })


def historialAcademico(request, pk):
    alumno = get_object_or_404(
        Alumno.objects.select_related('plan__carrera'),
        pk=pk
    )

    registros = base_inscripciones(request.user).filter(
        alumno=alumno
    )

    periodo = request.GET.get('periodo', '')

    if periodo.isdigit():
        registros = registros.filter(
            grupo__periodo_id=periodo
        )

    registros = list(
        registros.order_by(
            '-grupo__periodo__fecha_inicio',
            'grupo__materia__nombre',
            'pk'
        )
    )

    promedios = []
    aprobadas = pendientes = no_aprobadas = 0

    for registro in registros:

        registro.puede_capturar = puede_capturar_grupo(
            request.user,
            registro.grupo
        )

        if registro.estado != Inscripcion.Estado.ACTIVA:
            continue

        nota = _nota(registro)

        if not nota or nota.promedio is None:
            pendientes += 1

        else:
            promedios.append(nota.promedio)

            if nota.situacion == 'Aprobada':
                aprobadas += 1
            else:
                no_aprobadas += 1

    promedio = (
        (sum(promedios) / Decimal(len(promedios))).quantize(
            Decimal('0.01'),
            rounding=ROUND_HALF_UP
        )
        if promedios else None
    )

    return render(request, 'historialAcademico.html', {
        'alumno': alumno,
        'registros': registros,
        'promedio': promedio,
        'aprobadas': aprobadas,
        'no_aprobadas': no_aprobadas,
        'pendientes': pendientes,
        'periodo_id': periodo,
        'periodos': Periodo.objects.filter(
            grupo__inscripciones__alumno=alumno
        ).distinct().order_by('-fecha_inicio'),
        'minima': settings.CALIFICACION_MINIMA_APROBATORIA
    })


def historialCambios(request, pk):
    registro = get_object_or_404(
        base_inscripciones(request.user),
        pk=pk
    )

    nota = _nota(registro)
    cambios = nota.cambios.all() if nota else []

    return render(request, 'historialCambios.html', {
        'registro': registro,
        'pagina': Paginator(cambios, 20).get_page(
            request.GET.get('page')
        )
    })