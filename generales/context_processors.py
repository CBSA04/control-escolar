from django.urls import reverse
from usuarios.permisos import rol,perfil,es_gestor,es_admin


def navegacion(request):
    actual=(request.resolver_match.url_name or request.resolver_match.func.__name__) if request.resolver_match else ''
    r=rol(request.user);p=perfil(request.user)
    def item(nombre,ruta,icono,activo=False,kwargs=None): return {'nombre':nombre,'url':reverse(ruta,kwargs=kwargs),'icono':icono,'activo':activo}
    menu=[]
    if request.user.is_authenticated:
        menu.append({'titulo':'Principal','items':[item('Mi portal' if not es_gestor(request.user) else 'Inicio','portal' if not es_gestor(request.user) else 'home','inicio',actual in ('portal','home','inicio','html')),item('Pendientes','homePendientes','notas',actual=='homePendientes')]})
        if es_gestor(request.user):
            cats=[('Carreras','Carreras'),('Planes de estudio','Planes'),('Materias','Materias'),('Docentes','Docentes'),('Aulas','Aulas'),('Periodos escolares','Periodos'),('Grupos','Grupos')]
            menu.append({'titulo':'Catálogos','items':[item(n,'listar'+s,'registro',actual.endswith(s)) for n,s in cats]})
            nombres=[('Alumnos','listarAlumnos','alumnos','/inscripcion/alumnos'),('Inscripciones','homeInscripcion','inscripcion','/inscripcion/inscripciones'),('Horarios','homeHorarios','horarios','/horarios/'),('Calificaciones','homeCalificaciones','notas','/calificaciones/'),('Asistencia','homeAsistencia','asistencia','/asistencia/'),('Reportes','homeReportes','reportes','/reportes/'),('Tutorías','homeTutoria','tutorias','/tutoria/'),('Importar datos','homeImportaciones','reportes','/importaciones/')]
            menu.append({'titulo':'Gestión escolar','items':[item(n,u,i,request.path.startswith(pref)) for n,u,i,pref in nombres]})
        elif r=='alumno' and p and p.alumno_id:
            menu.append({'titulo':'Mi información','items':[item('Mi horario','homeHorarios','horarios',request.path.startswith('/horarios/')),item('Mis calificaciones','historialAcademico','notas',request.path.startswith('/calificaciones/'),{'pk':p.alumno_id}),item('Mi asistencia','asistenciaAlumno','asistencia',request.path.startswith('/asistencia/'),{'pk':p.alumno_id}),item('Mis tutorías','homeTutoria','tutorias',request.path.startswith('/tutoria/'))]})
        elif r in ('docente','tutor'):
            rutas=[('Horarios','homeHorarios','horarios','/horarios/'),('Calificaciones','homeCalificaciones','notas','/calificaciones/'),('Tutorías','homeTutoria','tutorias','/tutoria/')]
            if r=='docente': rutas=[('Mis grupos','listarGrupos','registro','/catalogos/')]+rutas+[('Asistencia','homeAsistencia','asistencia','/asistencia/'),('Reportes','homeReportes','reportes','/reportes/')]
            menu.append({'titulo':'Mi trabajo','items':[item(n,u,i,request.path.startswith(pref)) for n,u,i,pref in rutas]})
        if es_admin(request.user): menu.append({'titulo':'Administración','items':[item('Usuarios y roles','homeUsuarios','alumnos',actual in ('homeUsuarios','crearUsuario','editarUsuario')),item('Bitácora','bitacora','registro',actual=='bitacora'),item('Respaldos','homeRespaldos','reportes',request.path.startswith('/operaciones/respaldos/'))]})
    return {'menu_escolar':menu,'rol_actual':r,'gestor_escolar':es_gestor(request.user),'administrador_escolar':es_admin(request.user),'puede_docente':r in ('administrador','control','docente'),'nombre_rol':dict(__import__('usuarios.models',fromlist=['Perfil']).Perfil.Rol.choices).get(r,r)}
