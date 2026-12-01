from django.contrib import admin
from .models import Alumno, Inscripcion, MovimientoInscripcion


@admin.register(Alumno)
class AlumnoAdmin(admin.ModelAdmin):
    list_display = ['matricula', 'nombre', 'apellidos', 'plan', 'semestre', 'estado']
    search_fields = ['matricula', 'nombre', 'apellidos']
    list_filter = ['estado', 'plan']


class SoloConsulta(admin.ModelAdmin):
    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(Inscripcion)
class InscripcionAdmin(SoloConsulta):
    list_display = ['alumno', 'grupo', 'estado', 'fecha_inscripcion']
    list_filter = ['estado', 'grupo__periodo']
    search_fields = ['alumno__matricula', 'alumno__nombre', 'alumno__apellidos']


@admin.register(MovimientoInscripcion)
class MovimientoAdmin(SoloConsulta):
    list_display = ['inscripcion', 'accion', 'fecha']
