from django.core.exceptions import ValidationError
from django.db import transaction
from django.db.models import Q
from django.utils import timezone
from catalogos.models import Periodo,Grupo
from inscripcion.models import Inscripcion
from calificaciones.models import Calificacion
from asistencia.models import RegistroAsistencia
from tutorias.models import SesionTutoria
from horarios.services import bloquear_agenda
from usuarios.contexto import registrar_evento
from usuarios.permisos import inscripciones_visibles,grupos_visibles,perfil,es_gestor,rol


def pendientes_periodo(periodo):
    incompletas=Inscripcion.objects.filter(grupo__periodo=periodo,estado='activa').filter(Q(calificacion__isnull=True)|Q(calificacion__parcial_1__isnull=True)|Q(calificacion__parcial_2__isnull=True)|Q(calificacion__parcial_3__isnull=True)).count()
    asistencia=RegistroAsistencia.objects.filter(jornada__grupo__periodo=periodo,estado='pendiente').count()
    sesiones=SesionTutoria.objects.filter(asignacion__periodo=periodo,estado='programada').count()
    return {'calificaciones':incompletas,'asistencia':asistencia,'sesiones':sesiones,'total':incompletas+asistencia+sesiones}


@transaction.atomic
def cerrar_periodo(periodo_id,actor,motivo):
    bloquear_agenda()
    periodo=Periodo.objects.get(pk=periodo_id)
    if periodo.cerrado: raise ValidationError('El periodo ya está cerrado.')
    if not motivo.strip(): raise ValidationError('Escribe el motivo del cierre.')
    pendientes=pendientes_periodo(periodo)
    if pendientes['total']: raise ValidationError('Resuelve las evaluaciones, asistencias pendientes y sesiones programadas antes de cerrar.')
    periodo.cerrado=True;periodo.cerrado_en=timezone.now();periodo.cerrado_por=actor
    periodo.save(update_fields=['cerrado','cerrado_en','cerrado_por'])
    registrar_evento('cerrar_periodo','catalogos.periodo',periodo.pk,motivo)
    return periodo


@transaction.atomic
def reabrir_periodo(periodo_id,actor,motivo):
    bloquear_agenda()
    periodo=Periodo.objects.get(pk=periodo_id)
    if not periodo.cerrado: raise ValidationError('El periodo ya está abierto.')
    if not motivo.strip(): raise ValidationError('Escribe el motivo de reapertura.')
    periodo.cerrado=False;periodo.cerrado_en=None;periodo.cerrado_por=None;periodo.save(update_fields=['cerrado','cerrado_en','cerrado_por'])
    registrar_evento('reabrir_periodo','catalogos.periodo',periodo.pk,motivo)
    return periodo
