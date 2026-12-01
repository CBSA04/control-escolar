from django.urls import path
from . import views
urlpatterns=[
 path('pendientes/',views.homePendientes,name='homePendientes'),
 path('periodo/<int:pk>/cerrar/',views.cerrarPeriodo,name='cerrarPeriodo'),
 path('periodo/<int:pk>/reabrir/',views.reabrirPeriodo,name='reabrirPeriodo'),
 path('correccion/<str:tipo>/<int:pk>/',views.autorizarCorreccion,name='autorizarCorreccion'),
 path('respaldos/',views.homeRespaldos,name='homeRespaldos'),
 path('respaldos/crear/',views.crearRespaldo,name='crearRespaldo'),
 path('respaldos/descargar/<str:token>/',views.descargarRespaldo,name='descargarRespaldo'),
 path('respaldos/revisar/<str:token>/',views.previsualizarRestauracion,name='previsualizarRestauracion'),
 path('respaldos/restaurar/',views.restaurarRespaldo,name='restaurarRespaldo'),
]
