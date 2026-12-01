from django.core.exceptions import ValidationError
from django.core.validators import MinValueValidator, MaxValueValidator, RegexValidator
from django.db import models
from catalogos.models import Plan, Grupo


class Alumno(models.Model):
    class Estado(models.TextChoices):
        ACTIVO = 'activo', 'Activo'
        BAJA = 'baja', 'Baja'
        EGRESADO = 'egresado', 'Egresado'

    matricula = models.CharField('matrícula', max_length=20, unique=True)
    nombre = models.CharField(max_length=80)
    apellidos = models.CharField(max_length=120)
    correo = models.EmailField('correo electrónico', blank=True)
    telefono = models.CharField('teléfono', max_length=20, blank=True, validators=[RegexValidator(r'^\+?[0-9 ()-]{7,20}$', 'Escribe un teléfono válido de 7 a 20 caracteres.')])
    plan = models.ForeignKey(Plan, on_delete=models.PROTECT, verbose_name='plan de estudio')
    semestre = models.PositiveSmallIntegerField(default=1, validators=[MinValueValidator(1), MaxValueValidator(20)])
    estado = models.CharField(max_length=10, choices=Estado.choices, default=Estado.ACTIVO)
    fecha_registro = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['apellidos', 'nombre', 'pk']

    def __str__(self):
        return f'{self.matricula} · {self.nombre} {self.apellidos}'

    def clean(self):
        super().clean()
        if self.plan_id and self.semestre and self.semestre > self.plan.carrera.duracion:
            raise ValidationError({'semestre': 'El semestre no puede superar la duración de la carrera.'})
        if self.pk and self.estado != self.Estado.ACTIVO and self.tutorias.filter(estado='activa').exists():
            raise ValidationError({'estado': 'Finaliza las asignaciones de tutoría antes de cambiar el estado académico.'})
        if self.pk and self.inscripciones.filter(estado='activa').exists():
            anterior = Alumno.objects.get(pk=self.pk)
            errores = {}
            if anterior.plan_id != self.plan_id:
                errores['plan'] = 'Cancela las inscripciones activas antes de cambiar el plan de estudio.'
            if self.estado != self.Estado.ACTIVO:
                errores['estado'] = 'Cancela las inscripciones activas antes de dar de baja o egresar al alumno.'
            if errores:
                raise ValidationError(errores)


class Inscripcion(models.Model):
    class Estado(models.TextChoices):
        ACTIVA = 'activa', 'Activa'
        CANCELADA = 'cancelada', 'Cancelada'

    alumno = models.ForeignKey(Alumno, on_delete=models.PROTECT, related_name='inscripciones')
    grupo = models.ForeignKey(Grupo, on_delete=models.PROTECT, related_name='inscripciones')
    estado = models.CharField(max_length=10, choices=Estado.choices, default=Estado.ACTIVA)
    fecha_inscripcion = models.DateTimeField(auto_now_add=True)
    fecha_actualizacion = models.DateTimeField(auto_now=True)
    fecha_cancelacion = models.DateTimeField(null=True, blank=True)
    motivo_cancelacion = models.CharField('motivo de cancelación', max_length=250, blank=True)

    class Meta:
        verbose_name = 'inscripción'
        verbose_name_plural = 'Inscripciones'
        ordering = ['-fecha_inscripcion', '-pk']
        constraints = [models.UniqueConstraint(fields=['alumno', 'grupo'], name='inscripcion_alumno_grupo_unica')]

    def __str__(self):
        return f'{self.alumno.matricula} · {self.grupo.nombre}'


class MovimientoInscripcion(models.Model):
    inscripcion = models.ForeignKey(Inscripcion, on_delete=models.PROTECT, related_name='movimientos')
    accion = models.CharField('acción', max_length=15, choices=[('alta', 'Inscripción'), ('cancelacion', 'Cancelación'), ('reactivacion', 'Reinscripción')])
    fecha = models.DateTimeField(auto_now_add=True)
    motivo = models.CharField(max_length=250, blank=True)

    class Meta:
        ordering = ['-fecha', '-pk']
        verbose_name_plural = 'Movimientos de inscripción'
