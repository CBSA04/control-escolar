import uuid
from django.conf import settings
from django.db import models

class LoteImportacion(models.Model):
    id=models.UUIDField(primary_key=True,default=uuid.uuid4,editable=False)
    usuario=models.ForeignKey(settings.AUTH_USER_MODEL,on_delete=models.PROTECT)
    tipo=models.CharField(max_length=20)
    archivo=models.CharField(max_length=200)
    huella=models.CharField(max_length=64)
    filas=models.JSONField(default=list)
    errores=models.JSONField(default=list)
    aplicado=models.BooleanField(default=False)
    creado=models.DateTimeField(auto_now_add=True)
    aplicado_en=models.DateTimeField(null=True,blank=True)
    resultados=models.JSONField(default=dict)
    class Meta: ordering=['-creado']
