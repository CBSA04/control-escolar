from contextlib import contextmanager
from pathlib import Path
from urllib.parse import quote
import fcntl
from django.conf import settings
from django.core.exceptions import PermissionDenied
from django.shortcuts import redirect
from django.urls import reverse
from django.utils.deprecation import MiddlewareMixin
from .contexto import _usuario_actual
from .permisos import rol,perfil,es_gestor,es_admin,exigir_alumno,exigir_grupo


@contextmanager
def escritura_exclusiva():
    with open(Path(settings.BASE_DIR)/'.escritura.lock','a') as lock:
        fcntl.flock(lock.fileno(),fcntl.LOCK_EX)
        try: yield
        finally: fcntl.flock(lock.fileno(),fcntl.LOCK_UN)


class AccesoEscolarMiddleware(MiddlewareMixin):
    def __call__(self, request):
        token=_usuario_actual.set(request.user)
        try:
            if request.method in ('POST','PUT','PATCH','DELETE'):
                with escritura_exclusiva(): return super().__call__(request)
            return super().__call__(request)
        finally: _usuario_actual.reset(token)

    def process_view(self,request,view_func,view_args,view_kwargs):
        nombre=request.resolver_match.url_name or view_func.__name__
        if request.path.startswith(settings.STATIC_URL) or nombre in ('login','salud'): return None
        if request.path.startswith('/admin/'):
            if not request.user.is_authenticated: return None
            if not es_admin(request.user): raise PermissionDenied('El administrador está reservado a las cuentas administrativas.')
            return None
        if not request.user.is_authenticated:
            return redirect(reverse('login')+'?next='+quote(request.get_full_path(),safe=''))
        if nombre in ('logout','cambiarClave','claveCambiada'): return None
        p=perfil(request.user)
        if p and p.requiere_cambio: return redirect('cambiarClave')
        r=rol(request.user)
        if r=='sin_asignar': raise PermissionDenied('Tu cuenta necesita un rol escolar. Solicita la asignación al administrador.')
        if es_admin(request.user): return None
        solo_admin={'homeUsuarios','crearUsuario','editarUsuario','bitacora','homeRespaldos','crearRespaldo','descargarRespaldo','previsualizarRestauracion','restaurarRespaldo','autorizarCorreccion','revocarCorreccion','reabrirPeriodo'}
        if nombre in solo_admin: raise PermissionDenied('Esta operación requiere el rol Administrador.')
        if r=='control': return None
        comunes={'portal','home','inicio','html','homeHorarios','homeCalificaciones','historialAcademico','historialCambios','detalleAlumno','asistenciaAlumno','homeTutoria','detalleTutoria','detalleSesion','boletaPdf','constanciaPdf','homePendientes'}
        docente={'listarGrupos','capturarCalificacion','homeAsistencia','capturarAsistencia','detalleAsistencia','homeReportes','grupoPdf','crearSesion','editarSesion'}
        tutor={'crearSesion','editarSesion'}
        if nombre not in comunes | (docente if r=='docente' else tutor if r=='tutor' else set()):
            raise PermissionDenied('Tu rol no permite acceder a esta operación.')
        pk=view_kwargs.get('pk')
        if nombre in ('detalleAlumno','asistenciaAlumno','historialAcademico','boletaPdf','constanciaPdf') and pk: exigir_alumno(request.user,pk)
        if nombre in ('capturarAsistencia','grupoPdf') and pk: exigir_grupo(request.user,pk,captura=True)
        if nombre in ('capturarCalificacion','historialCambios') and pk:
            from inscripcion.models import Inscripcion
            registro=Inscripcion.objects.filter(pk=pk).first()
            if registro:
                if nombre=='capturarCalificacion': exigir_grupo(request.user,registro.grupo_id,captura=True)
                else: exigir_alumno(request.user,registro.alumno_id)
        if nombre=='detalleAsistencia' and pk:
            from asistencia.models import JornadaAsistencia
            jornada=JornadaAsistencia.objects.filter(pk=pk).first()
            if jornada: exigir_grupo(request.user,jornada.grupo_id,captura=True)
        if nombre in ('detalleTutoria','crearSesion','detalleSesion','editarSesion') and pk:
            from tutorias.models import AsignacionTutoria,SesionTutoria
            asignacion=AsignacionTutoria.objects.filter(pk=pk).first() if nombre in ('detalleTutoria','crearSesion') else getattr(SesionTutoria.objects.filter(pk=pk).first(),'asignacion',None)
            if asignacion:
                permitido=(r=='alumno' and asignacion.alumno_id==p.alumno_id and nombre in ('detalleTutoria','detalleSesion')) or (r in ('docente','tutor') and asignacion.docente_id==p.docente_id)
                if not permitido: raise PermissionDenied('La tutoría no está asignada a tu cuenta.')
        return None
