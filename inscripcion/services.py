"""Enrollment changes share lock order: student, then group.

A no-op UPDATE obtains a write lock before reads on SQLite and a row lock on
PostgreSQL. All occupancy checks and writes occur in the same transaction.
"""
from django.core.exceptions import ValidationError
from django.db import transaction
from django.db.models import F
from django.utils import timezone
from catalogos.models import Grupo
from .models import Alumno, Inscripcion, MovimientoInscripcion
from horarios.services import bloquear_agenda, validar_inscripcion_horarios
from operaciones.politicas import comprobar_periodo


@transaction.atomic
def inscribir(alumno_id, grupo_id):
    bloquear_agenda()
    Alumno.objects.filter(pk=alumno_id).update(semestre=F('semestre'))
    Grupo.objects.filter(pk=grupo_id).update(cupo=F('cupo'))
    alumno = Alumno.objects.select_related('plan').get(pk=alumno_id)
    grupo = Grupo.objects.select_related('materia__plan', 'periodo', 'aula').get(pk=grupo_id)
    comprobar_periodo(grupo.periodo)
    if alumno.estado != Alumno.Estado.ACTIVO:
        raise ValidationError('Solo se pueden inscribir alumnos activos.')
    if not grupo.periodo.activo:
        raise ValidationError('El periodo del grupo está inactivo.')
    if alumno.plan_id != grupo.materia.plan_id:
        raise ValidationError('La materia del grupo no pertenece al plan de estudio del alumno.')
    anterior = Inscripcion.objects.filter(alumno=alumno, grupo=grupo).first()
    if anterior and anterior.estado == Inscripcion.Estado.ACTIVA:
        raise ValidationError('El alumno ya está inscrito en este grupo.')
    if Inscripcion.objects.filter(alumno=alumno, estado='activa', grupo__materia_id=grupo.materia_id, grupo__periodo_id=grupo.periodo_id).exists():
        raise ValidationError('El alumno ya cursa esta materia en otro grupo del mismo periodo.')
    validar_inscripcion_horarios(alumno, grupo)
    ocupados = Inscripcion.objects.filter(grupo=grupo, estado='activa').count()
    if ocupados >= min(grupo.cupo, grupo.aula.capacidad):
        raise ValidationError('El grupo ya no tiene lugares disponibles. Selecciona otro grupo.')
    if anterior:
        anterior.estado = Inscripcion.Estado.ACTIVA
        anterior.fecha_cancelacion = None
        anterior.motivo_cancelacion = ''
        anterior.save(update_fields=['estado', 'fecha_cancelacion', 'motivo_cancelacion', 'fecha_actualizacion'])
        MovimientoInscripcion.objects.create(inscripcion=anterior, accion='reactivacion')
        return anterior
    registro = Inscripcion.objects.create(alumno=alumno, grupo=grupo)
    MovimientoInscripcion.objects.create(inscripcion=registro, accion='alta')
    return registro


def cancelar(inscripcion_id, motivo):
    datos = Inscripcion.objects.values('alumno_id', 'grupo_id').get(pk=inscripcion_id)
    with transaction.atomic():
        bloquear_agenda()
        Alumno.objects.filter(pk=datos['alumno_id']).update(semestre=F('semestre'))
        Grupo.objects.filter(pk=datos['grupo_id']).update(cupo=F('cupo'))
        registro = Inscripcion.objects.get(pk=inscripcion_id)
        comprobar_periodo(registro.grupo.periodo)
        if registro.estado != Inscripcion.Estado.ACTIVA:
            raise ValidationError('La inscripción ya está cancelada.')
        if not motivo.strip():
            raise ValidationError('Escribe el motivo de cancelación.')
        registro.estado = Inscripcion.Estado.CANCELADA
        registro.motivo_cancelacion = motivo.strip()
        registro.fecha_cancelacion = timezone.now()
        registro.save(update_fields=['estado', 'motivo_cancelacion', 'fecha_cancelacion', 'fecha_actualizacion'])
        MovimientoInscripcion.objects.create(inscripcion=registro, accion='cancelacion', motivo=registro.motivo_cancelacion)
        return registro
