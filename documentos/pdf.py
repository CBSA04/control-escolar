from decimal import Decimal,ROUND_HALF_UP
from io import BytesIO
from uuid import uuid4
from xml.sax.saxutils import escape
from django.utils import timezone
from reportlab.lib import colors
from reportlab.lib.styles import getSampleStyleSheet,ParagraphStyle
from reportlab.lib.enums import TA_LEFT,TA_CENTER
from reportlab.lib.pagesizes import letter
from reportlab.platypus import SimpleDocTemplate,Paragraph,Spacer,Table,TableStyle,KeepTogether
from calificaciones.models import Calificacion

NAVY=colors.HexColor('#1b3968');TEAL=colors.HexColor('#1b3968');MINT=colors.HexColor('#eef0f5');MUTED=colors.HexColor('#666b73')
STYLES=getSampleStyleSheet()
STYLES.add(ParagraphStyle('CabeceraEscolar',fontName='Helvetica-Bold',fontSize=8.2,leading=12,textColor=NAVY))
STYLES.add(ParagraphStyle('CeldaEscolar',fontName='Helvetica',fontSize=8.4,leading=12,textColor=NAVY,spaceAfter=0))
STYLES.add(ParagraphStyle('TextoEscolar',fontName='Helvetica',fontSize=10,leading=16,textColor=NAVY,spaceAfter=12))
STYLES.add(ParagraphStyle('TituloSeccion',fontName='Helvetica-Bold',fontSize=12,leading=16,textColor=TEAL,spaceAfter=12))
STYLES.add(ParagraphStyle('NotaEscolar',fontName='Helvetica',fontSize=8,leading=12,textColor=MUTED,spaceAfter=10))


def par(valor,estilo='CeldaEscolar'):
    return Paragraph(escape(str(valor if valor is not None else '-').replace('—','-').replace('–','-')).replace('\n','<br/>'),STYLES[estilo])


def construir(titulo,subtitulo,contenido):
    buffer=BytesIO();folio='CE-'+timezone.localdate().strftime('%Y%m%d')+'-'+uuid4().hex[:8].upper()
    doc=SimpleDocTemplate(buffer,pagesize=letter,leftMargin=42,rightMargin=42,topMargin=122,bottomMargin=55,title=titulo,author='Control escolar')
    ahora=timezone.localtime().strftime('%d/%m/%Y %H:%M')
    def marco(canvas,document):
        ancho,alto=letter
        canvas.saveState();canvas.setFillColor(NAVY);canvas.rect(0,alto-95,ancho,95,fill=1,stroke=0)
        canvas.setFillColor(colors.HexColor('#e4e9f2'));canvas.setFont('Helvetica-Bold',9);canvas.drawString(42,alto-28,'CONTROL ESCOLAR')
        canvas.setFillColor(colors.white);canvas.setFont('Helvetica-Bold',20);canvas.drawString(42,alto-55,titulo)
        canvas.setFont('Helvetica',9);canvas.drawString(42,alto-75,subtitulo.replace('—','-').replace('–','-')[:100])
        canvas.setStrokeColor(colors.HexColor('#dedfe3'));canvas.line(42,44,ancho-42,44)
        canvas.setFillColor(MUTED);canvas.setFont('Helvetica',7);canvas.drawString(42,30,folio+' | '+ahora)
        canvas.drawRightString(ancho-42,30,f'Página {document.page}')
        canvas.restoreState()
    doc.build(contenido,onFirstPage=marco,onLaterPages=marco)
    return buffer.getvalue(),folio


def tabla(headers,filas,anchos,compactas=()):
    datos=[[par(h,'CabeceraEscolar') for h in headers]]+[[par(c) for c in fila] for fila in filas]
    if not filas: datos.append([par('Sin registros')]+[par('') for _ in headers[1:]])
    t=Table(datos,colWidths=anchos,repeatRows=1,hAlign='LEFT')
    t.setStyle(TableStyle([('BACKGROUND',(0,0),(-1,0),MINT),('FONTNAME',(0,0),(-1,0),'Helvetica-Bold'),('VALIGN',(0,0),(-1,-1),'TOP'),('LEFTPADDING',(0,0),(-1,-1),8),('RIGHTPADDING',(0,0),(-1,-1),8),('TOPPADDING',(0,0),(-1,-1),9),('BOTTOMPADDING',(0,0),(-1,-1),9),('LINEBELOW',(0,0),(-1,0),.7,colors.HexColor('#d6dce7')),('LINEBELOW',(0,1),(-1,-1),.35,colors.HexColor('#e1e2e6')),('ROWBACKGROUNDS',(0,1),(-1,-1),[colors.white,colors.HexColor('#f8f8fa')])]))
    for columna in compactas:
        t.setStyle(TableStyle([('LEFTPADDING',(columna,0),(columna,-1),3),('RIGHTPADDING',(columna,0),(columna,-1),3)]))
    return t


