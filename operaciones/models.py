from django.conf import settings
from django.db import models


class AutorizacionCorreccion(models.Model):
    periodo=models.ForeignKey('catalogos.Periodo',on_delete=models.PROTECT)
    tipo=models.CharField(max_length=20,choices=[('calificacion','Calificación'),('asistencia','Asistencia')])
    objeto_id=models.PositiveBigIntegerField()
    autorizado=models.ForeignKey(settings.AUTH_USER_MODEL,on_delete=models.PROTECT,related_name='correcciones_autorizadas')
    otorgada_por=models.ForeignKey(settings.AUTH_USER_MODEL,on_delete=models.PROTECT,related_name='correcciones_otorgadas')
    motivo=models.CharField(max_length=250)
    vence=models.DateTimeField()
    usada=models.DateTimeField(null=True,blank=True)
    revocada=models.BooleanField(default=False)
    creada=models.DateTimeField(auto_now_add=True)
    class Meta: ordering=['-creada','-pk']
