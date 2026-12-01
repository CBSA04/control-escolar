from django.urls import path
from . import views

urlpatterns = [
    path('', views.homeHorarios, name='homeHorarios'),
    path('nuevo/', views.crearHorario, name='crearHorario'),
    path('<int:pk>/editar/', views.editarHorario, name='editarHorario'),
    path('<int:pk>/eliminar/', views.eliminarHorario, name='eliminarHorario'),
]
