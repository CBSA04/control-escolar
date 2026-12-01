from django.core.exceptions import ValidationError
from django.http import HttpResponse, Http404
from django.shortcuts import get_object_or_404,redirect
from django.contrib import messages
from catalogos.models import Grupo,Periodo
from inscripcion.models import Alumno
from usuarios.permisos import inscripciones_visibles,grupos_visibles
from usuarios.contexto import registrar_evento
from .pdf import boleta,constancia,lista_grupo


def _respuesta(datos,folio,nombre,usuario):
    registrar_evento('emitir_pdf','documentos.pdf',folio,nombre)
    response=HttpResponse(datos,content_type='application/pdf')
    response['Content-Disposition']=f'inline; filename="{nombre}-{folio}.pdf"'
    response['Cache-Control']='private, no-store'
    return response


def _alumno(request,pk):
    alumno=get_object_or_404(Alumno.objects.select_related('plan__carrera'),pk=pk)
    registros=inscripciones_visibles(request.user).filter(alumno=alumno).select_related('grupo__materia','grupo__periodo','calificacion').order_by('-grupo__periodo__fecha_inicio','grupo__materia__nombre')
    periodo=None
    if request.GET.get('periodo'):
        try: periodo_id=int(request.GET['periodo'])
        except (ValueError,TypeError): raise Http404('Periodo no válido.')
        periodo=get_object_or_404(Periodo,pk=periodo_id)
        registros=registros.filter(grupo__periodo=periodo)
    return alumno,list(registros),periodo


def boletaPdf(request,pk):
    alumno,registros,periodo=_alumno(request,pk)
    datos,folio=boleta(alumno,registros,periodo)
    return _respuesta(datos,folio,'boleta',request.user)


def constanciaPdf(request,pk):
    alumno,registros,periodo=_alumno(request,pk)
    try: datos,folio=constancia(alumno,registros,periodo)
    except ValidationError as error:
        messages.error(request,' '.join(error.messages));return redirect('detalleAlumno',pk=pk)
    return _respuesta(datos,folio,'constancia',request.user)


def grupoPdf(request,pk):
    grupo=get_object_or_404(Grupo.objects.select_related('materia','docente','aula','periodo'),pk=pk)
    registros=inscripciones_visibles(request.user).filter(grupo=grupo).select_related('alumno').order_by('alumno__apellidos','alumno__nombre')
    datos,folio=lista_grupo(grupo,list(registros))
    return _respuesta(datos,folio,'lista-grupo',request.user)
