import csv
from io import StringIO
from django.utils import timezone
from inscripcion.models import Alumno, Inscripcion
from calificaciones.models import Calificacion
from asistencia.models import RegistroAsistencia
from usuarios.permisos import alumnos_visibles,inscripciones_visibles


def filtrar_inscripciones(datos,usuario=None):
    base=inscripciones_visibles(usuario) if usuario is not None else Inscripcion.objects.all()
    registros = base.select_related('alumno__plan__carrera', 'grupo__materia', 'grupo__periodo', 'calificacion')
    if datos.get('periodo'): registros = registros.filter(grupo__periodo=datos['periodo'])
    if datos.get('grupo'): registros = registros.filter(grupo=datos['grupo'])
    return registros.order_by('alumno__apellidos', 'alumno__nombre', 'grupo__nombre', 'pk')


def generar_reporte(datos,usuario=None):
    tipo = datos['tipo']
    if tipo == 'alumnos':
        registros = (alumnos_visibles(usuario) if usuario is not None else Alumno.objects.all()).select_related('plan__carrera')
        if datos.get('periodo') or datos.get('grupo'):
            registros = registros.filter(pk__in=filtrar_inscripciones(datos,usuario).values('alumno_id'))
        headers = ['Matrícula','Nombre','Apellidos','Carrera','Plan','Semestre','Estado','Correo','Teléfono']
        rows = ([a.matricula,a.nombre,a.apellidos,a.plan.carrera.nombre,a.plan.nombre,a.semestre,a.get_estado_display(),a.correo,a.telefono] for a in registros.iterator())
    elif tipo == 'inscripciones':
        headers = ['Matrícula','Alumno','Materia','Grupo','Periodo','Estado de inscripción','Fecha de inscripción']
        rows = ([r.alumno.matricula,f'{r.alumno.nombre} {r.alumno.apellidos}',r.grupo.materia.nombre,r.grupo.nombre,r.grupo.periodo.nombre,r.get_estado_display(),timezone.localtime(r.fecha_inscripcion).strftime('%d/%m/%Y %H:%M')] for r in filtrar_inscripciones(datos,usuario).iterator())
    elif tipo == 'calificaciones':
        headers = ['Matrícula','Alumno','Materia','Grupo','Periodo','Estado de inscripción','Parcial 1','Parcial 2','Parcial 3','Promedio','Situación académica']
        def filas():
            for r in filtrar_inscripciones(datos,usuario).iterator():
                try: nota = r.calificacion
                except Calificacion.DoesNotExist: nota = None
                valores = [getattr(nota,campo) if nota else None for campo in ('parcial_1','parcial_2','parcial_3','promedio')]
                yield [r.alumno.matricula,f'{r.alumno.nombre} {r.alumno.apellidos}',r.grupo.materia.nombre,r.grupo.nombre,r.grupo.periodo.nombre,r.get_estado_display(),*[str(valor) if valor is not None else '' for valor in valores],nota.situacion if nota else 'Pendiente']
        rows = filas()
    else:
        registros = RegistroAsistencia.objects.filter(inscripcion_id__in=inscripciones_visibles(usuario).values('pk') if usuario is not None else Inscripcion.objects.values('pk')).select_related('inscripcion__alumno','jornada__grupo__materia','jornada__grupo__periodo')
        if datos.get('periodo'): registros = registros.filter(jornada__grupo__periodo=datos['periodo'])
        if datos.get('grupo'): registros = registros.filter(jornada__grupo=datos['grupo'])
        if datos.get('desde'): registros = registros.filter(jornada__fecha__gte=datos['desde'])
        if datos.get('hasta'): registros = registros.filter(jornada__fecha__lte=datos['hasta'])
        headers = ['Fecha','Matrícula','Alumno','Materia','Grupo','Periodo','Asistencia','Observación','Estado actual de inscripción']
        rows = ([r.jornada.fecha.isoformat(),r.inscripcion.alumno.matricula,f'{r.inscripcion.alumno.nombre} {r.inscripcion.alumno.apellidos}',r.jornada.grupo.materia.nombre,r.jornada.grupo.nombre,r.jornada.grupo.periodo.nombre,r.get_estado_display(),r.observacion,r.inscripcion.get_estado_display()] for r in registros.order_by('-jornada__fecha','jornada__grupo__nombre','inscripcion__alumno__apellidos','pk').iterator())
    return headers, rows


def celda_csv(valor):
    # Prevent spreadsheet apps from executing formulas contained in user text.
    if isinstance(valor, str):
        limpio = valor.lstrip('\ufeff \t\r\n')
        if (limpio and limpio[0] in '=+-@') or valor.startswith(('\t','\r','\n')):
            return "'" + valor
    return valor


def contenido_csv(headers, filas):
    yield '\ufeff'
    buffer = StringIO(newline='')
    writer = csv.writer(buffer)
    for fila in [headers]:
        writer.writerow(fila)
        yield buffer.getvalue()
        buffer.seek(0); buffer.truncate(0)
    for fila in filas:
        writer.writerow([celda_csv(valor) for valor in fila])
        yield buffer.getvalue()
        buffer.seek(0); buffer.truncate(0)
