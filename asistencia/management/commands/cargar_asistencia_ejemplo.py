from django.core.management.base import BaseCommand
from django.core.exceptions import ValidationError
from django.db import transaction
from django.utils import timezone
from catalogos.models import Grupo
from asistencia.models import JornadaAsistencia
from asistencia.services import lista_inscritos, guardar_lista


class Command(BaseCommand):
    help = 'Carga asistencia ficticia para hoy solo en grupos y alumnos DEMO, sin reemplazar listas existentes.'

    @transaction.atomic
    def handle(self,*args,**options):
        fecha=timezone.localdate()
        grupos=Grupo.objects.filter(clave__startswith='DEMO-',horarios__dia=fecha.isoweekday(),periodo__fecha_inicio__lte=fecha,periodo__fecha_fin__gte=fecha).distinct().order_by('clave')
        jornadas=registros=indice=0
        estados=['presente','retardo','falta','justificada','pendiente']
        for grupo in grupos:
            if JornadaAsistencia.objects.filter(grupo=grupo,fecha=fecha).exists(): continue
            alumnos=lista_inscritos(grupo,fecha)
            if not alumnos or any(not r.alumno.matricula.startswith('DEMO-AL') for r in alumnos): continue
            lineas=[]
            for inscripcion in alumnos:
                estado=estados[indice%len(estados)]
                indice+=1
                lineas.append({'inscripcion':inscripcion.pk,'estado':estado,'observacion':'Ejemplo ficticio: actividad académica autorizada.' if estado=='justificada' else ''})
            try:
                guardar_lista(grupo,fecha,lineas,0,observaciones='Lista ficticia para demostrar el registro de asistencia.',motivo='Datos de ejemplo: captura inicial')
            except ValidationError as error:
                self.stdout.write(' '.join(error.messages))
            else:
                jornadas+=1; registros+=len(lineas)
        self.stdout.write(self.style.SUCCESS(f'{jornadas} jornadas y {registros} registros de asistencia de ejemplo creados.'))