def boleta(alumno,registros,periodo=None):
    contenido=[par(alumno.nombre+' '+alumno.apellidos,'TituloSeccion'),par(f'Matrícula: {alumno.matricula}\nCarrera: {alumno.plan.carrera.nombre}\nPlan: {alumno.plan.nombre}','TextoEscolar')]
    filas=[];valores=[]
    for r in registros:
        try: nota=r.calificacion
        except Calificacion.DoesNotExist: nota=None
        promedio=nota.promedio if nota else None
        filas.append([r.grupo.materia.nombre,r.grupo.periodo.nombre,*[str(getattr(nota,c)) if nota and getattr(nota,c) is not None else '-' for c in ('parcial_1','parcial_2','parcial_3')],str(promedio) if promedio is not None else '-',nota.situacion if nota else 'Pendiente',r.get_estado_display()])
        if r.estado=='activa' and promedio is not None: valores.append(promedio)
    contenido.append(tabla(['Materia','Periodo','P1','P2','P3','Prom.','Situación','Inscripción'],filas,[136,90,36,36,36,48,76,70],compactas=(2,3,4,5)))
    promedio=(sum(valores)/Decimal(len(valores))).quantize(Decimal('.01'),rounding=ROUND_HALF_UP) if valores else None
    contenido.extend([Spacer(1,18),par('Promedio simple de evaluaciones completas: '+(str(promedio) if promedio is not None else 'Pendiente'),'TituloSeccion'),par('Las evaluaciones incompletas y las inscripciones canceladas se excluyen del promedio. Los ceros son calificaciones registradas; los guiones indican un parcial pendiente.','NotaEscolar'),par('Documento de consulta generado por el sistema. Requiere validación de la institución para uso oficial.','NotaEscolar')])
    return construir('Boleta de calificaciones',periodo.nombre if periodo else 'Todos los periodos',contenido)


def constancia(alumno,registros,periodo=None):
    activos=[r for r in registros if r.estado=='activa']
    from django.core.exceptions import ValidationError
    if not activos: raise ValidationError('No hay inscripciones activas para emitir esta constancia.')
    contenido=[par('Constancia de inscripción','TituloSeccion'),par(f'Se hace constar que {alumno.nombre} {alumno.apellidos}, con matrícula {alumno.matricula}, tiene inscripciones activas registradas en el sistema de control escolar.','TextoEscolar'),par(f'Carrera: {alumno.plan.carrera.nombre}\nPlan de estudio: {alumno.plan.nombre}\nSemestre actual: {alumno.semestre}','TextoEscolar'),tabla(['Materia','Grupo','Periodo'],[[r.grupo.materia.nombre,r.grupo.nombre,r.grupo.periodo.nombre] for r in activos],[225,135,168]),Spacer(1,20),par('Esta constancia refleja los registros vigentes al momento de su emisión. No incluye firma ni sello institucional.','TextoEscolar'),Spacer(1,24),par('Validación de la institución: __________________________________','TextoEscolar')]
    return construir('Constancia de inscripción',periodo.nombre if periodo else 'Inscripciones activas',contenido)


def lista_grupo(grupo,registros):
    contenido=[par(grupo.materia.nombre,'TituloSeccion'),par(f'Grupo: {grupo.nombre}\nDocente: {grupo.docente.nombre}\nAula: {grupo.aula.nombre}\nPeriodo: {grupo.periodo.nombre}','TextoEscolar'),tabla(['Matrícula','Alumno','Inscripción'],[[r.alumno.matricula,f'{r.alumno.nombre} {r.alumno.apellidos}',r.get_estado_display()] for r in registros],[120,300,108]),Spacer(1,16),par('Lista generada a partir de las inscripciones del grupo.','NotaEscolar')]
    return construir('Lista de grupo',grupo.periodo.nombre,contenido)
