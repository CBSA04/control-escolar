from django.contrib import admin
from inscripcion.admin import SoloConsulta
from .models import Perfil,EventoAuditoria
admin.site.register(Perfil,SoloConsulta)
admin.site.register(EventoAuditoria,SoloConsulta)
