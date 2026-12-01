from hashlib import sha256
from pathlib import Path
import json,sqlite3,tempfile,zipfile
from django.conf import settings
from django.core import signing
from django.core.exceptions import ValidationError
from django.db import connections
from usuarios.contexto import registrar_evento
from respaldar import crear_respaldo


def carpetas():
    rutas={'local':Path(settings.BASE_DIR)/'respaldos'}
    extra=getattr(settings,'BACKUP_EXTRA_DIR',None)
    if extra and Path(extra).exists(): rutas['automatico']=Path(extra)
    return rutas


def listar_respaldos():
    resultado=[]
    for origen,ruta in carpetas().items():
        if not ruta.exists(): continue
        for archivo in ruta.glob('proy1-*.zip'):
            if archivo.is_symlink(): continue
            resultado.append({'nombre':archivo.name,'tamano':round(archivo.stat().st_size/1024/1024,2),'fecha':archivo.stat().st_mtime,'origen':origen,'token':signing.dumps([origen,archivo.name],salt='backup-path')})
    return sorted(resultado,key=lambda r:r['fecha'],reverse=True)


def obtener_archivo(token):
    try: origen,nombre=signing.loads(token,salt='backup-path')
    except Exception as error: raise ValidationError('El respaldo seleccionado no es válido.') from error
    if origen not in carpetas() or Path(nombre).name!=nombre or not nombre.startswith('proy1-') or not nombre.endswith('.zip'): raise ValidationError('Ruta de respaldo no válida.')
    archivo=carpetas()[origen]/nombre
    if not archivo.is_file() or archivo.is_symlink(): raise ValidationError('No se encontró el respaldo.')
    return archivo


def inspeccionar_respaldo(token,usuario):
    archivo=obtener_archivo(token)
    if settings.DATABASES['default']['ENGINE']!='django.db.backends.sqlite3': raise ValidationError('La restauración integrada está disponible para SQLite.')
    with zipfile.ZipFile(archivo) as z:
        try: info=z.getinfo('proy1/dbsdycn.sqlite3')
        except KeyError as error: raise ValidationError('El ZIP no contiene la base de datos esperada.') from error
        if info.file_size>500*1024*1024: raise ValidationError('El respaldo excede el tamaño permitido para restauración integrada.')
        datos=z.read(info)
        manifest=json.loads(z.read('manifest.json')) if 'manifest.json' in z.namelist() else {}
    digest=sha256(datos).hexdigest()
    if manifest.get('base_sha256') and digest!=manifest['base_sha256']: raise ValidationError('La huella de integridad no coincide con la base respaldada.')
    with tempfile.TemporaryDirectory() as temporal:
        db=Path(temporal)/'validacion.sqlite3';db.write_bytes(datos)
        try:
            with sqlite3.connect(db.as_uri()+'?mode=ro',uri=True) as source:
                if source.execute('PRAGMA integrity_check').fetchone()[0]!='ok' or source.execute('PRAGMA foreign_key_check').fetchone(): raise ValidationError('La base de respaldo tiene inconsistencias.')
                tablas={r[0] for r in source.execute("SELECT name FROM sqlite_master WHERE type='table'")}
                if 'usuarios_perfil' not in tablas: raise ValidationError('El respaldo corresponde a una versión anterior del sistema.')
                migraciones=set(source.execute('SELECT app,name FROM django_migrations'))
                from django.db import connection
                with connection.cursor() as cursor:
                    cursor.execute('SELECT app,name FROM django_migrations');actuales=set(cursor.fetchall())
                if migraciones!=actuales: raise ValidationError('La estructura del respaldo pertenece a otra versión del sistema. Usa su proyecto completo para recuperarlo.')
                cuenta=source.execute('SELECT id,is_superuser FROM auth_user WHERE id=? AND username=? AND is_active=1',(usuario.pk,usuario.username)).fetchone()
                if not cuenta: raise ValidationError('Tu cuenta administrativa no existe activa en este respaldo. Elige una copia que conserve tu acceso.')
                if not cuenta[1] and not source.execute("SELECT 1 FROM usuarios_perfil WHERE usuario_id=? AND rol='administrador'",(usuario.pk,)).fetchone(): raise ValidationError('El respaldo no conserva tu rol administrativo.')
                alumnos=source.execute('SELECT COUNT(*) FROM inscripcion_alumno').fetchone()[0]
                inscripciones=source.execute('SELECT COUNT(*) FROM inscripcion_inscripcion').fetchone()[0]
        except sqlite3.DatabaseError as error: raise ValidationError('La base de respaldo no es válida.') from error
    return {'nombre':archivo.name,'hash':digest,'manifest':manifest,'alumnos':alumnos,'inscripciones':inscripciones,'confirmacion':signing.dumps({'archivo':token,'hash':digest,'usuario':usuario.pk},salt='restore-preview')}


def restaurar(confirmacion,usuario):
    try: firmado=signing.loads(confirmacion,salt='restore-preview',max_age=900)
    except Exception as error: raise ValidationError('La vista previa venció o no es válida. Vuelve a revisar el respaldo.') from error
    if firmado['usuario']!=usuario.pk: raise ValidationError('La confirmación pertenece a otro usuario.')
    revision=inspeccionar_respaldo(firmado['archivo'],usuario)
    if revision['hash']!=firmado['hash']: raise ValidationError('El archivo cambió después de la vista previa. Revísalo de nuevo.')
    anterior=crear_respaldo()
    archivo=obtener_archivo(firmado['archivo'])
    with tempfile.TemporaryDirectory() as temporal:
        path=Path(temporal)/'restauracion.sqlite3'
        with zipfile.ZipFile(archivo) as z: path.write_bytes(z.read('proy1/dbsdycn.sqlite3'))
        connections.close_all()
        with sqlite3.connect(path.as_uri()+'?mode=ro',uri=True) as src,sqlite3.connect(settings.DATABASES['default']['NAME'],timeout=30) as dst:
            src.backup(dst)
        connections.close_all()
    registrar_evento('restaurar_respaldo','sistema.respaldo',archivo.name,'Base de datos restaurada desde una copia validada',{'respaldo_previo':anterior.name},usuario=usuario)
    return anterior
