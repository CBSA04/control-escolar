from django.core.exceptions import ValidationError
from django.db import transaction
from django.utils import timezone
from horarios.services import bloquear_agenda
from .models import AsignacionTutoria, SesionTutoria, CambioSesion
from operaciones.politicas import comprobar_periodo


@transaction.atomic
def guardar_asignacion(registro):
    bloquear_agenda()
    if registro.pk: comprobar_periodo(AsignacionTutoria.objects.select_related('periodo').get(pk=registro.pk).periodo)
    comprobar_periodo(registro.periodo if isinstance(registro,AsignacionTutoria) else registro.asignacion.periodo)
    registro.full_clean()
    registro.save()
    return registro


@transaction.atomic
def guardar_sesion(registro, version_esperada):
    bloquear_agenda()
    anterior = SesionTutoria.objects.filter(pk=registro.pk).first() if registro.pk else None
    if anterior: comprobar_periodo(anterior.asignacion.periodo)
    actual = anterior.version if anterior else 0
    if version_esperada != actual:
        raise ValidationError('La sesión fue actualizada en otra ventana. Abre de nuevo el formulario para consultar los datos actuales.')
    campos = ('fecha', 'duracion', 'modalidad', 'tema', 'estado', 'acuerdos', 'fecha_seguimiento', 'seguimiento_cumplido')
    if anterior and all(getattr(anterior, campo) == getattr(registro, campo) for campo in campos):
        return anterior
    registro.version = actual + 1
    registro.asignacion = AsignacionTutoria.objects.select_related('alumno', 'docente', 'periodo').get(pk=registro.asignacion_id)
    comprobar_periodo(registro.periodo if isinstance(registro,AsignacionTutoria) else registro.asignacion.periodo)
    registro.full_clean()
    registro.save()
    campos = ('fecha', 'duracion', 'modalidad', 'tema', 'estado', 'acuerdos', 'fecha_seguimiento', 'seguimiento_cumplido')
    datos = {campo: str(getattr(registro, campo)) if getattr(registro, campo) is not None else None for campo in campos}
    datos['fecha_local'] = timezone.localtime(registro.fecha).strftime('%d/%m/%Y %H:%M')
    CambioSesion.objects.create(sesion=registro, version=registro.version, datos=datos)
    return registro
