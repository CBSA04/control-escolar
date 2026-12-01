import csv,hashlib,io,unicodedata,zipfile
from pathlib import Path
from django.core.exceptions import ValidationError
from django.db import transaction,IntegrityError
from django.utils import timezone
from openpyxl import load_workbook
from catalogos.models import Carrera,Plan,Materia,Docente,Aula,Periodo,Grupo
from catalogos.forms import CarreraForm,PlanForm,MateriaForm,DocenteForm,AulaForm,PeriodoForm,GrupoForm
from inscripcion.forms import AlumnoForm
from inscripcion.models import Alumno
from horarios.services import bloquear_agenda
from .models import LoteImportacion

CONFIG={
 'alumnos':(Alumno,AlumnoForm,['matricula','nombre','apellidos','plan_clave','semestre','estado','correo','telefono'],['matricula','nombre','apellidos','plan_clave'],{'plan_clave':('plan',Plan)}),
 'carreras':(Carrera,CarreraForm,['clave','nombre','duracion'],['clave','nombre','duracion'],{}),
 'planes':(Plan,PlanForm,['clave','nombre','carrera_clave'],['clave','nombre','carrera_clave'],{'carrera_clave':('carrera',Carrera)}),
 'materias':(Materia,MateriaForm,['clave','nombre','plan_clave','semestre','creditos'],['clave','nombre','plan_clave','semestre','creditos'],{'plan_clave':('plan',Plan)}),
 'docentes':(Docente,DocenteForm,['clave','nombre','correo','especialidad'],['clave','nombre','correo','especialidad'],{}),
 'aulas':(Aula,AulaForm,['clave','nombre','edificio','capacidad'],['clave','nombre','edificio','capacidad'],{}),
 'periodos':(Periodo,PeriodoForm,['clave','nombre','fecha_inicio','fecha_fin','activo'],['clave','nombre','fecha_inicio','fecha_fin'],{}),
 'grupos':(Grupo,GrupoForm,['clave','nombre','materia_clave','docente_clave','aula_clave','periodo_clave','cupo'],['clave','nombre','materia_clave','docente_clave','aula_clave','periodo_clave','cupo'],{'materia_clave':('materia',Materia),'docente_clave':('docente',Docente),'aula_clave':('aula',Aula),'periodo_clave':('periodo',Periodo)}),
}


def normalizar(valor):
    valor=''.join(c for c in unicodedata.normalize('NFKD',str(valor or '').strip().lower()) if not unicodedata.combining(c))
    return valor.replace(' ','_')


def leer_archivo(archivo):
    contenido=archivo.read(5*1024*1024+1)
    if len(contenido)>5*1024*1024: raise ValidationError('El archivo no debe superar 5 MB.')
    extension=Path(archivo.name).suffix.lower()
    if extension=='.csv':
        try: texto=contenido.decode('utf-8-sig')
        except UnicodeDecodeError as error: raise ValidationError('Guarda el CSV con codificación UTF-8.') from error
        try: dialecto=csv.Sniffer().sniff(texto[:8192],delimiters=',;\t')
        except csv.Error: dialecto=csv.excel
        tabla=list(csv.reader(io.StringIO(texto),dialecto))
    elif extension=='.xlsx':
        try:
            with zipfile.ZipFile(io.BytesIO(contenido)) as z:
                if len(z.infolist())>5000 or sum(i.file_size for i in z.infolist())>25*1024*1024: raise ValidationError('El Excel excede el tamaño permitido al descomprimirse.')
            libro=load_workbook(io.BytesIO(contenido),read_only=True,data_only=False,keep_links=False)
            if len(libro.worksheets)!=1: raise ValidationError('Usa un Excel con una sola hoja para esta importación.')
            tabla=[]
            for fila in libro.worksheets[0].iter_rows():
                if len(tabla)>1001: raise ValidationError('Se permiten hasta 1000 filas por archivo.')
                if any(c.data_type=='f' for c in fila): raise ValidationError('El Excel contiene fórmulas. Sustitúyelas por valores antes de importar.')
                tabla.append([c.value.isoformat()[:10] if hasattr(c.value,'isoformat') else str(c.value).strip() if c.value is not None else '' for c in fila])
            libro.close()
        except ValidationError: raise
        except Exception as error: raise ValidationError('No se pudo leer el archivo Excel.') from error
    else: raise ValidationError('Selecciona un archivo .csv o .xlsx.')
    tabla=[fila for fila in tabla if any(str(c or '').strip() for c in fila)]
    if len(tabla)<2: raise ValidationError('El archivo debe tener encabezados y al menos una fila de datos.')
    if len(tabla)>1001: raise ValidationError('Se permiten hasta 1000 filas por archivo.')
    encabezados=[normalizar(v) for v in tabla[0]]
    if not all(encabezados) or len(encabezados)!=len(set(encabezados)): raise ValidationError('Revisa los encabezados vacíos o repetidos.')
    filas=[]
    for numero,valores in enumerate(tabla[1:],2):
        if len(valores)!=len(encabezados): raise ValidationError(f'La fila {numero} tiene un número de columnas distinto al encabezado.')
        filas.append({campo:str(valor).strip() if valor is not None else '' for campo,valor in zip(encabezados,valores)})
    return filas,hashlib.sha256(contenido).hexdigest()


