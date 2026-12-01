from datetime import timedelta
from django.core.exceptions import ValidationError
from django.db import transaction
from django.db.models import F, Q
from django.utils import timezone
from catalogos.models import Grupo
from inscripcion.models import Inscripcion
from .models import BloqueoAgenda, Horario
from operaciones.politicas import comprobar_periodo


def bloquear_agenda():
    if not transaction.get_connection().in_atomic_block:
        raise RuntimeError('El bloqueo de agenda requiere una transacción.')
    if BloqueoAgenda.objects.filter(pk=1).update(marca=F('marca')) != 1:
        BloqueoAgenda.objects.get_or_create(pk=1)
        BloqueoAgenda.objects.filter(pk=1).update(marca=F('marca'))


def periodos_coincidentes(grupo):
    return Q(grupo__periodo_id=grupo.periodo_id) | Q(grupo__periodo__fecha_inicio__lte=grupo.periodo.fecha_fin, grupo__periodo__fecha_fin__gte=grupo.periodo.fecha_inicio)


def coinciden_en_dia(periodo_a, periodo_b, dia):
    inicio = max(periodo_a.fecha_inicio, periodo_b.fecha_inicio)
    fin = min(periodo_a.fecha_fin, periodo_b.fecha_fin)
    primera = inicio + timedelta(days=(dia - 1 - inicio.weekday()) % 7)
    return primera <= fin


def validar_horario(horario, grupo=None):
    grupo = grupo or horario.grupo
    if not coinciden_en_dia(grupo.periodo, grupo.periodo, horario.dia):
        raise ValidationError('El día elegido no ocurre dentro de las fechas del periodo escolar.')
    candidatos = Horario.objects.select_related('grupo__periodo', 'grupo__aula', 'grupo__docente').filter(periodos_coincidentes(grupo), dia=horario.dia, hora_inicio__lt=horario.hora_fin, hora_fin__gt=horario.hora_inicio)
    if horario.pk:
        candidatos = candidatos.exclude(pk=horario.pk)
    alumnos = Inscripcion.objects.filter(grupo_id=grupo.pk, estado='activa').values('alumno_id')
    for otro in candidatos:
        if not coinciden_en_dia(grupo.periodo, otro.grupo.periodo, horario.dia):
            continue
        if otro.grupo_id == grupo.pk:
            raise ValidationError('El grupo ya tiene un bloque que se cruza con estas horas.')
        if otro.grupo.aula_id == grupo.aula_id:
            raise ValidationError(f'El aula {grupo.aula.nombre} ya está ocupada por {otro.grupo.nombre} en ese horario.')
        if otro.grupo.docente_id == grupo.docente_id:
            raise ValidationError(f'El docente ya imparte {otro.grupo.nombre} en ese horario.')
        if Inscripcion.objects.filter(grupo_id=otro.grupo_id, estado='activa', alumno_id__in=alumnos).exists():
            raise ValidationError(f'Hay alumnos inscritos en ambos grupos y se cruzaría su horario con {otro.grupo.nombre}.')
    # A programmed tutoring session also reserves the teacher/student's time.
    from tutorias.models import SesionTutoria
    sesiones = SesionTutoria.objects.filter(estado='programada', asignacion__estado='activa', fecha__date__gte=grupo.periodo.fecha_inicio, fecha__date__lte=grupo.periodo.fecha_fin).filter(Q(asignacion__docente_id=grupo.docente_id) | Q(asignacion__alumno_id__in=alumnos)).select_related('asignacion')
    for sesion in sesiones:
        inicio, fin = timezone.localtime(sesion.fecha), timezone.localtime(sesion.fin)
        if inicio.isoweekday() == horario.dia and inicio.time() < horario.hora_fin and fin.time() > horario.hora_inicio:
            raise ValidationError(f'El horario se cruza con una tutoría programada el {inicio:%d/%m/%Y a las %H:%M}.')


def validar_inscripcion_horarios(alumno, grupo):
    otros_grupos = Inscripcion.objects.filter(alumno=alumno, estado='activa').exclude(grupo=grupo).values('grupo_id')
    for bloque in grupo.horarios.all():
        choque = Horario.objects.filter(periodos_coincidentes(grupo), grupo_id__in=otros_grupos, dia=bloque.dia, hora_inicio__lt=bloque.hora_fin, hora_fin__gt=bloque.hora_inicio).select_related('grupo__periodo')
        for otro in choque:
            if coinciden_en_dia(grupo.periodo, otro.grupo.periodo, bloque.dia):
                raise ValidationError(f'El horario de este grupo se cruza con {otro.grupo.nombre} ({bloque.get_dia_display()}).')
    from tutorias.models import SesionTutoria
    sesiones = SesionTutoria.objects.filter(asignacion__alumno=alumno, asignacion__estado='activa', estado='programada', fecha__date__gte=grupo.periodo.fecha_inicio, fecha__date__lte=grupo.periodo.fecha_fin)
    bloques = list(grupo.horarios.all())
    for sesion in sesiones:
        inicio, fin = timezone.localtime(sesion.fecha), timezone.localtime(sesion.fin)
        if any(b.dia == inicio.isoweekday() and inicio.time() < b.hora_fin and fin.time() > b.hora_inicio for b in bloques):
            raise ValidationError('El grupo se cruza con una tutoría programada para este alumno.')


@transaction.atomic
def guardar_horario(registro):
    bloquear_agenda()
    if registro.pk:
        original=Horario.objects.select_related('grupo__periodo').get(pk=registro.pk)
        comprobar_periodo(original.grupo.periodo)
    # Read current resources after acquiring the common lock.
    registro.grupo = Grupo.objects.select_related('periodo', 'aula', 'docente').get(pk=registro.grupo_id)
    comprobar_periodo(registro.grupo.periodo)
    registro.full_clean()
    registro.save()
    return registro


@transaction.atomic
def eliminar_horario(pk):
    bloquear_agenda()
    registro=Horario.objects.select_related('grupo__periodo').get(pk=pk)
    comprobar_periodo(registro.grupo.periodo)
    registro.delete()
