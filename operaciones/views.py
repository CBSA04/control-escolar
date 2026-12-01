from datetime import timedelta
from django.contrib import messages
from django.contrib.auth import logout
from django.core.exceptions import ValidationError
from django.core.paginator import Paginator
from django.db.models import Q,Exists,OuterRef
from django.http import FileResponse,Http404
from django.shortcuts import get_object_or_404,redirect,render
from django.utils import timezone
from django.views.decorators.http import require_http_methods
from catalogos.models import Periodo,Grupo
from inscripcion.models import Inscripcion
from asistencia.models import RegistroAsistencia,JornadaAsistencia
from tutorias.models import SesionTutoria
from usuarios.permisos import es_gestor,perfil,rol,grupos_visibles,inscripciones_visibles,puede_capturar_grupo
from usuarios.contexto import registrar_evento
from .forms import MotivoForm,AutorizacionForm
from .services import pendientes_periodo,cerrar_periodo,reabrir_periodo
from .models import AutorizacionCorreccion
from .respaldos import listar_respaldos,obtener_archivo,inspeccionar_respaldo,restaurar
from respaldar import crear_respaldo


def homePendientes(request):
    inscripciones=inscripciones_visibles(request.user).filter(estado='activa',grupo__periodo__cerrado=False)
    if rol(request.user)=='docente': inscripciones=inscripciones.filter(grupo__docente_id=perfil(request.user).docente_id)
    if rol(request.user)=='tutor': inscripciones=Inscripcion.objects.none()
    notas=inscripciones.filter(Q(calificacion__isnull=True)|Q(calificacion__parcial_1__isnull=True)|Q(calificacion__parcial_2__isnull=True)|Q(calificacion__parcial_3__isnull=True)).select_related('alumno','grupo__materia')
    grupos=grupos_visibles(request.user)
    asistencia=RegistroAsistencia.objects.filter(inscripcion_id__in=inscripciones_visibles(request.user).values('pk'),jornada__grupo__in=grupos,jornada__grupo__periodo__cerrado=False,estado='pendiente').select_related('jornada__grupo','inscripcion__alumno')
    sesiones=SesionTutoria.objects.select_related('asignacion__alumno','asignacion__docente')
    if not es_gestor(request.user):
        p=perfil(request.user)
        sesiones=sesiones.filter(asignacion__alumno_id=p.alumno_id) if rol(request.user)=='alumno' else sesiones.filter(asignacion__docente_id=p.docente_id)
    vencidas=sesiones.filter(estado='programada',fecha__lt=timezone.now())
    seguimientos=sesiones.filter(estado='realizada',fecha_seguimiento__lt=timezone.localdate(),seguimiento_cumplido=False)
    periodo_id=request.GET.get('periodo','')
    periodo=Periodo.objects.filter(pk=int(periodo_id)).first() if periodo_id.isdigit() else None
    periodos=Periodo.objects.filter(pk__in=grupos.values('periodo_id')).distinct().order_by('-fecha_inicio')
    if periodo:
        notas=notas.filter(grupo__periodo=periodo)
        asistencia=asistencia.filter(jornada__grupo__periodo=periodo)
        vencidas=vencidas.filter(asignacion__periodo=periodo)
        seguimientos=seguimientos.filter(asignacion__periodo=periodo)
        grupos=grupos.filter(periodo=periodo)
    hoy=timezone.localdate()
    sin_lista=grupos.filter(periodo__cerrado=False,periodo__fecha_inicio__lte=hoy,periodo__fecha_fin__gte=hoy,horarios__dia=hoy.isoweekday(),inscripciones__estado='activa').annotate(lista_hoy=Exists(JornadaAsistencia.objects.filter(grupo_id=OuterRef('pk'),fecha=hoy))).filter(lista_hoy=False).distinct()
    return render(request,'operaciones/pendientes.html',{'periodos':periodos,'periodo':periodo,'notas':notas[:8],'total_notas':notas.count(),'asistencias':asistencia[:8],'total_asistencias':asistencia.count(),'vencidas':vencidas[:8],'total_vencidas':vencidas.count(),'seguimientos':seguimientos[:8],'total_seguimientos':seguimientos.count(),'sin_lista':sin_lista[:8],'total_sin_lista':sin_lista.count()})


@require_http_methods(['GET','POST'])
def cerrarPeriodo(request,pk):
    periodo=get_object_or_404(Periodo,pk=pk)
    form=MotivoForm(request.POST if request.method=='POST' else None)
    if request.method=='POST' and form.is_valid():
        try: cerrar_periodo(pk,request.user,form.cleaned_data['motivo'])
        except ValidationError as error: form.add_error(None,error.messages)
        else:
            messages.success(request,'Periodo cerrado. Sus registros académicos quedaron protegidos.')
            return redirect('listarPeriodos')
    return render(request,'operaciones/periodo.html',{'periodo':periodo,'form':form,'pendientes':pendientes_periodo(periodo)})


