from django.urls import path
from . import views

urlpatterns = [
    path('', views.homeCalificaciones, name='homeCalificaciones'),
    path('inscripcion/<int:pk>/', views.capturarCalificacion, name='capturarCalificacion'),
    path('inscripcion/<int:pk>/cambios/', views.historialCambios, name='historialCambios'),
    path('alumno/<int:pk>/', views.historialAcademico, name='historialAcademico'),
]
