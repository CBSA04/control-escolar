from datetime import timedelta
from django.core.exceptions import ValidationError
from django.core.validators import MinValueValidator, MaxValueValidator
from django.db import models
from django.db.models import Q
from django.utils import timezone
from catalogos.models import Docente, Periodo
from inscripcion.models import Alumno, Inscripcion


class AsignacionTutoria(models.Model):
    class Estado(models.TextChoices):
        ACTIVA = 'activa', 'Activa'
        FINALIZADA = 'finalizada', 'Finalizada'

    alumno = models.ForeignKey(Alumno, on_delete=models.PROTECT, related_name='tutorias')
    docente = models.ForeignKey(Docente, on_delete=models.PROTECT, verbose_name='tutor')
    periodo = models.ForeignKey(Periodo, on_delete=models.PROTECT)
    estado = models.CharField(max_length=12, choices=Estado.choices, default=Estado.ACTIVA)
    fecha_registro = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = 'asignación de tutor'
        verbose_name_plural = 'Asignaciones de tutor'
        ordering = ['alumno__apellidos', 'alumno__nombre', 'pk']
        constraints = [models.UniqueConstraint(fields=['alumno', 'periodo'], name='tutor_unico_por_alumno_periodo')]

    def __str__(self):
        return f'{self.alumno.matricula} · {self.docente.nombre} · {self.periodo.nombre}'

    def clean(self):
        super().clean()
        if self.estado == self.Estado.ACTIVA:
            if self.alumno_id and Alumno.objects.filter(pk=self.alumno_id).exclude(estado='activo').exists():
                raise ValidationError({'alumno': 'La asignación activa requiere un alumno activo.'})
            if self.periodo_id and Periodo.objects.filter(pk=self.periodo_id, activo=False).exists():
                raise ValidationError({'periodo': 'Elige un periodo activo para asignar al tutor.'})
        if self.pk and self.sesiones.exists():
            anterior = AsignacionTutoria.objects.get(pk=self.pk)
            for campo in ('alumno', 'docente', 'periodo'):
                if getattr(anterior, campo + '_id') != getattr(self, campo + '_id'):
                    raise ValidationError({campo: 'Esta asignación ya tiene sesiones. Conserva sus datos para mantener el historial.'})
            if self.estado == self.Estado.FINALIZADA and self.sesiones.filter(estado='programada').exists():
                raise ValidationError({'estado': 'Realiza o cancela las sesiones programadas antes de finalizar la asignación.'})


class SesionTutoria(models.Model):
    class Estado(models.TextChoices):
        PROGRAMADA = 'programada', 'Programada'
        REALIZADA = 'realizada', 'Realizada'
        CANCELADA = 'cancelada', 'Cancelada'

    asignacion = models.ForeignKey(AsignacionTutoria, on_delete=models.PROTECT, related_name='sesiones')
    fecha = models.DateTimeField('fecha y hora')
    duracion = models.PositiveSmallIntegerField('duración en minutos', default=60, validators=[MinValueValidator(15), MaxValueValidator(180)])
    modalidad = models.CharField(max_length=12, choices=[('presencial', 'Presencial'), ('virtual', 'Virtual')], default='presencial')
    tema = models.CharField(max_length=120)
    estado = models.CharField(max_length=12, choices=Estado.choices, default=Estado.PROGRAMADA)
    acuerdos = models.TextField(blank=True, max_length=2000)
    seguimiento_cumplido = models.BooleanField(default=False)
    fecha_seguimiento = models.DateField('fecha de seguimiento', null=True, blank=True)
    version = models.PositiveIntegerField(default=1, editable=False)
    actualizado = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = 'sesión de tutoría'
        verbose_name_plural = 'Sesiones de tutoría'
        ordering = ['-fecha', '-pk']
        constraints = [models.CheckConstraint(condition=Q(duracion__gte=15, duracion__lte=180), name='tutoria_duracion_valida')]

    @property
    def fin(self):
        return self.fecha + timedelta(minutes=self.duracion)

    def __str__(self):
        return f'{self.tema} · {self.fecha:%d/%m/%Y %H:%M}'

    def clean(self):
        super().clean()
        if self.estado == self.Estado.REALIZADA and not self.acuerdos.strip():
            raise ValidationError({'acuerdos': 'Registra los acuerdos o resultados de la sesión realizada.'})
        if not self.asignacion_id or not self.fecha or not self.duracion:
            return
        try:
            asignacion = self.asignacion
        except AsignacionTutoria.DoesNotExist:
            return
        if timezone.is_naive(self.fecha):
            self.fecha = timezone.make_aware(self.fecha, timezone.get_current_timezone())
        inicio, fin = timezone.localtime(self.fecha), timezone.localtime(self.fin)
        if inicio.date() != fin.date():
            raise ValidationError({'duracion': 'La sesión debe terminar el mismo día.'})
        if self.seguimiento_cumplido and not self.fecha_seguimiento:
            raise ValidationError({'seguimiento_cumplido': 'Indica la fecha de seguimiento antes de marcarlo como atendido.'})
        if self.fecha_seguimiento and self.fecha_seguimiento < inicio.date():
            raise ValidationError({'fecha_seguimiento': 'El seguimiento debe ser el mismo día de la sesión o posterior.'})
        if not asignacion.periodo.fecha_inicio <= inicio.date() <= asignacion.periodo.fecha_fin:
            raise ValidationError({'fecha': 'La sesión debe estar dentro de las fechas del periodo de la asignación.'})
        if self.estado == self.Estado.REALIZADA and self.fecha > timezone.now():
            raise ValidationError({'estado': 'Una sesión futura debe permanecer programada hasta que se realice.'})
        if asignacion.estado != AsignacionTutoria.Estado.ACTIVA:
            # Existing records remain viewable; finalized assignments are immutable.
            raise ValidationError('La asignación está finalizada. Sus sesiones se conservan para consulta.')
        if self.estado == self.Estado.CANCELADA:
            return
        candidatos = SesionTutoria.objects.exclude(estado='cancelada').exclude(pk=self.pk).filter(fecha__lt=self.fin, fecha__gt=self.fecha - timedelta(minutes=180)).filter(Q(asignacion__docente=asignacion.docente) | Q(asignacion__alumno=asignacion.alumno)).select_related('asignacion')
        if any(otra.fin > self.fecha for otra in candidatos):
            raise ValidationError('La sesión se cruza con otra tutoría del tutor o del alumno.')
        from horarios.models import Horario
        grupos_alumno = Inscripcion.objects.filter(alumno=asignacion.alumno, estado='activa').values('grupo_id')
        choque = Horario.objects.filter(dia=inicio.isoweekday(), hora_inicio__lt=fin.time(), hora_fin__gt=inicio.time(), grupo__periodo__fecha_inicio__lte=inicio.date(), grupo__periodo__fecha_fin__gte=inicio.date()).filter(Q(grupo__docente=asignacion.docente) | Q(grupo_id__in=grupos_alumno)).exists()
        if choque:
            raise ValidationError('La sesión se cruza con una clase del tutor o del alumno.')


class CambioSesion(models.Model):
    version = models.PositiveIntegerField()
    sesion = models.ForeignKey(SesionTutoria, on_delete=models.PROTECT, related_name='cambios')
    fecha = models.DateTimeField(auto_now_add=True)
    datos = models.JSONField()

    class Meta:
        ordering = ['-fecha', '-pk']
        constraints = [models.UniqueConstraint(fields=['sesion', 'version'], name='sesion_version_historial_unica')]