@require_http_methods(['GET','POST'])
def reabrirPeriodo(request,pk):
    periodo=get_object_or_404(Periodo,pk=pk)
    form=MotivoForm(request.POST if request.method=='POST' else None)
    if request.method=='POST' and form.is_valid():
        try: reabrir_periodo(pk,request.user,form.cleaned_data['motivo'])
        except ValidationError as error: form.add_error(None,error.messages)
        else:
            messages.success(request,'Periodo reabierto. El motivo quedó registrado en la bitácora.')
            return redirect('listarPeriodos')
    return render(request,'operaciones/periodo.html',{'periodo':periodo,'form':form,'reabrir':True,'pendientes':pendientes_periodo(periodo)})


@require_http_methods(['GET','POST'])
def autorizarCorreccion(request,tipo,pk):
    if tipo=='calificacion':
        objeto=get_object_or_404(Inscripcion.objects.select_related('grupo__periodo','alumno'),pk=pk);grupo=objeto.grupo
    elif tipo=='asistencia':
        objeto=get_object_or_404(JornadaAsistencia.objects.select_related('grupo__periodo'),pk=pk);grupo=objeto.grupo
    else: raise Http404
    form=AutorizacionForm(request.POST if request.method=='POST' else None)
    if request.method=='POST' and form.is_valid():
        usuario=form.cleaned_data['usuario']
        if not grupo.periodo.cerrado: form.add_error(None,'El periodo está abierto; no requiere autorización especial.')
        elif not puede_capturar_grupo(usuario,grupo): form.add_error('usuario','El usuario no tiene permiso de captura sobre este grupo.')
        else:
            AutorizacionCorreccion.objects.create(periodo=grupo.periodo,tipo=tipo,objeto_id=pk,autorizado=usuario,otorgada_por=request.user,motivo=form.cleaned_data['motivo'],vence=timezone.now()+timedelta(hours=form.cleaned_data['horas']))
            messages.success(request,'Autorización registrada para una sola corrección, hasta su vencimiento.')
            return redirect('listarPeriodos')
    return render(request,'operaciones/autorizacion.html',{'form':form,'objeto':objeto,'grupo':grupo,'tipo':tipo})


def homeRespaldos(request):
    return render(request,'operaciones/respaldos.html',{'pagina':Paginator(listar_respaldos(),20).get_page(request.GET.get('page'))})


@require_http_methods(['POST'])
def crearRespaldo(request):
    try:
        archivo=crear_respaldo()
        registrar_evento('crear_respaldo','sistema.respaldo',archivo.name,'Respaldo manual verificado')
        messages.success(request,'Respaldo creado y verificado.')
    except Exception as error: messages.error(request,'No se pudo crear el respaldo: '+str(error))
    return redirect('homeRespaldos')


def descargarRespaldo(request,token):
    try: archivo=obtener_archivo(token)
    except ValidationError as error: raise Http404(' '.join(error.messages))
    registrar_evento('descargar_respaldo','sistema.respaldo',archivo.name,'Descarga de respaldo')
    return FileResponse(open(archivo,'rb'),as_attachment=True,filename=archivo.name)


@require_http_methods(['GET'])
def previsualizarRestauracion(request,token):
    try: revision=inspeccionar_respaldo(token,request.user)
    except Exception as error:
        messages.error(request,'No se puede restaurar esta copia: '+(' '.join(error.messages) if isinstance(error,ValidationError) else str(error)))
        return redirect('homeRespaldos')
    return render(request,'operaciones/restaurar.html',{'revision':revision})


@require_http_methods(['POST'])
def restaurarRespaldo(request):
    if request.POST.get('frase')!='RESTAURAR' or request.POST.get('confirmar')!='on':
        messages.error(request,'Escribe RESTAURAR y confirma la recuperación de datos.')
        return redirect('homeRespaldos')
    try: restaurar(request.POST.get('confirmacion',''),request.user)
    except Exception as error:
        messages.error(request,'No se restauraron los datos: '+(' '.join(error.messages) if isinstance(error,ValidationError) else str(error)))
        return redirect('homeRespaldos')
    logout(request)
    messages.success(request,'Datos restaurados. Inicia sesión con las credenciales del respaldo. Se guardó una copia previa para deshacer la restauración.')
    return redirect('login')
