from django.shortcuts import render,redirect
from django.http import HttpResponse, JsonResponse

# Create your views here.
def home(request):
    from usuarios.permisos import es_gestor
    if not es_gestor(request.user): return redirect('portal')
    return render(request, 'index.html') 
    

def json(request):
    from inscripcion.models import Alumno,Inscripcion
    data = {'alumnos':Alumno.objects.count(),'inscripciones_activas':Inscripcion.objects.filter(estado='activa').count()}
    return JsonResponse(data)

def html(request):
    return home(request) 
