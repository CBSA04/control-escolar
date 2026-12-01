from django.contrib import admin
from inscripcion.admin import SoloConsulta
from .models import Calificacion, CambioCalificacion


@admin.register(Calificacion)
class CalificacionAdmin(SoloConsulta):
    list_display = ['inscripcion', 'parcial_1', 'parcial_2', 'parcial_3', 'version', 'fecha_actualizacion']
    search_fields = ['inscripcion__alumno__matricula', 'inscripcion__alumno__nombre', 'inscripcion__alumno__apellidos']


@admin.register(CambioCalificacion)
class CambioAdmin(SoloConsulta):
    list_display = ['calificacion', 'version', 'fecha', 'motivo']
