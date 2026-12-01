from django.urls import path
from . import views

urlpatterns = [
    path('homeTutoria/', views.homeTutoria, name='homeTutoria'),
    path('asignar/', views.crearAsignacion, name='crearAsignacion'),
    path('asignacion/<int:pk>/', views.detalleTutoria, name='detalleTutoria'),
    path('asignacion/<int:pk>/editar/', views.editarAsignacion, name='editarAsignacion'),
    path('asignacion/<int:pk>/sesion/', views.crearSesion, name='crearSesion'),
    path('sesion/<int:pk>/', views.detalleSesion, name='detalleSesion'),
    path('sesion/<int:pk>/editar/', views.editarSesion, name='editarSesion'),
]
