from django.core.exceptions import PermissionDenied
from django.db.models import Q
from catalogos.models import Grupo
from inscripcion.models import Alumno, Inscripcion
from .models import Perfil


def perfil(usuario):
    if not getattr(usuario,'is_authenticated',False): return None
    try: return usuario.perfil_escolar
    except Perfil.DoesNotExist: return None


def rol(usuario):
    if getattr(usuario,'is_authenticated',False) and usuario.is_superuser: return 'administrador'
    p=perfil(usuario)
    return p.rol if p else 'sin_asignar'


def es_gestor(usuario): return rol(usuario) in ('administrador','control')
def es_admin(usuario): return rol(usuario)=='administrador'


def alumnos_visibles(usuario):
    if es_gestor(usuario): return Alumno.objects.all()
    p=perfil(usuario)
    if not p: return Alumno.objects.none()
    if p.rol=='alumno': return Alumno.objects.filter(pk=p.alumno_id)
    if p.rol=='docente': return Alumno.objects.filter(Q(inscripciones__grupo__docente_id=p.docente_id)|Q(tutorias__docente_id=p.docente_id)).distinct()
    if p.rol=='tutor': return Alumno.objects.filter(tutorias__docente_id=p.docente_id).distinct()
    return Alumno.objects.none()


def grupos_visibles(usuario):
    if es_gestor(usuario): return Grupo.objects.all()
    p=perfil(usuario)
    if not p: return Grupo.objects.none()
    if p.rol=='alumno': return Grupo.objects.filter(inscripciones__alumno_id=p.alumno_id).distinct()
    if p.rol=='docente': return Grupo.objects.filter(docente_id=p.docente_id)
    if p.rol=='tutor': return Grupo.objects.filter(inscripciones__alumno__tutorias__docente_id=p.docente_id).distinct()
    return Grupo.objects.none()


def inscripciones_visibles(usuario):
    if es_gestor(usuario): return Inscripcion.objects.all()
    p=perfil(usuario)
    if not p: return Inscripcion.objects.none()
    if p.rol=='alumno': return Inscripcion.objects.filter(alumno_id=p.alumno_id)
    if p.rol=='docente': return Inscripcion.objects.filter(Q(grupo__docente_id=p.docente_id)|Q(alumno__tutorias__docente_id=p.docente_id)).distinct()
    if p.rol=='tutor': return Inscripcion.objects.filter(alumno__tutorias__docente_id=p.docente_id).distinct()
    return Inscripcion.objects.none()


def puede_capturar_grupo(usuario, grupo):
    if es_gestor(usuario): return True
    p=perfil(usuario)
    return bool(p and p.rol=='docente' and grupo.docente_id==p.docente_id)


def exigir_alumno(usuario,pk):
    if not alumnos_visibles(usuario).filter(pk=pk).exists(): raise PermissionDenied('No tienes acceso a este alumno.')


def exigir_grupo(usuario,pk,captura=False):
    grupo=Grupo.objects.filter(pk=pk).first()
    if grupo is None: return
    if captura:
        permitido=puede_capturar_grupo(usuario,grupo)
    else: permitido=grupos_visibles(usuario).filter(pk=pk).exists()
    if not permitido: raise PermissionDenied('El grupo no está asignado a tu cuenta.')
