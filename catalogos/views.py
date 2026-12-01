from django.contrib import messages
from django.db import transaction
from django.db.models import Count, Q, F
from django.db.models.deletion import ProtectedError
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_http_methods
from catalogos.models import Carrera, Plan, Materia, Docente, Aula, Periodo, Grupo
from usuarios.permisos import grupos_visibles
from catalogos.forms import CarreraForm, PlanForm, MateriaForm, DocenteForm, AulaForm, PeriodoForm, GrupoForm


def homeCatalogos(request):
    catalogos = [
        {'titulo': 'Carreras', 'descripcion': 'Oferta de carreras y duración de los programas.', 'url': 'listarCarreras', 'total': Carrera.objects.count()},
        {'titulo': 'Planes de estudio', 'descripcion': 'Planes de estudio vinculados a cada carrera.', 'url': 'listarPlanes', 'total': Plan.objects.count()},
        {'titulo': 'Materias', 'descripcion': 'Asignaturas, semestres y créditos de cada plan.', 'url': 'listarMaterias', 'total': Materia.objects.count()},
        {'titulo': 'Docentes', 'descripcion': 'Directorio de docentes y sus especialidades.', 'url': 'listarDocentes', 'total': Docente.objects.count()},
        {'titulo': 'Aulas', 'descripcion': 'Espacios disponibles y capacidad de cada aula.', 'url': 'listarAulas', 'total': Aula.objects.count()},
        {'titulo': 'Grupos', 'descripcion': 'Grupos que reúnen materia, docente, aula y periodo.', 'url': 'listarGrupos', 'total': Grupo.objects.count()},
        {'titulo': 'Periodos escolares', 'descripcion': 'Fechas y estado de los periodos escolares.', 'url': 'listarPeriodos', 'total': Periodo.objects.count()},
    ]
    return render(request, 'homeCatalogos.html', {'catalogos': catalogos})


def listarCarreras(request):
    carreras = Carrera.objects.all().order_by("clave")
    return render(request, 'listarCarreras.html', {'carreras': carreras})


@require_http_methods(['GET', 'POST'])
def crearCarreras(request):
    form = CarreraForm(request.POST if request.method == 'POST' else None)
    if request.method == 'POST' and form.is_valid():
        form.save()
        messages.success(request, 'Registro creado correctamente.')
        return redirect('listarCarreras')
    return render(request, 'crearCarrera.html', {'form': form, 'editando': False})


@require_http_methods(['GET', 'POST'])
def editarCarreras(request, pk):
    registro = get_object_or_404(Carrera, pk=pk)
    form = CarreraForm(request.POST if request.method == 'POST' else None, instance=registro)
    if request.method == 'POST' and form.is_valid():
        form.save()
        messages.success(request, 'Registro actualizado correctamente.')
        return redirect('listarCarreras')
    return render(request, 'crearCarrera.html', {'form': form, 'editando': True})


@require_http_methods(['GET', 'POST'])
def eliminarCarreras(request, pk):
    registro = get_object_or_404(Carrera, pk=pk)
    if request.method == 'POST':
        try:
            registro.delete()
        except ProtectedError:
            messages.error(request, 'No se puede eliminar este registro porque tiene registros relacionados. Reasígnalos o elimínalos primero.')
        else:
            messages.success(request, 'Registro eliminado correctamente.')
            return redirect('listarCarreras')
    return render(request, 'eliminarCarreras.html', {'registro': registro})


def listarPlanes(request):
    planes = Plan.objects.select_related("carrera").order_by("clave")
    return render(request, 'listarPlanes.html', {'planes': planes})


@require_http_methods(['GET', 'POST'])
def crearPlanes(request):
    form = PlanForm(request.POST if request.method == 'POST' else None)
    if request.method == 'POST' and form.is_valid():
        form.save()
        messages.success(request, 'Registro creado correctamente.')
        return redirect('listarPlanes')
    return render(request, 'crearPlan.html', {'form': form, 'editando': False})


@require_http_methods(['GET', 'POST'])
def editarPlanes(request, pk):
    registro = get_object_or_404(Plan, pk=pk)
    form = PlanForm(request.POST if request.method == 'POST' else None, instance=registro)
    if request.method == 'POST' and form.is_valid():
        form.save()
        messages.success(request, 'Registro actualizado correctamente.')
        return redirect('listarPlanes')
    return render(request, 'crearPlan.html', {'form': form, 'editando': True})


