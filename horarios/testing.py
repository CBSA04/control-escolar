from datetime import timedelta
from django.utils import timezone
from catalogos.models import Carrera, Plan, Materia, Docente, Aula, Periodo, Grupo
from inscripcion.models import Alumno


def contexto(cls):
    hoy = timezone.localdate()
    cls.lunes = hoy + timedelta(days=(7 - hoy.weekday()) % 7 or 7)
    cls.carrera = Carrera.objects.create(clave='ISC', nombre='Sistemas', duracion=9)
    cls.plan = Plan.objects.create(clave='P1', nombre='Plan de sistemas', carrera=cls.carrera)
    cls.materia1 = Materia.objects.create(clave='M1', nombre='Programación', plan=cls.plan, semestre=1, creditos=5)
    cls.materia2 = Materia.objects.create(clave='M2', nombre='Redes', plan=cls.plan, semestre=1, creditos=5)
    cls.docente1 = Docente.objects.create(clave='D1', nombre='Ana Docente', correo='ana@example.com', especialidad='Software')
    cls.docente2 = Docente.objects.create(clave='D2', nombre='Luis Docente', correo='luis@example.com', especialidad='Redes')
    cls.aula1 = Aula.objects.create(clave='A1', nombre='Laboratorio 1', edificio='A', capacidad=30)
    cls.aula2 = Aula.objects.create(clave='A2', nombre='Laboratorio 2', edificio='B', capacidad=30)
    cls.periodo = Periodo.objects.create(clave='ACT', nombre='Periodo actual', fecha_inicio=hoy-timedelta(days=90), fecha_fin=hoy+timedelta(days=90))
    cls.grupo1 = Grupo.objects.create(clave='G1', nombre='Sistemas 1A', materia=cls.materia1, docente=cls.docente1, aula=cls.aula1, periodo=cls.periodo, cupo=20)
    cls.grupo2 = Grupo.objects.create(clave='G2', nombre='Sistemas 1B', materia=cls.materia2, docente=cls.docente2, aula=cls.aula2, periodo=cls.periodo, cupo=20)
    cls.alumno1 = Alumno.objects.create(matricula='AL1', nombre='Ana', apellidos='Pérez', plan=cls.plan, semestre=1)
    cls.alumno2 = Alumno.objects.create(matricula='AL2', nombre='Luis', apellidos='Torres', plan=cls.plan, semestre=1)
