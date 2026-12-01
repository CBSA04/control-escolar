from django.contrib import admin
from inscripcion.admin import SoloConsulta
from .models import JornadaAsistencia, RegistroAsistencia, CambioAsistencia


@admin.register(JornadaAsistencia)
class JornadaAdmin(SoloConsulta):
    list_display = ['grupo', 'fecha', 'version', 'actualizada']
    list_filter = ['fecha', 'grupo__periodo']


@admin.register(RegistroAsistencia)
class RegistroAdmin(SoloConsulta):
    list_display = ['inscripcion', 'jornada', 'estado']
    list_filter = ['estado', 'jornada__fecha']


admin.site.register(CambioAsistencia, SoloConsulta)
