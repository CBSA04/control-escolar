from django.contrib import messages
from django.core.exceptions import ValidationError
from django.core.paginator import Paginator
from django.db import IntegrityError, transaction
from django.db.models import Count, Q
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_http_methods
from django.utils import timezone
from catalogos.models import Docente, Periodo
from horarios.services import bloquear_agenda
from .models import AsignacionTutoria, SesionTutoria
from .forms import AsignacionTutoriaForm, SesionTutoriaForm
from .services import guardar_asignacion, guardar_sesion
from usuarios.permisos import perfil,rol,es_gestor


def homeTutoria(request):
    asignaciones = AsignacionTutoria.objects.select_related('alumno', 'docente', 'periodo').annotate(total_sesiones=Count('sesiones'))
    p=perfil(request.user)
    if not es_gestor(request.user):
        asignaciones=asignaciones.filter(alumno_id=p.alumno_id) if rol(request.user)=='alumno' else asignaciones.filter(docente_id=p.docente_id)
    sesiones_visibles=SesionTutoria.objects.filter(asignacion__in=asignaciones)
    q, periodo, docente, estado = [request.GET.get(campo, '').strip() for campo in ('q', 'periodo', 'docente', 'estado')]
    if q:
        for termino in q.split():
            asignaciones = asignaciones.filter(Q(alumno__matricula__icontains=termino) | Q(alumno__nombre__icontains=termino) | Q(alumno__apellidos__icontains=termino))
    if periodo.isdigit(): asignaciones = asignaciones.filter(periodo_id=periodo)
    if docente.isdigit(): asignaciones = asignaciones.filter(docente_id=docente)
    if estado in AsignacionTutoria.Estado.values: asignaciones = asignaciones.filter(estado=estado)
    filtros = request.GET.copy()
    filtros.pop('page', None)
    return render(request, 'homeTutoria.html', {'pagina': Paginator(asignaciones.order_by('alumno__apellidos', 'pk'), 20).get_page(request.GET.get('page')), 'q': q, 'periodo_id': periodo, 'docente_id': docente, 'estado': estado, 'estados': AsignacionTutoria.Estado.choices, 'periodos': Periodo.objects.order_by('-fecha_inicio'), 'docentes': Docente.objects.order_by('nombre'), 'filtros': filtros.urlencode(), 'total_activas': asignaciones.filter(estado='activa').count(), 'total_programadas': sesiones_visibles.filter(estado='programada').count(), 'total_realizadas': sesiones_visibles.filter(estado='realizada').count(), 'total_vencidas': sesiones_visibles.filter(estado='programada', fecha__lt=timezone.now()).count()})


@require_http_methods(['GET', 'POST'])
def crearAsignacion(request):
    form = AsignacionTutoriaForm(request.POST if request.method == 'POST' else None)
    if request.method == 'POST' and form.is_valid():
        try:
            asignacion = guardar_asignacion(form.instance)
        except ValidationError as error:
            form.add_error(None, error)
        else:
            messages.success(request, 'Tutor asignado. Ahora puedes programar la primera sesión.')
            return redirect('detalleTutoria', pk=asignacion.pk)
    return render(request, 'formularioAsignacion.html', {'form': form})


@require_http_methods(['GET', 'POST'])
def editarAsignacion(request, pk):
    asignacion = get_object_or_404(AsignacionTutoria, pk=pk)
    form = AsignacionTutoriaForm(request.POST if request.method == 'POST' else None, instance=asignacion)
    if request.method == 'POST' and form.is_valid():
        try:
            guardar_asignacion(form.instance)
        except ValidationError as error:
            form.add_error(None, error)
        else:
            messages.success(request, 'Asignación actualizada.')
            return redirect('detalleTutoria', pk=pk)
    return render(request, 'formularioAsignacion.html', {'form': form, 'editando': True})


def detalleTutoria(request, pk):
    asignacion = get_object_or_404(AsignacionTutoria.objects.select_related('alumno', 'docente', 'periodo'), pk=pk)
    sesiones = asignacion.sesiones.all()
    return render(request, 'detalleTutoria.html', {'asignacion': asignacion, 'pagina': Paginator(sesiones, 20).get_page(request.GET.get('page'))})


@require_http_methods(['GET', 'POST'])
def crearSesion(request, pk):
    asignacion = get_object_or_404(AsignacionTutoria.objects.select_related('alumno', 'docente', 'periodo'), pk=pk)
    if asignacion.estado != 'activa':
        messages.info(request, 'La asignación está finalizada. Su historial permanece disponible para consulta.')
        return redirect('detalleTutoria', pk=pk)
    registro = SesionTutoria(asignacion=asignacion)
    form = SesionTutoriaForm(request.POST if request.method == 'POST' else None, instance=registro)
    if request.method == 'POST' and form.is_valid():
        try:
            registro = guardar_sesion(form.instance, form.cleaned_data['version_esperada'])
        except ValidationError as error:
            form.add_error(None, error)
        else:
            messages.success(request, 'Sesión de tutoría registrada.')
            return redirect('detalleSesion', pk=registro.pk)
    return render(request, 'formularioSesion.html', {'form': form, 'asignacion': asignacion})


@require_http_methods(['GET', 'POST'])
def editarSesion(request, pk):
    registro = get_object_or_404(SesionTutoria.objects.select_related('asignacion__alumno', 'asignacion__docente', 'asignacion__periodo'), pk=pk)
    if registro.asignacion.estado != 'activa':
        messages.info(request, 'La asignación está finalizada. La sesión se conserva para consulta.')
        return redirect('detalleSesion', pk=pk)
    form = SesionTutoriaForm(request.POST if request.method == 'POST' else None, instance=registro)
    if request.method == 'POST' and form.is_valid():
        try:
            guardar_sesion(form.instance, form.cleaned_data['version_esperada'])
        except ValidationError as error:
            form.add_error(None, error)
        else:
            messages.success(request, 'Sesión actualizada. La versión anterior permanece en el historial.')
            return redirect('detalleSesion', pk=pk)
    return render(request, 'formularioSesion.html', {'form': form, 'asignacion': registro.asignacion, 'editando': True})


def detalleSesion(request, pk):
    sesion = get_object_or_404(SesionTutoria.objects.select_related('asignacion__alumno', 'asignacion__docente', 'asignacion__periodo'), pk=pk)
    return render(request, 'detalleSesion.html', {'sesion': sesion, 'pagina': Paginator(sesion.cambios.all(), 20).get_page(request.GET.get('page'))})
