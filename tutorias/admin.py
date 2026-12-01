from django.contrib import admin
from inscripcion.admin import SoloConsulta
from .models import AsignacionTutoria, SesionTutoria, CambioSesion


@admin.register(AsignacionTutoria)
class AsignacionAdmin(SoloConsulta):
    list_display = ['alumno', 'docente', 'periodo', 'estado']
    search_fields = ['alumno__matricula', 'alumno__nombre', 'alumno__apellidos']
    list_filter = ['estado', 'periodo', 'docente']


@admin.register(SesionTutoria)
class SesionAdmin(SoloConsulta):
    list_display = ['asignacion', 'fecha', 'tema', 'estado']
    list_filter = ['estado', 'modalidad']


admin.site.register(CambioSesion, SoloConsulta)
