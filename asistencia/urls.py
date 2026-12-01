from django.urls import path
from . import views

urlpatterns = [
    path('', views.homeAsistencia, name='homeAsistencia'),
    path('grupo/<int:pk>/', views.capturarAsistencia, name='capturarAsistencia'),
    path('jornada/<int:pk>/', views.detalleAsistencia, name='detalleAsistencia'),
    path('alumno/<int:pk>/', views.asistenciaAlumno, name='asistenciaAlumno'),
]
