from django.core.exceptions import ValidationError
from django.utils import timezone
from catalogos.models import Periodo
from usuarios.contexto import usuario_actual
from .models import AutorizacionCorreccion


def comprobar_periodo(periodo,tipo=None,objeto_id=None):
    cerrado=Periodo.objects.filter(pk=periodo.pk,cerrado=True).exists()
    if not cerrado: return None
    actor=usuario_actual()
    if tipo and objeto_id and actor and actor.is_authenticated:
        permiso=AutorizacionCorreccion.objects.filter(periodo=periodo,tipo=tipo,objeto_id=objeto_id,autorizado=actor,usada__isnull=True,revocada=False,vence__gt=timezone.now()).order_by('creada','pk').first()
        if permiso: return permiso
    raise ValidationError('El periodo está cerrado. Esta operación requiere reabrirlo o una autorización específica de corrección.')


def consumir_autorizacion(permiso):
    if permiso:
        permiso.usada=timezone.now()
        permiso.save(update_fields=['usada'])
