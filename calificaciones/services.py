from django.core.exceptions import ValidationError
from django.db import transaction
from django.db.models import F
from inscripcion.models import Inscripcion
from .models import Calificacion, CambioCalificacion
from horarios.services import bloquear_agenda
from operaciones.politicas import comprobar_periodo,consumir_autorizacion

CAMPOS = ('parcial_1', 'parcial_2', 'parcial_3', 'observaciones')


@transaction.atomic
def guardar_calificacion(inscripcion_id, datos, version_esperada, motivo=''):
    bloquear_agenda()
    # Serialize grade changes with enrollment cancellations on the same row.
    Inscripcion.objects.filter(pk=inscripcion_id).update(estado=F('estado'))
    inscripcion = Inscripcion.objects.get(pk=inscripcion_id)
    if inscripcion.estado != Inscripcion.Estado.ACTIVA:
        raise ValidationError('La inscripción está cancelada. Sus calificaciones se conservan solo para consulta.')
    autorizacion=comprobar_periodo(inscripcion.grupo.periodo, 'calificacion', inscripcion.pk)
    registro = Calificacion.objects.filter(inscripcion_id=inscripcion_id).first()
    version_actual = registro.version if registro else 0
    if version_esperada != version_actual:
        raise ValidationError('Otra persona actualizó estas calificaciones. Abre de nuevo la captura para consultar la versión actual; tus cambios todavía no se guardaron.')
    valores = {campo: datos.get(campo, '' if campo == 'observaciones' else None) for campo in CAMPOS}
    if registro and all(getattr(registro, campo) == valor for campo, valor in valores.items()):
        return registro
    if not registro and all(valores[campo] is None for campo in CAMPOS[:3]):
        raise ValidationError('Captura al menos un parcial para registrar la evaluación.')
    if registro and not motivo.strip():
        raise ValidationError('Escribe el motivo de la corrección para conservarlo en el historial.')
    registro = registro or Calificacion(inscripcion=inscripcion)
    for campo, valor in valores.items():
        setattr(registro, campo, valor)
    registro.version = version_actual + 1
    registro.full_clean()
    registro.save()
    CambioCalificacion.objects.create(calificacion=registro, version=registro.version, motivo=motivo.strip() or 'Captura inicial', datos={campo: (str(getattr(registro, campo)) if getattr(registro, campo) is not None else None) for campo in CAMPOS})
    consumir_autorizacion(autorizacion)
    return registro
