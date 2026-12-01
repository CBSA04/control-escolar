from datetime import date
from django.core.management.base import BaseCommand
from django.db import transaction
from catalogos.models import Carrera, Plan, Materia, Docente, Aula, Periodo, Grupo


class Command(BaseCommand):
    help = 'Agrega datos académicos ficticios sin sobrescribir registros ni duplicarlos al repetir el comando.'

    @transaction.atomic
    def handle(self, *args, **options):
        nuevos = 0

        def obtener(modelo, clave, **datos):
            nonlocal nuevos
            objeto, creado = modelo.objects.get_or_create(clave=clave, defaults=datos)
            if creado:
                objeto.full_clean()
                nuevos += 1
            return objeto

        carreras = [
            ('SIS', 'Ingeniería en Sistemas Computacionales', ['Fundamentos de programación', 'Matemáticas discretas', 'Bases de datos', 'Ingeniería de software']),
            ('ADM', 'Licenciatura en Administración', ['Fundamentos de administración', 'Contabilidad financiera', 'Mercadotecnia', 'Gestión de proyectos']),
            ('IND', 'Ingeniería Industrial', ['Introducción a la ingeniería industrial', 'Estadística aplicada', 'Estudio del trabajo', 'Control de calidad']),
            ('CON', 'Contador Público', ['Contabilidad básica', 'Costos empresariales', 'Auditoría', 'Finanzas corporativas']),
            ('TIC', 'Ingeniería en Tecnologías de la Información', ['Introducción a las TIC', 'Redes de computadoras', 'Desarrollo web', 'Seguridad informática']),
        ]
        docentes = [obtener(Docente, f'DEMO-D{i:02}', nombre=nombre, correo=f'docente.demo{i}@example.com', especialidad=especialidad)
                    for i, (nombre, especialidad) in enumerate([
                        ('Ana Torres — ejemplo', 'Programación'), ('Luis Mendoza — ejemplo', 'Matemáticas'),
                        ('María López — ejemplo', 'Administración'), ('Jorge Ramírez — ejemplo', 'Ingeniería industrial'),
                        ('Sofía Hernández — ejemplo', 'Contabilidad'), ('Pedro Castillo — ejemplo', 'Redes y telecomunicaciones'),
                        ('Elena Ruiz — ejemplo', 'Finanzas'), ('Diego Morales — ejemplo', 'Desarrollo web'),
                    ], 1)]
        aulas = [obtener(Aula, f'DEMO-A{i:02}', nombre=nombre, edificio=edificio, capacidad=capacidad)
                 for i, (nombre, edificio, capacidad) in enumerate([
                     ('Aula 101 — ejemplo', 'A', 40), ('Aula 102 — ejemplo', 'A', 35),
                     ('Laboratorio de cómputo — ejemplo', 'B', 30), ('Laboratorio de redes — ejemplo', 'B', 25),
                     ('Aula 201 — ejemplo', 'C', 45), ('Sala de proyectos — ejemplo', 'C', 20),
                 ], 1)]
        periodos = [obtener(Periodo, f'DEMO-{anio}{letra}', nombre=f'{nombre} {anio} — ejemplo',
                            fecha_inicio=date(anio, inicio, 10), fecha_fin=date(anio, fin, 20),
                            activo=(anio == 2026 and letra == 'B'))
                    for anio, letra, nombre, inicio, fin in [
                        (2026, 'A', 'Enero-junio', 1, 6), (2026, 'B', 'Agosto-diciembre', 8, 12),
                        (2027, 'A', 'Enero-junio', 1, 6), (2027, 'B', 'Agosto-diciembre', 8, 12),
                    ]]
        contador = 0
        for codigo, nombre, asignaturas in carreras:
            carrera = obtener(Carrera, f'DEMO-{codigo}', nombre=nombre, duracion=9)
            plan = obtener(Plan, f'DEMO-{codigo}-2026', nombre=f'Plan {codigo} 2026 — ejemplo', carrera=carrera)
            for semestre, asignatura in enumerate(asignaturas, 1):
                materia = obtener(Materia, f'DEMO-{codigo}-{semestre:02}', nombre=asignatura, plan=plan, semestre=semestre, creditos=5)
                aula = aulas[contador % len(aulas)]
                obtener(Grupo, f'DEMO-G{contador+1:02}', nombre=f'{codigo} {semestre}A — ejemplo', materia=materia,
                        docente=docentes[contador % len(docentes)], aula=aula, periodo=periodos[1], cupo=min(25, aula.capacidad))
                contador += 1
        self.stdout.write(self.style.SUCCESS(f'{nuevos} registros de ejemplo creados. Los registros existentes se conservaron.'))