def validar_filas(tipo,filas):
    if tipo not in CONFIG: raise ValidationError('Tipo de importación no válido.')
    modelo,Form,campos,requeridos,relaciones=CONFIG[tipo]
    errores=[];formularios=[];vistos=set()
    for indice,fila in enumerate(filas,2):
        fallos=[]
        desconocidos=set(fila)-set(campos)
        faltantes=set(requeridos)-set(fila)
        if desconocidos: fallos.append('Columnas no reconocidas: '+', '.join(sorted(desconocidos)))
        if faltantes: fallos.append('Faltan columnas: '+', '.join(sorted(faltantes)))
        datos={k:v for k,v in fila.items() if k in campos and k not in relaciones}
        clave_campo='matricula' if tipo=='alumnos' else 'clave'
        clave=datos.get(clave_campo,'').strip().upper()
        datos[clave_campo]=clave
        if clave in vistos: fallos.append('La clave o matrícula se repite dentro del archivo.')
        vistos.add(clave)
        if clave and modelo.objects.filter(**{clave_campo+'__iexact':clave}).exists(): fallos.append('La clave o matrícula ya existe; esta carga no reemplaza registros.')
        for columna,(campo,Relacionado) in relaciones.items():
            valor=fila.get(columna,'')
            candidatos=list(Relacionado.objects.filter(clave__iexact=valor)[:2])
            if len(candidatos)!=1: fallos.append(f'{columna}: la clave no existe o corresponde a varios registros.')
            else: datos[campo]=candidatos[0].pk
        if tipo=='alumnos':
            datos.setdefault('semestre','1');datos.setdefault('estado','activo')
            if not datos.get('semestre'): datos['semestre']='1'
            if not datos.get('estado'): datos['estado']='activo'
        if tipo=='periodos':
            activo=normalizar(datos.get('activo','si'))
            if activo not in ('si','true','1','activo','no','false','0','inactivo'): fallos.append('activo: usa sí/no o 1/0.')
            datos['activo']=activo in ('si','true','1','activo')
        form=Form(datos)
        if not form.is_valid():
            for campo,mensajes in form.errors.items():
                fallos.extend([f'{campo}: {mensaje}' for mensaje in mensajes])
        if fallos: errores.append({'fila':indice,'mensajes':fallos})
        formularios.append(form)
    return formularios,errores


def preparar(tipo,archivo,usuario):
    filas,huella=leer_archivo(archivo)
    _,errores=validar_filas(tipo,filas)
    return LoteImportacion.objects.create(usuario=usuario,tipo=tipo,archivo=Path(archivo.name).name[:200],huella=huella,filas=filas,errores=errores)


@transaction.atomic
def aplicar(lote_id,usuario):
    bloquear_agenda()
    lote=LoteImportacion.objects.select_for_update().get(pk=lote_id)
    if lote.usuario_id!=usuario.pk and not usuario.is_superuser:
        from usuarios.permisos import es_admin
        if not es_admin(usuario): raise ValidationError('El lote pertenece a otro usuario.')
    if lote.aplicado: raise ValidationError('Este lote ya fue aplicado; no se duplicaron registros.')
    formularios,errores=validar_filas(lote.tipo,lote.filas)
    if errores: raise ValidationError('Los datos contienen errores o cambiaron desde la vista previa. Corrige el archivo y genera un nuevo lote.')
    creados=[]
    try:
        for form in formularios: creados.append(form.save().pk)
    except IntegrityError as error: raise ValidationError('Los datos cambiaron durante la carga. No se importó ninguna fila.') from error
    lote.aplicado=True;lote.aplicado_en=timezone.now();lote.resultados={'creados':len(creados),'ids':creados}
    lote.save(update_fields=['aplicado','aplicado_en','resultados'])
    return lote