@require_http_methods(['GET', 'POST'])
def eliminarPlanes(request, pk):
    registro = get_object_or_404(Plan, pk=pk)
    if request.method == 'POST':
        try:
            registro.delete()
        except ProtectedError:
            messages.error(request, 'No se puede eliminar este registro porque tiene registros relacionados. Reasígnalos o elimínalos primero.')
        else:
            messages.success(request, 'Registro eliminado correctamente.')
            return redirect('listarPlanes')
    return render(request, 'eliminarPlanes.html', {'registro': registro})


def listarMaterias(request):
    materias = Materia.objects.select_related("plan").order_by("clave")
    return render(request, 'listarMaterias.html', {'materias': materias})


@require_http_methods(['GET', 'POST'])
def crearMaterias(request):
    form = MateriaForm(request.POST if request.method == 'POST' else None)
    if request.method == 'POST' and form.is_valid():
        form.save()
        messages.success(request, 'Registro creado correctamente.')
        return redirect('listarMaterias')
    return render(request, 'crearMateria.html', {'form': form, 'editando': False})


@require_http_methods(['GET', 'POST'])
def editarMaterias(request, pk):
    registro = get_object_or_404(Materia, pk=pk)
    form = MateriaForm(request.POST if request.method == 'POST' else None, instance=registro)
    if request.method == 'POST' and form.is_valid():
        form.save()
        messages.success(request, 'Registro actualizado correctamente.')
        return redirect('listarMaterias')
    return render(request, 'crearMateria.html', {'form': form, 'editando': True})


@require_http_methods(['GET', 'POST'])
def eliminarMaterias(request, pk):
    registro = get_object_or_404(Materia, pk=pk)
    if request.method == 'POST':
        try:
            registro.delete()
        except ProtectedError:
            messages.error(request, 'No se puede eliminar este registro porque tiene registros relacionados. Reasígnalos o elimínalos primero.')
        else:
            messages.success(request, 'Registro eliminado correctamente.')
            return redirect('listarMaterias')
    return render(request, 'eliminarMaterias.html', {'registro': registro})


def listarDocentes(request):
    docentes = Docente.objects.all().order_by("clave")
    return render(request, 'listarDocentes.html', {'docentes': docentes})


@require_http_methods(['GET', 'POST'])
def crearDocentes(request):
    form = DocenteForm(request.POST if request.method == 'POST' else None)
    if request.method == 'POST' and form.is_valid():
        form.save()
        messages.success(request, 'Registro creado correctamente.')
        return redirect('listarDocentes')
    return render(request, 'crearDocente.html', {'form': form, 'editando': False})


@require_http_methods(['GET', 'POST'])
def editarDocentes(request, pk):
    registro = get_object_or_404(Docente, pk=pk)
    form = DocenteForm(request.POST if request.method == 'POST' else None, instance=registro)
    if request.method == 'POST' and form.is_valid():
        form.save()
        messages.success(request, 'Registro actualizado correctamente.')
        return redirect('listarDocentes')
    return render(request, 'crearDocente.html', {'form': form, 'editando': True})


@require_http_methods(['GET', 'POST'])
def eliminarDocentes(request, pk):
    registro = get_object_or_404(Docente, pk=pk)
    if request.method == 'POST':
        try:
            registro.delete()
        except ProtectedError:
            messages.error(request, 'No se puede eliminar este registro porque tiene registros relacionados. Reasígnalos o elimínalos primero.')
        else:
            messages.success(request, 'Registro eliminado correctamente.')
            return redirect('listarDocentes')
    return render(request, 'eliminarDocentes.html', {'registro': registro})


def listarAulas(request):
    aulas = Aula.objects.all().order_by("clave")
    return render(request, 'listarAulas.html', {'aulas': aulas})


@require_http_methods(['GET', 'POST'])
def crearAulas(request):
    form = AulaForm(request.POST if request.method == 'POST' else None)
    if request.method == 'POST' and form.is_valid():
        form.save()
        messages.success(request, 'Registro creado correctamente.')
        return redirect('listarAulas')
    return render(request, 'crearAula.html', {'form': form, 'editando': False})


@require_http_methods(['GET', 'POST'])
def editarAulas(request, pk):
    registro = get_object_or_404(Aula, pk=pk)
    form = AulaForm(request.POST if request.method == 'POST' else None, instance=registro)
    if request.method == 'POST' and form.is_valid():
        form.save()
        messages.success(request, 'Registro actualizado correctamente.')
        return redirect('listarAulas')
    return render(request, 'crearAula.html', {'form': form, 'editando': True})


