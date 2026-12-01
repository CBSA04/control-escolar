from decimal import Decimal, ROUND_HALF_UP
from django.conf import settings
from django.core.validators import MinValueValidator, MaxValueValidator
from django.db import models
from inscripcion.models import Inscripcion


def nota():
    return models.DecimalField(max_digits=5, decimal_places=2, null=True, blank=True, validators=[MinValueValidator(0), MaxValueValidator(100)])


class Calificacion(models.Model):
    inscripcion = models.OneToOneField(Inscripcion, on_delete=models.PROTECT, related_name='calificacion')
    parcial_1 = nota()
    parcial_2 = nota()
    parcial_3 = nota()
    observaciones = models.TextField(max_length=500, blank=True)
    version = models.PositiveIntegerField(default=1, editable=False)
    fecha_actualizacion = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = 'calificación'
        verbose_name_plural = 'Calificaciones'
        constraints = [models.CheckConstraint(condition=models.Q(**{f'parcial_{i}__isnull': True}) | (models.Q(**{f'parcial_{i}__gte': 0}) & models.Q(**{f'parcial_{i}__lte': 100})), name=f'parcial_{i}_rango_0_100') for i in range(1, 4)]

    @property
    def promedio(self):
        notas = [self.parcial_1, self.parcial_2, self.parcial_3]
        if any(valor is None for valor in notas):
            return None
        return (sum(notas) / Decimal(3)).quantize(Decimal('0.01'), rounding=ROUND_HALF_UP)

    @property
    def situacion(self):
        promedio = self.promedio
        if promedio is None:
            return 'Pendiente'
        return 'Aprobada' if promedio >= Decimal(str(settings.CALIFICACION_MINIMA_APROBATORIA)) else 'No aprobada'

    def __str__(self):
        return f'{self.inscripcion} · {self.situacion}'


class CambioCalificacion(models.Model):
    calificacion = models.ForeignKey(Calificacion, on_delete=models.PROTECT, related_name='cambios')
    version = models.PositiveIntegerField()
    fecha = models.DateTimeField(auto_now_add=True)
    motivo = models.CharField(max_length=250)
    datos = models.JSONField()

    class Meta:
        ordering = ['-fecha', '-pk']
        verbose_name_plural = 'Cambios de calificaciones'
        constraints = [models.UniqueConstraint(fields=['calificacion', 'version'], name='cambio_calificacion_version_unica')]
