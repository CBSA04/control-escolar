from datetime import date,datetime,time
from decimal import Decimal
from uuid import UUID
from django.apps import apps
from django.contrib.auth import get_user_model
from django.contrib.auth.signals import user_logged_in,user_logged_out,user_login_failed
from django.db.models.signals import pre_save,post_save,post_delete
from django.dispatch import receiver
from .contexto import registrar_evento

ETIQUETAS={'catalogos.carrera','catalogos.plan','catalogos.materia','catalogos.docente','catalogos.aula','catalogos.periodo','catalogos.grupo','inscripcion.alumno','inscripcion.inscripcion','horarios.horario','tutorias.asignaciontutoria','tutorias.sesiontutoria','asistencia.jornadaasistencia','asistencia.registroasistencia','calificaciones.calificacion','usuarios.perfil','operaciones.autorizacioncorreccion','importaciones.loteimportacion'}
EXCLUIR={'filas','errores','resultados','password','last_login','fecha_actualizacion','actualizada','actualizado'}


def instantanea(obj):
    resultado={}
    for campo in obj._meta.concrete_fields:
        if campo.name in EXCLUIR: continue
        valor=getattr(obj,campo.attname)
        if isinstance(valor,(date,datetime,time,Decimal,UUID)): valor=str(valor)
        if isinstance(valor,bytes): continue
        resultado[campo.attname]=valor
    return resultado


def rastreado(sender):
    etiqueta=sender._meta.label_lower
    return etiqueta in ETIQUETAS and sender is apps.get_model(etiqueta)


@receiver(pre_save)
def antes(sender,instance,raw=False,**kwargs):
    if raw or not rastreado(sender): return
    anterior=sender.objects.filter(pk=instance.pk).first() if instance.pk else None
    instance._auditoria_antes=instantanea(anterior) if anterior else {}


@receiver(post_save)
def despues(sender,instance,created,raw=False,**kwargs):
    if raw or not rastreado(sender): return
    previo=getattr(instance,'_auditoria_antes',{})
    actual=instantanea(instance)
    cambios={campo:{'antes':previo.get(campo),'despues':valor} for campo,valor in actual.items() if created or previo.get(campo)!=valor}
    if cambios: registrar_evento('crear' if created else 'actualizar',sender._meta.label_lower,instance.pk,f'{sender._meta.verbose_name}: {instance}',cambios)


@receiver(post_delete)
def eliminado(sender,instance,**kwargs):
    if rastreado(sender): registrar_evento('eliminar',sender._meta.label_lower,instance.pk,f'{sender._meta.verbose_name}: {instance}',{'registro':instantanea(instance)})


@receiver(user_logged_in)
def ingreso(sender,request,user,**kwargs): registrar_evento('iniciar_sesion','auth.user',user.pk,'Inicio de sesión',usuario=user)


@receiver(user_logged_out)
def salida(sender,request,user,**kwargs):
    if user: registrar_evento('cerrar_sesion','auth.user',user.pk,'Cierre de sesión',usuario=user)


@receiver(user_login_failed)
def fallo(sender,credentials,request,**kwargs): registrar_evento('acceso_fallido','auth.user',descripcion='Intento de acceso no válido',cambios={'usuario':str(credentials.get('username',''))[:150]})
