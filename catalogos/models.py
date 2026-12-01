from django.db import models
from django.conf import settings
from django.core.validators import MinValueValidator, MaxValueValidator

# Create your models here.
class Carrera(models.Model):
    # Atributos 
    clave = models.CharField(max_length=10,unique=True)
    nombre = models.CharField(max_length=50)
    duracion = models.PositiveSmallIntegerField(default=10, validators=[MinValueValidator(1), MaxValueValidator(20)])

    # Métodos
    def __str__(self):
        return self.nombre

class Plan(models.Model):
    clave = models.CharField(max_length=20)
    nombre = models.CharField(max_length=50)
    carrera = models.ForeignKey(Carrera,on_delete=models.PROTECT)

    def __str__(self):
        return self.nombre

    class Meta:
        verbose_name_plural = 'Planes de Estudio'


class Materia(models.Model):
    clave = models.CharField(max_length=20, unique=True)
    nombre = models.CharField(max_length=100)
    plan = models.ForeignKey(Plan, on_delete=models.PROTECT, verbose_name='plan de estudio')
    semestre = models.PositiveSmallIntegerField(validators=[MinValueValidator(1), MaxValueValidator(20)])
    creditos = models.PositiveSmallIntegerField(verbose_name='créditos', validators=[MinValueValidator(1), MaxValueValidator(30)])

    def __str__(self):
        return self.nombre


class Docente(models.Model):
    clave = models.CharField(max_length=20, unique=True)
    nombre = models.CharField(max_length=100)
    correo = models.EmailField(unique=True)
    especialidad = models.CharField(max_length=100)

    def __str__(self):
        return self.nombre


class Aula(models.Model):
    clave = models.CharField(max_length=20, unique=True)
    nombre = models.CharField(max_length=100)
    edificio = models.CharField(max_length=50)
    capacidad = models.PositiveSmallIntegerField(validators=[MinValueValidator(1)])

    def __str__(self):
        return self.nombre


class Periodo(models.Model):
    cerrado = models.BooleanField(default=False)
    cerrado_en = models.DateTimeField(null=True, blank=True)
    cerrado_por = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name='periodos_cerrados')
    clave = models.CharField(max_length=20, unique=True)
    nombre = models.CharField(max_length=100)
    fecha_inicio = models.DateField(verbose_name='fecha de inicio')
    fecha_fin = models.DateField(verbose_name='fecha de fin')
    activo = models.BooleanField(default=True)

    def __str__(self):
        return self.nombre

    class Meta:
        verbose_name = 'periodo escolar'
        verbose_name_plural = 'Periodos escolares'


class Grupo(models.Model):
    clave = models.CharField(max_length=20, unique=True)
    nombre = models.CharField(max_length=100)
    materia = models.ForeignKey(Materia, on_delete=models.PROTECT)
    docente = models.ForeignKey(Docente, on_delete=models.PROTECT)
    aula = models.ForeignKey(Aula, on_delete=models.PROTECT)
    periodo = models.ForeignKey(Periodo, on_delete=models.PROTECT, verbose_name='periodo escolar')
    cupo = models.PositiveSmallIntegerField(validators=[MinValueValidator(1)])

    def __str__(self):
        return self.nombre
