from datetime import datetime, time, timedelta
from django.core.exceptions import ValidationError
from django.core.management.base import BaseCommand
from django.db import transaction
from django.utils import timezone
from catalogos.models import Grupo, Docente
from inscripcion.models import Alumno
from horarios.models import Horario
from horarios.services import guardar_horario
from tutorias.models import AsignacionTutoria, SesionTutoria
from tutorias.services import guardar_asignacion, guardar_sesion


class Command(BaseCommand):
    help = 'Agrega horarios y tutorías ficticias a los registros DEMO, sin reemplazar datos.'

    @transaction.atomic
    def handle(self, *args, **options):
        bloques = asignaciones = sesiones = 0
        grupos = Grupo.objects.filter(clave__startswith='DEMO-', periodo__activo=True).select_related('periodo').order_by('clave')[:20]
        for indice, grupo in enumerate(grupos):
            dia, inicio, fin = indice // 4 + 1, time(8 + indice % 4), time(9 + indice % 4)
            if Horario.objects.filter(grupo=grupo).exists():
                continue
            try:
                guardar_horario(Horario(grupo=grupo, dia=dia, hora_inicio=inicio, hora_fin=fin))
            except ValidationError as error:
                self.stdout.write(f'{grupo.clave}: {" ".join(error.messages)}')
            else:
                bloques += 1
        docentes = list(Docente.objects.filter(clave__startswith='DEMO-').order_by('clave'))
        if not docentes:
            self.stdout.write('No hay docentes DEMO; primero ejecuta cargar_ejemplos.')
            return
        hoy = timezone.localdate()
        proximo_lunes = hoy + timedelta(days=(7 - hoy.weekday()) % 7 or 7)
        lunes_anterior = hoy - timedelta(days=hoy.weekday() + 7)
        alumnos = Alumno.objects.filter(matricula__startswith='DEMO-AL', estado='activo').order_by('matricula')[:10]
        for indice, alumno in enumerate(alumnos):
            inscripcion = alumno.inscripciones.filter(estado='activa', grupo__periodo__activo=True).select_related('grupo__periodo').first()
            if not inscripcion:
                continue
            periodo = inscripcion.grupo.periodo
            asignacion = AsignacionTutoria.objects.filter(alumno=alumno, periodo=periodo).first()
            if not asignacion:
                asignacion = guardar_asignacion(AsignacionTutoria(alumno=alumno, docente=docentes[indice % len(docentes)], periodo=periodo))
                asignaciones += 1
            if asignacion.estado != 'activa':
                continue
            for realizada, base, tema in [(True, lunes_anterior, 'Diagnóstico académico — ejemplo'), (False, proximo_lunes, 'Seguimiento de acuerdos — ejemplo')]:
                if asignacion.sesiones.filter(tema=tema).exists():
                    continue
                fecha = timezone.make_aware(datetime.combine(base + timedelta(days=indice // 5), time(15 + indice % 5)))
                if not periodo.fecha_inicio <= timezone.localtime(fecha).date() <= periodo.fecha_fin:
                    continue
                registro = SesionTutoria(asignacion=asignacion, fecha=fecha, duracion=45, modalidad='presencial', tema=tema, estado='realizada' if realizada else 'programada', acuerdos='Ejemplo ficticio: organizar dos bloques de estudio semanales y revisar ejercicios pendientes.' if realizada else '', fecha_seguimiento=proximo_lunes+timedelta(days=indice // 5) if realizada else None)
                try:
                    guardar_sesion(registro, 0)
                except ValidationError as error:
                    self.stdout.write(f'{alumno.matricula}: {" ".join(error.messages)}')
                else:
                    sesiones += 1
        self.stdout.write(self.style.SUCCESS(f'{bloques} bloques, {asignaciones} asignaciones y {sesiones} sesiones de ejemplo creados.'))
