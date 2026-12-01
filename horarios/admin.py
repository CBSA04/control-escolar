from django.contrib import admin
from inscripcion.admin import SoloConsulta
from .models import Horario


@admin.register(Horario)
class HorarioAdmin(SoloConsulta):
    list_display = ['grupo', 'dia', 'hora_inicio', 'hora_fin']
    list_filter = ['dia', 'grupo__periodo']
