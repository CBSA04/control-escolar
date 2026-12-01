from django.conf import settings
from django.db import models


class Perfil(models.Model):
    class Rol(models.TextChoices):
        ADMIN = 'administrador', 'Administrador'
        CONTROL = 'control', 'Control escolar'
        DOCENTE = 'docente', 'Docente'
        TUTOR = 'tutor', 'Tutor'
        ALUMNO = 'alumno', 'Alumno'
        SIN_ASIGNAR = 'sin_asignar', 'Sin asignar'
    usuario = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='perfil_escolar')
    rol = models.CharField(max_length=20, choices=Rol.choices, default=Rol.SIN_ASIGNAR)
    alumno = models.OneToOneField('inscripcion.Alumno', on_delete=models.PROTECT, null=True, blank=True)
    docente = models.OneToOneField('catalogos.Docente', on_delete=models.PROTECT, null=True, blank=True)
    requiere_cambio = models.BooleanField(default=False)

    def __str__(self):
        return f'{self.usuario.username} · {self.get_rol_display()}'


class EventoAuditoria(models.Model):
    usuario = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True)
    actor = models.CharField(max_length=150)
    fecha = models.DateTimeField(auto_now_add=True)
    accion = models.CharField(max_length=40)
    modelo = models.CharField(max_length=100)
    objeto = models.CharField(max_length=100, blank=True)
    descripcion = models.CharField(max_length=300)
    cambios = models.JSONField(default=dict)

    class Meta:
        ordering = ['-fecha', '-pk']
        verbose_name_plural = 'Bitácora de usuarios'
