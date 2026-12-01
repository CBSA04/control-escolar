from pathlib import Path
from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand
from django.db import transaction
from django.utils.crypto import get_random_string
from usuarios.models import Perfil
from catalogos.models import Docente
from inscripcion.models import Alumno


class Command(BaseCommand):
    help='Crea accesos iniciales nuevos sin modificar usuarios ni contraseñas existentes.'
    def add_arguments(self,parser):
        parser.add_argument('--archivo',default=str(Path(settings.BASE_DIR)/'ACCESOS_INICIALES.txt'))
        parser.add_argument('--sin-cambio',action='store_true',help='Solo para una copia de pruebas: omite el cambio inicial obligatorio.')
    @transaction.atomic
    def handle(self,*args,**options):
        User=get_user_model();creados=[]
        def cuenta(nombre,rol,alumno=None,docente=None,propietario=False):
            if User.objects.filter(username=nombre).exists(): return
            if alumno and Perfil.objects.filter(alumno=alumno).exists(): return
            if docente and Perfil.objects.filter(docente=docente).exists(): return
            clave=get_random_string(22)
            usuario=User.objects.create_user(username=nombre,password=clave,is_staff=propietario,is_superuser=propietario)
            Perfil.objects.create(usuario=usuario,rol=rol,alumno=alumno,docente=docente,requiere_cambio=not options['sin_cambio'])
            creados.append((nombre,clave,rol,str(alumno or docente or 'Gestión del sistema')))
        cuenta('gestion_admin','administrador',propietario=True)
        cuenta('control_escolar','control')
        docentes=list(Docente.objects.filter(clave__startswith='DEMO-').order_by('clave'))
        for i,docente in enumerate(docentes,1): cuenta(f'docente_{i:02}','tutor' if i==len(docentes) else 'docente',docente=docente)
        for i,alumno in enumerate(Alumno.objects.filter(matricula__startswith='DEMO-AL').order_by('matricula'),1): cuenta(f'alumno_{i:03}','alumno',alumno=alumno)
        if creados:
            archivo=Path(options['archivo']);archivo.parent.mkdir(parents=True,exist_ok=True)
            if archivo.exists():
                raise RuntimeError('El archivo de accesos ya existe. Usa otra ruta para no perder credenciales anteriores.')
            with open(archivo,'x',encoding='utf-8') as f:
                f.write('ACCESOS INICIALES - CONTROL ESCOLAR\n\nURL: http://127.0.0.1:8000/cuenta/ingresar/\nCada cuenta nueva debe cambiar su contraseña al ingresar.\nLos usuarios que ya existían conservan sus credenciales.\nGuarda este archivo en un lugar privado. No se incluye en los respaldos.\n\n')
                for nombre,clave,rol,entidad in creados:
                    f.write(f'Usuario: {nombre}\nContraseña inicial: {clave}\nRol: {rol}\nVinculación: {entidad}\n\n')
            archivo.chmod(0o600)
        self.stdout.write(self.style.SUCCESS(f'{len(creados)} cuentas nuevas creadas. Las cuentas existentes se conservaron.'))
