import csv
from django.contrib import messages
from django.core.exceptions import ValidationError,PermissionDenied
from django.http import HttpResponse,Http404
from django.shortcuts import get_object_or_404,redirect,render
from django.views.decorators.http import require_http_methods
from usuarios.permisos import es_admin
from .forms import ArchivoImportacionForm
from .models import LoteImportacion
from .services import CONFIG,preparar,aplicar


@require_http_methods(['GET','POST'])
def homeImportaciones(request):
    form=ArchivoImportacionForm(request.POST if request.method=='POST' else None,request.FILES if request.method=='POST' else None)
    if request.method=='POST' and form.is_valid():
        try: lote=preparar(form.cleaned_data['tipo'],form.cleaned_data['archivo'],request.user)
        except ValidationError as error: form.add_error('archivo',error.messages)
        else: return redirect('previewImportacion',pk=lote.pk)
    lotes=LoteImportacion.objects.all() if es_admin(request.user) else LoteImportacion.objects.filter(usuario=request.user)
    return render(request,'importaciones/inicio.html',{'form':form,'config':[(tipo,datos[2],datos[3]) for tipo,datos in CONFIG.items()],'lotes':lotes[:10]})


def _lote(request,pk):
    lote=get_object_or_404(LoteImportacion,pk=pk)
    if lote.usuario_id!=request.user.pk and not es_admin(request.user): raise PermissionDenied('El lote pertenece a otro usuario.')
    return lote


def previewImportacion(request,pk):
    lote=_lote(request,pk)
    campos=CONFIG[lote.tipo][2]
    return render(request,'importaciones/preview.html',{'lote':lote,'campos':campos,'filas':[[fila.get(c,'') for c in campos] for fila in lote.filas[:30]],'total':len(lote.filas)})


@require_http_methods(['POST'])
def aplicarImportacion(request,pk):
    lote=_lote(request,pk)
    if request.POST.get('confirmar')!='on':
        messages.error(request,'Confirma que revisaste la vista previa.')
        return redirect('previewImportacion',pk=pk)
    try: aplicar(pk,request.user)
    except ValidationError as error: messages.error(request,' '.join(error.messages))
    else: messages.success(request,'Importación completada. Se guardaron todas las filas del lote.')
    return redirect('previewImportacion',pk=pk)


def plantillaImportacion(request,tipo):
    if tipo not in CONFIG: raise Http404
    response=HttpResponse(content_type='text/csv; charset=utf-8')
    response['Content-Disposition']=f'attachment; filename="plantilla-{tipo}.csv"'
    response.write('\ufeff');csv.writer(response).writerow(CONFIG[tipo][2])
    return response
