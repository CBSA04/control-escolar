from django import forms
from django.contrib import messages
from django.core.exceptions import ValidationError
from django.core.paginator import Paginator
from django.db import IntegrityError, transaction
from django.db.models import Count, F, Q
from django.db.models.deletion import ProtectedError
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_http_methods
from catalogos.models import Plan, Periodo, Grupo
from .models import Alumno, Inscripcion, MovimientoInscripcion
from .forms import AlumnoForm, InscripcionForm
from .services import inscribir, cancelar
from usuarios.permisos import inscripciones_visibles


def homeInscripcion(request):
    return render(request, 'homeInscripcion.html', {
        'alumnos_total': Alumno.objects.count(),
        'alumnos_activos': Alumno.objects.filter(estado='activo').count(),
        'inscripciones_activas': Inscripcion.objects.filter(estado='activa').count(),
        'grupos_activos': Grupo.objects.filter(periodo__activo=True).count(),
        'recientes': Inscripcion.objects.select_related('alumno', 'grupo__materia', 'grupo__periodo')[:6],
    })


def listarAlumnos(request):
    alumnos = Alumno.objects.select_related('plan__carrera').annotate(total_inscripciones=Count('inscripciones', filter=Q(inscripciones__estado='activa')))
    q = request.GET.get('q', '').strip()
    estado = request.GET.get('estado', '')
    plan = request.GET.get('plan', '')
    if q:
        for termino in q.split():
            alumnos = alumnos.filter(Q(matricula__icontains=termino) | Q(nombre__icontains=termino) | Q(apellidos__icontains=termino))
    if estado in Alumno.Estado.values:
        alumnos = alumnos.filter(estado=estado)
    if plan.isdigit():
        alumnos = alumnos.filter(plan_id=plan)
    return render(request, 'listarAlumnos.html', {'pagina': Paginator(alumnos.order_by('apellidos', 'nombre', 'pk'), 20).get_page(request.GET.get('page')), 'q': q, 'estado': estado, 'plan_id': plan, 'estados': Alumno.Estado.choices, 'planes': Plan.objects.select_related('carrera').order_by('nombre'), 'filtros': _filtros(request)})


def _filtros(request):
    query = request.GET.copy()
    query.pop('page', None)
    return query.urlencode()


@require_http_methods(['GET', 'POST'])
def crearAlumnos(request):
    form = AlumnoForm(request.POST if request.method == 'POST' else None)
    if request.method == 'POST' and form.is_valid():
        try:
            with transaction.atomic():
                alumno = form.save()
        except IntegrityError:
            form.add_error('matricula', 'La matrícula ya está registrada. Usa otra matrícula.')
        else:
            messages.success(request, 'Alumno registrado. Ya puedes inscribirlo a un grupo.')
            return redirect('detalleAlumno', pk=alumno.pk)
    return render(request, 'formularioAlumno.html', {'form': form})


@require_http_methods(['GET', 'POST'])
def editarAlumnos(request, pk):
    alumno = get_object_or_404(Alumno, pk=pk)
    form = AlumnoForm(request.POST if request.method == 'POST' else None, instance=alumno)
    if request.method == 'POST' and form.is_valid():
        try:
            with transaction.atomic():
                Alumno.objects.filter(pk=pk).update(semestre=F('semestre'))
                form.instance.full_clean()
                form.save()
        except ValidationError as error:
            form.add_error(None, error)
        except IntegrityError:
            form.add_error('matricula', 'La matrícula ya está registrada. Usa otra matrícula.')
        else:
            messages.success(request, 'Datos del alumno actualizados.')
            return redirect('detalleAlumno', pk=pk)
    return render(request, 'formularioAlumno.html', {'form': form, 'editando': True})


def detalleAlumno(request, pk):
    alumno = get_object_or_404(Alumno.objects.select_related('plan__carrera'), pk=pk)
    inscripciones = inscripciones_visibles(request.user).filter(alumno=alumno).select_related('grupo__materia', 'grupo__periodo', 'grupo__docente', 'grupo__aula')
    movimientos = MovimientoInscripcion.objects.filter(inscripcion__alumno=alumno,inscripcion_id__in=inscripciones_visibles(request.user).values('pk')).select_related('inscripcion__grupo')
    return render(request, 'detalleAlumno.html', {'alumno': alumno, 'inscripciones': inscripciones, 'activas': inscripciones.filter(estado='activa').count(), 'movimientos': Paginator(movimientos, 20).get_page(request.GET.get('page'))})


