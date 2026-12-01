from decimal import Decimal
from django.core.management.base import BaseCommand
from django.db import transaction
from inscripcion.models import Inscripcion
from calificaciones.models import Calificacion
from calificaciones.services import guardar_calificacion


class Command(BaseCommand):
    help = 'Agrega evaluaciones ficticias únicamente a las inscripciones DEMO, sin modificar notas existentes.'

    @transaction.atomic
    def handle(self, *args, **options):
        registros = Inscripcion.objects.filter(estado='activa', alumno__matricula__startswith='DEMO-AL', grupo__clave__startswith='DEMO-').order_by('pk')[:20]
        creadas = 0
        for indice, registro in enumerate(registros):
            if indice >= 16 or Calificacion.objects.filter(inscripcion=registro).exists():
                continue
            valores = ([Decimal('55'), Decimal('60'), Decimal('65')] if indice % 5 == 0 else [Decimal(75 + indice % 15), Decimal(80 + indice % 12), Decimal(85 + indice % 10)])
            if indice >= 12:
                valores[2] = None
            datos = {f'parcial_{i}': valor for i, valor in enumerate(valores, 1)}
            datos['observaciones'] = 'Evaluación ficticia para demostrar el sistema.'
            guardar_calificacion(registro.pk, datos, 0, 'Datos de ejemplo: captura inicial')
            creadas += 1
        self.stdout.write(self.style.SUCCESS(f'{creadas} evaluaciones de ejemplo creadas. Las notas existentes se conservaron.'))
