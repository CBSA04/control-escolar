from django.core.exceptions import ValidationError
from django.db import models
from catalogos.models import Grupo


class BloqueoAgenda(models.Model):
    """Internal singleton, initialized by the migration; serializes agenda writes."""
    marca = models.BooleanField(default=True)


class Horario(models.Model):
    class Dia(models.IntegerChoices):
        LUNES = 1, 'Lunes'
        MARTES = 2, 'Martes'
        MIERCOLES = 3, 'Miércoles'
        JUEVES = 4, 'Jueves'
        VIERNES = 5, 'Viernes'
        SABADO = 6, 'Sábado'
        DOMINGO = 7, 'Domingo'

    grupo = models.ForeignKey(Grupo, on_delete=models.PROTECT, related_name='horarios')
    dia = models.PositiveSmallIntegerField('día de la semana', choices=Dia.choices)
    hora_inicio = models.TimeField('hora de inicio')
    hora_fin = models.TimeField('hora de fin')

    class Meta:
        ordering = ['dia', 'hora_inicio', 'grupo__nombre', 'pk']
        constraints = [
            models.CheckConstraint(condition=models.Q(hora_fin__gt=models.F('hora_inicio')), name='horario_fin_posterior_inicio'),
            models.CheckConstraint(condition=models.Q(dia__gte=1, dia__lte=7), name='horario_dia_valido'),
        ]

    def __str__(self):
        return f'{self.grupo.nombre} · {self.get_dia_display()} {self.hora_inicio:%H:%M}–{self.hora_fin:%H:%M}'

    def clean(self):
        super().clean()
        if self.hora_inicio and self.hora_fin and self.hora_fin <= self.hora_inicio:
            raise ValidationError({'hora_fin': 'La hora de fin debe ser posterior a la de inicio. El bloque debe terminar el mismo día.'})
        if self.grupo_id and self.dia in self.Dia.values and self.hora_inicio and self.hora_fin:
            try:
                self.grupo
            except Grupo.DoesNotExist:
                return
            from .services import validar_horario
            validar_horario(self)
