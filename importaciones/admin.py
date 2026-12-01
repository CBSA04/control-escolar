from django.contrib import admin
from inscripcion.admin import SoloConsulta
from .models import LoteImportacion
admin.site.register(LoteImportacion,SoloConsulta)