@require_http_methods(['GET', 'POST'])
def eliminarAulas(request, pk):
    registro = get_object_or_404(Aula, pk=pk)
    if request.method == 'POST':
        try:
            registro.delete()
        except ProtectedError:
            messages.error(request, 'No se puede eliminar este registro porque tiene registros relacionados. Reasígnalos o elimínalos primero.')
        else:
            messages.success(request, 'Registro eliminado correctamente.')
            return redirect('listarAulas')
    return render(request, 'eliminarAulas.html', {'registro': registro})


def listarGrupos(request):
    grupos = grupos_visibles(request.user).select_related("materia", "docente", "aula", "periodo").annotate(inscritos=Count('inscripciones', filter=Q(inscripciones__estado='activa'))).order_by("clave")
    for grupo in grupos:
        grupo.disponibles = max(0, min(grupo.cupo, grupo.aula.capacidad) - grupo.inscritos)
    return render(request, 'listarGrupos.html', {'grupos': grupos})


@require_http_methods(['GET', 'POST'])
def crearGrupos(request):
    form = GrupoForm(request.POST if request.method == 'POST' else None)
    if request.method == 'POST' and form.is_valid():
        form.save()
        messages.success(request, 'Registro creado correctamente.')
        return redirect('listarGrupos')
    return render(request, 'crearGrupo.html', {'form': form, 'editando': False})


@require_http_methods(['GET', 'POST'])
@transaction.atomic
def editarGrupos(request, pk):
    if request.method == 'POST':
        from horarios.services import bloquear_agenda
        bloquear_agenda()
        Grupo.objects.filter(pk=pk).update(cupo=F('cupo'))
    registro = get_object_or_404(Grupo, pk=pk)
    form = GrupoForm(request.POST if request.method == 'POST' else None, instance=registro)
    if request.method == 'POST' and form.is_valid():
        form.save()
        messages.success(request, 'Registro actualizado correctamente.')
        return redirect('listarGrupos')
    return render(request, 'crearGrupo.html', {'form': form, 'editando': True})


@require_http_methods(['GET', 'POST'])
def eliminarGrupos(request, pk):
    registro = get_object_or_404(Grupo, pk=pk)
    if request.method == 'POST':
        from operaciones.politicas import comprobar_periodo
        from django.core.exceptions import ValidationError
        try:
            comprobar_periodo(registro.periodo)
        except ValidationError as error:
            messages.error(request,' '.join(error.messages))
            return redirect('listarGrupos')
        try:
            registro.delete()
        except ProtectedError:
            messages.error(request, 'No se puede eliminar este registro porque tiene registros relacionados. Reasígnalos o elimínalos primero.')
        else:
            messages.success(request, 'Registro eliminado correctamente.')
            return redirect('listarGrupos')
    return render(request, 'eliminarGrupos.html', {'registro': registro})


def listarPeriodos(request):
    periodos = Periodo.objects.all().order_by("clave")
    return render(request, 'listarPeriodos.html', {'periodos': periodos})


@require_http_methods(['GET', 'POST'])
def crearPeriodos(request):
    form = PeriodoForm(request.POST if request.method == 'POST' else None)
    if request.method == 'POST' and form.is_valid():
        form.save()
        messages.success(request, 'Registro creado correctamente.')
        return redirect('listarPeriodos')
    return render(request, 'crearPeriodo.html', {'form': form, 'editando': False})


@require_http_methods(['GET', 'POST'])
@transaction.atomic
def editarPeriodos(request, pk):
    if request.method == 'POST':
        from horarios.services import bloquear_agenda
        bloquear_agenda()
    registro = get_object_or_404(Periodo, pk=pk)
    form = PeriodoForm(request.POST if request.method == 'POST' else None, instance=registro)
    if request.method == 'POST' and form.is_valid():
        form.save()
        messages.success(request, 'Registro actualizado correctamente.')
        return redirect('listarPeriodos')
    return render(request, 'crearPeriodo.html', {'form': form, 'editando': True})


@require_http_methods(['GET', 'POST'])
def eliminarPeriodos(request, pk):
    registro = get_object_or_404(Periodo, pk=pk)
    if request.method == 'POST':
        from operaciones.politicas import comprobar_periodo
        from django.core.exceptions import ValidationError
        try:
            comprobar_periodo(registro)
        except ValidationError as error:
            messages.error(request,' '.join(error.messages))
            return redirect('listarPeriodos')
        try:
            registro.delete()
        except ProtectedError:
            messages.error(request, 'No se puede eliminar este registro porque tiene registros relacionados. Reasígnalos o elimínalos primero.')
        else:
            messages.success(request, 'Registro eliminado correctamente.')
            return redirect('listarPeriodos')
    return render(request, 'eliminarPeriodos.html', {'registro': registro})