@require_http_methods(['GET', 'POST'])
def eliminarAlumnos(request, pk):
    alumno = get_object_or_404(Alumno, pk=pk)
    if request.method == 'POST':
        try:
            alumno.delete()
        except ProtectedError:
            messages.error(request, 'Este alumno tiene historial de inscripciones y no puede eliminarse. Conserva su historial; cancela sus inscripciones activas y cambia su estado académico a Baja si corresponde.')
        else:
            messages.success(request, 'Alumno eliminado.')
            return redirect('listarAlumnos')
    return render(request, 'eliminarAlumno.html', {'registro': alumno})


def listarInscripciones(request):
    registros = Inscripcion.objects.select_related('alumno', 'grupo__materia', 'grupo__periodo')
    q = request.GET.get('q', '').strip()
    estado = request.GET.get('estado', '')
    periodo = request.GET.get('periodo', '')
    grupo = request.GET.get('grupo', '')
    if grupo.isdigit():
        registros = registros.filter(grupo_id=grupo)
    if q:
        for termino in q.split():
            registros = registros.filter(Q(alumno__matricula__icontains=termino) | Q(alumno__nombre__icontains=termino) | Q(alumno__apellidos__icontains=termino) | Q(grupo__nombre__icontains=termino) | Q(grupo__materia__nombre__icontains=termino))
    if estado in Inscripcion.Estado.values:
        registros = registros.filter(estado=estado)
    if periodo.isdigit():
        registros = registros.filter(grupo__periodo_id=periodo)
    return render(request, 'listarInscripciones.html', {'pagina': Paginator(registros, 20).get_page(request.GET.get('page')), 'q': q, 'estado': estado, 'periodo_id': periodo, 'grupo_id': grupo, 'estados': Inscripcion.Estado.choices, 'periodos': Periodo.objects.order_by('-fecha_inicio'), 'filtros': _filtros(request)})


def crearInscripcion(request):
    alumno_id = request.GET.get('alumno', '')
    if alumno_id.isdigit():
        alumno = get_object_or_404(Alumno, pk=alumno_id)
        return redirect('inscribirAlumno', pk=alumno.pk)
    return render(request, 'seleccionarAlumno.html', {'alumnos': Alumno.objects.filter(estado='activo').order_by('apellidos', 'nombre')})


@require_http_methods(['GET', 'POST'])
def inscribirAlumno(request, pk):
    alumno = get_object_or_404(Alumno.objects.select_related('plan__carrera'), pk=pk)
    if alumno.estado != Alumno.Estado.ACTIVO:
        messages.error(request, 'Solo se pueden inscribir alumnos activos.')
        return redirect('detalleAlumno', pk=pk)
    form = InscripcionForm(request.POST if request.method == 'POST' else None, alumno=alumno)
    if request.method == 'POST' and form.is_valid():
        try:
            inscribir(alumno.pk, form.cleaned_data['grupo'].pk)
        except ValidationError as error:
            form.add_error('grupo', error)
        except IntegrityError:
            form.add_error('grupo', 'La inscripción ya fue registrada. Revisa el historial del alumno.')
        else:
            messages.success(request, 'Inscripción confirmada. El lugar del alumno quedó registrado.')
            return redirect('detalleAlumno', pk=pk)
    return render(request, 'formularioInscripcion.html', {'form': form, 'alumno': alumno})


class CancelacionForm(forms.Form):
    motivo = forms.CharField(label='Motivo de cancelación', max_length=250, widget=forms.Textarea(attrs={'class': 'form-control', 'rows': 3, 'placeholder': 'Explica brevemente el motivo de la cancelación.'}))


@require_http_methods(['GET', 'POST'])
def cancelarInscripcion(request, pk):
    registro = get_object_or_404(Inscripcion.objects.select_related('alumno', 'grupo__materia', 'grupo__periodo'), pk=pk)
    if registro.estado == Inscripcion.Estado.CANCELADA:
        messages.info(request, 'La inscripción ya está cancelada.')
        return redirect('detalleAlumno', pk=registro.alumno_id)
    form = CancelacionForm(request.POST if request.method == 'POST' else None)
    if request.method == 'POST' and form.is_valid():
        try:
            cancelar(registro.pk, form.cleaned_data['motivo'])
        except ValidationError as error:
            form.add_error(None, error)
        else:
            messages.success(request, 'Inscripción cancelada. El lugar volvió a estar disponible.')
            return redirect('detalleAlumno', pk=registro.alumno_id)
    return render(request, 'cancelarInscripcion.html', {'registro': registro, 'form': form})
