from django.core.paginator import Paginator
from django.http import StreamingHttpResponse
from django.shortcuts import render
from .forms import FiltroReporteForm
from .services import generar_reporte, contenido_csv


def homeReportes(request):
    data = request.GET.copy()
    if not data.get('tipo'): data['tipo'] = 'alumnos'
    form = FiltroReporteForm(data,usuario=request.user)
    headers, rows = [], []
    valido = form.is_valid()
    if valido:
        headers, filas = generar_reporte(form.cleaned_data,request.user)
        if request.GET.get('formato') == 'csv':
            response = StreamingHttpResponse(contenido_csv(headers, filas), content_type='text/csv; charset=utf-8')
            response['Content-Disposition'] = f'attachment; filename="reporte-{form.cleaned_data["tipo"]}.csv"'
            return response
        rows = list(filas)
    query = data.copy(); query.pop('page', None); query.pop('formato', None)
    return render(request, 'homeReportes.html', {'form':form,'headers':headers,'pagina':Paginator(rows,30).get_page(request.GET.get('page')),'filtros':query.urlencode(),'valido':valido}, status=400 if not valido and request.GET.get('formato') == 'csv' else 200)
