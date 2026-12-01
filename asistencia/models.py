from django.core.exceptions import ValidationError
from django.db import models
from django.utils import timezone
from catalogos.models import Grupo
from inscripcion.models import Inscripcion


class JornadaAsistencia(models.Model):
    grupo = models.ForeignKey(Grupo, on_delete=models.PROTECT, related_name='jornadas_asistencia')
    fecha = models.DateField()
    observaciones = models.CharField(max_length=250, blank=True)
    version = models.PositiveIntegerField(default=1, editable=False)
    actualizada = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-fecha', 'grupo__nombre', 'pk']
        verbose_name = 'jornada de asistencia'
        verbose_name_plural = 'Jornadas de asistencia'
        constraints = [models.UniqueConstraint(fields=['grupo', 'fecha'], name='asistencia_grupo_fecha_unica')]

    def __str__(self):
        return f'{self.grupo.nombre} · {self.fecha:%d/%m/%Y}'

    def clean(self):
        super().clean()
        if not self.fecha or not self.grupo_id:
            return
        try:
            grupo = self.grupo
        except Grupo.DoesNotExist:
            return
        if self.fecha > timezone.localdate():
            raise ValidationError({'fecha': 'No se puede registrar asistencia de una fecha futura.'})
        if not grupo.periodo.fecha_inicio <= self.fecha <= grupo.periodo.fecha_fin:
            raise ValidationError({'fecha': 'La fecha debe estar dentro del periodo escolar del grupo.'})
        if self.pk:
            original = JornadaAsistencia.objects.get(pk=self.pk)
            if original.fecha != self.fecha or original.grupo_id != self.grupo_id:
                raise ValidationError('La fecha y el grupo de una jornada guardada no pueden cambiarse.')
        elif grupo.horarios.exists() and not grupo.horarios.filter(dia=self.fecha.isoweekday()).exists():
            raise ValidationError({'fecha': 'El grupo no tiene clase programada ese día de la semana.'})


class RegistroAsistencia(models.Model):
    class Estado(models.TextChoices):
        PENDIENTE = 'pendiente', 'Pendiente'
        PRESENTE = 'presente', 'Presente'
        FALTA = 'falta', 'Falta'
        RETARDO = 'retardo', 'Retardo'
        JUSTIFICADA = 'justificada', 'Falta justificada'

    jornada = models.ForeignKey(JornadaAsistencia, on_delete=models.PROTECT, related_name='registros')
    inscripcion = models.ForeignKey(Inscripcion, on_delete=models.PROTECT, related_name='asistencias')
    estado = models.CharField(max_length=12, choices=Estado.choices, default=Estado.PENDIENTE)
    observacion = models.CharField('observación', max_length=200, blank=True)

    class Meta:
        ordering = ['inscripcion__alumno__apellidos', 'inscripcion__alumno__nombre', 'pk']
        verbose_name = 'registro de asistencia'
        verbose_name_plural = 'Registros de asistencia'
        constraints = [models.UniqueConstraint(fields=['jornada', 'inscripcion'], name='asistencia_inscripcion_jornada_unica'), models.CheckConstraint(condition=models.Q(estado__in=['pendiente', 'presente', 'falta', 'retardo', 'justificada']), name='asistencia_estado_valido')]

    def clean(self):
        super().clean()
        if self.estado == self.Estado.JUSTIFICADA and not self.observacion.strip():
            raise ValidationError({'observacion': 'Escribe el motivo de la falta justificada.'})
        if self.inscripcion_id and self.jornada_id and self.inscripcion.grupo_id != self.jornada.grupo_id:
            raise ValidationError('La inscripción no corresponde al grupo de esta jornada.')


class CambioAsistencia(models.Model):
    jornada = models.ForeignKey(JornadaAsistencia, on_delete=models.PROTECT, related_name='cambios')
    version = models.PositiveIntegerField()
    fecha = models.DateTimeField(auto_now_add=True)
    motivo = models.CharField(max_length=250)
    datos = models.JSONField()

    class Meta:
        ordering = ['-fecha', '-pk']
        constraints = [models.UniqueConstraint(fields=['jornada', 'version'], name='asistencia_historial_version_unica')]
