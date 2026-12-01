"""Copia consistente de SQLite y del proyecto; utilizable desde la aplicación o CLI."""
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo
import argparse,hashlib,json,os,sqlite3,tempfile,zipfile

ROOT=Path(__file__).resolve().parent
EXCLUIR={'.venv','__pycache__','.git','respaldos','respaldos-automaticos','node_modules'}


def crear_respaldo(destino=None,automatico=False):
    if os.environ.get('DB_ENGINE','sqlite')=='postgresql':
        raise RuntimeError('El respaldo integrado corresponde a SQLite. PostgreSQL requiere su propio respaldo de servidor.')
    salida=Path(destino) if destino else ROOT/'respaldos'
    salida.mkdir(parents=True,exist_ok=True)
    ahora=datetime.now(ZoneInfo('America/Mexico_City'))
    nombre=salida/f'proy1-{ahora:%Y%m%d-%H%M%S-%f}.zip'
    with tempfile.TemporaryDirectory() as temporal:
        copia=Path(temporal)/'dbsdycn.sqlite3'
        db=ROOT/'dbsdycn.sqlite3'
        if not db.exists(): raise RuntimeError('No se encontró la base de datos del proyecto.')
        with sqlite3.connect(db.as_uri()+'?mode=ro',uri=True) as origen,sqlite3.connect(copia) as destino_db:
            origen.backup(destino_db)
            if destino_db.execute('PRAGMA integrity_check').fetchone()[0]!='ok': raise RuntimeError('La base no pasó la verificación de integridad.')
            migraciones=[list(fila) for fila in destino_db.execute('SELECT app,name FROM django_migrations ORDER BY app,name')]
        manifest={'creado':ahora.isoformat(),'automatico':automatico,'base_sha256':hashlib.sha256(copia.read_bytes()).hexdigest(),'migraciones':migraciones}
        try:
            with zipfile.ZipFile(nombre,'w',zipfile.ZIP_DEFLATED) as archivo:
                for f in ROOT.rglob('*'):
                    relativo=f.relative_to(ROOT)
                    if not f.is_file() or f.is_symlink() or any(parte in EXCLUIR for parte in relativo.parts): continue
                    if f.name=='.DS_Store' or f.name.startswith(('ACCESOS','.escritura.lock','dbsdycn.sqlite3','.credenciales')): continue
                    if salida==f.parent or salida in f.parents: continue
                    archivo.write(f,Path('proy1')/relativo)
                archivo.write(copia,'proy1/dbsdycn.sqlite3')
                archivo.writestr('manifest.json',json.dumps(manifest,ensure_ascii=False,indent=2))
            with zipfile.ZipFile(nombre) as archivo:
                if archivo.testzip() is not None: raise RuntimeError('El archivo de respaldo no pasó la verificación.')
        except Exception:
            nombre.unlink(missing_ok=True)
            raise
    os.chmod(nombre,0o600)
    return nombre


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--destino')
    parser.add_argument('--automatico',action='store_true')
    args=parser.parse_args()
    print(f'Respaldo guardado en: {crear_respaldo(args.destino,args.automatico)}')
