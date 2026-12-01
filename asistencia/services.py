from datetime import datetime, time, timedelta
from decimal import Decimal, ROUND_HALF_UP
from django.core.exceptions import ValidationError
from django.db import transaction
from django.db.models import OuterRef, Subquery, Q
from django.utils import timezone
from horarios.services import bloquear_agenda
from catalogos.models import Grupo
from inscripcion.models import Inscripcion, MovimientoInscripcion
from .models import JornadaAsistencia, RegistroAsistencia, CambioAsistencia
from operaciones.politicas import comprobar_periodo,consumir_autorizacion


def lista_inscritos(grupo, fecha, jornada=None):
    # Membership is evaluated using the enrollment event history, up to that date.
    limite = timezone.now() if fecha == timezone.localdate() else timezone.make_aware(datetime.combine(fecha + timedelta(days=1), time.min))
    ultima_accion = MovimientoInscripcion.objects.filter(inscripcion_id=OuterRef('pk'), fecha__lt=limite).order_by('-fecha', '-pk').values('accion')[:1]
    base = Inscripcion.objects.filter(grupo=grupo).select_related('alumno')
    vigentes = base.annotate(ultima_accion=Subquery(ultima_accion)).filter(Q(ultima_accion__in=['alta', 'reactivacion']) | Q(ultima_accion__isnull=True, fecha_inscripcion__lt=limite, estado='activa')).values('pk')
    condicion = Q(pk__in=vigentes)
    if jornada:
        condicion |= Q(asistencias__jornada=jornada)
    return list(base.filter(condicion).distinct().order_by('alumno__apellidos', 'alumno__nombre', 'pk'))


def resumen(registros):
    conteos = {estado: 0 for estado in RegistroAsistencia.Estado.values}
    for registro in registros:
        conteos[registro.estado] += 1
    capturados = sum(conteos.values()) - conteos['pendiente']
    presentes = conteos['presente'] + conteos['retardo']
    porcentaje = (Decimal(presentes) * 100 / Decimal(capturados)).quantize(Decimal('0.01'), rounding=ROUND_HALF_UP) if capturados else None
    return {**conteos, 'total': sum(conteos.values()), 'capturados': capturados, 'porcentaje': porcentaje}


@transaction.atomic
def guardar_lista(grupo, fecha, lineas, version_esperada, observaciones='', motivo=''):
    bloquear_agenda()
    grupo = Grupo.objects.select_related('periodo').get(pk=grupo.pk)
    jornada = JornadaAsistencia.objects.filter(grupo=grupo, fecha=fecha).first()
    autorizacion=comprobar_periodo(grupo.periodo,'asistencia',jornada.pk if jornada else None)
    version_actual = jornada.version if jornada else 0
    if version_esperada != version_actual:
        raise ValidationError('Otra ventana actualizó esta lista. Recarga la jornada antes de guardar; tus cambios aún no se registraron.')
    actuales = lista_inscritos(grupo, fecha, jornada)
    permitidos = {registro.pk for registro in actuales}
    if any(not isinstance(fila, dict) or type(fila.get('inscripcion')) is not int or 'estado' not in fila for fila in lineas):
        raise ValidationError('La lista contiene filas incompletas o inválidas. Recarga la jornada.')
    identificadores = [fila['inscripcion'] for fila in lineas]
    if len(identificadores) != len(set(identificadores)) or set(identificadores) != permitidos:
        raise ValidationError('La lista de alumnos cambió o contiene registros inválidos. Recarga la jornada para consultar la lista actual.')
    if not actuales:
        raise ValidationError('No hay inscripciones vigentes para esta fecha. Registra alumnos en el grupo antes de pasar lista.')
    anteriores = {r.inscripcion_id: r for r in jornada.registros.all()} if jornada else {}
    normalizadas = sorted([{'inscripcion': fila['inscripcion'], 'estado': fila['estado'], 'observacion': fila.get('observacion', '').strip()} for fila in lineas], key=lambda x:x['inscripcion'])
    previo = sorted([{'inscripcion': r.inscripcion_id, 'estado': r.estado, 'observacion': r.observacion} for r in anteriores.values()], key=lambda x:x['inscripcion'])
    if jornada and normalizadas == previo and jornada.observaciones == observaciones.strip():
        return jornada
    if jornada and not motivo.strip():
        raise ValidationError('Escribe el motivo de la corrección para conservarlo en el historial.')
    jornada = jornada or JornadaAsistencia(grupo=grupo, fecha=fecha)
    jornada.observaciones = observaciones.strip()
    jornada.version = version_actual + 1
    jornada.full_clean()
    jornada.save()
    por_id = {registro.pk: registro for registro in actuales}
    for fila in normalizadas:
        registro = anteriores.get(fila['inscripcion']) or RegistroAsistencia(jornada=jornada, inscripcion=por_id[fila['inscripcion']])
        registro.estado, registro.observacion = fila['estado'], fila['observacion']
        registro.full_clean()
        registro.save()
    CambioAsistencia.objects.create(jornada=jornada, version=jornada.version, motivo=motivo.strip() or 'Captura inicial', datos={'observaciones': jornada.observaciones, 'registros': normalizadas})
    consumir_autorizacion(autorizacion)
    return jornada
