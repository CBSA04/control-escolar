from django.core.management.base import BaseCommand
from django.core.exceptions import ValidationError
from django.db import transaction
from catalogos.models import Plan, Grupo
from inscripcion.models import Alumno, Inscripcion
from inscripcion.services import inscribir


class Command(BaseCommand):
    help = 'Carga alumnos e inscripciones ficticias sobre los catálogos DEMO, sin modificar los registros existentes.'

    @transaction.atomic
    def handle(self, *args, **options):
        planes = list(Plan.objects.filter(clave__startswith='DEMO-').order_by('clave'))
        if not planes:
            self.stdout.write('Primero ejecuta: python manage.py cargar_ejemplos')
            return
        nombres = [('Ana', 'Torres Ejemplo'), ('Luis', 'Pérez Ejemplo'), ('María', 'López Ejemplo'), ('Jorge', 'Ruiz Ejemplo'), ('Elena', 'García Ejemplo'), ('Diego', 'Santos Ejemplo'), ('Sofía', 'Castro Ejemplo'), ('Pedro', 'Díaz Ejemplo'), ('Lucía', 'Mora Ejemplo'), ('Daniel', 'Vega Ejemplo')]
        nuevos = altas = 0
        for indice, (nombre, apellidos) in enumerate(nombres, 1):
            plan = planes[(indice - 1) // 2 % len(planes)]
            alumno, creado = Alumno.objects.get_or_create(matricula=f'DEMO-AL{indice:03}', defaults={'nombre': nombre, 'apellidos': apellidos, 'correo': f'alumno.demo{indice}@example.com', 'plan': plan, 'semestre': 1})
            nuevos += int(creado)
            grupos = Grupo.objects.filter(clave__startswith='DEMO-', periodo__activo=True, materia__plan=alumno.plan).order_by('clave')[:2]
            for grupo in grupos:
                if Inscripcion.objects.filter(alumno=alumno, grupo=grupo).exists():
                    continue
                try:
                    inscribir(alumno.pk, grupo.pk)
                except ValidationError as error:
                    self.stdout.write(f'{alumno.matricula}: {" ".join(error.messages)}')
                else:
                    altas += 1
        self.stdout.write(self.style.SUCCESS(f'{nuevos} alumnos y {altas} inscripciones de ejemplo creados.'))
