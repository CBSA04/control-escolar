from django.urls import path
from . import views

urlpatterns = [
    path('homeInscripcion/', views.homeInscripcion, name='homeInscripcion'),
    path('alumnos/', views.listarAlumnos, name='listarAlumnos'),
    path('alumnos/nuevo/', views.crearAlumnos, name='crearAlumnos'),
    path('alumnos/<int:pk>/', views.detalleAlumno, name='detalleAlumno'),
    path('alumnos/<int:pk>/editar/', views.editarAlumnos, name='editarAlumnos'),
    path('alumnos/<int:pk>/eliminar/', views.eliminarAlumnos, name='eliminarAlumnos'),
    path('alumnos/<int:pk>/inscribir/', views.inscribirAlumno, name='inscribirAlumno'),
    path('inscripciones/', views.listarInscripciones, name='listarInscripciones'),
    path('inscripciones/nueva/', views.crearInscripcion, name='crearInscripcion'),
    path('inscripciones/<int:pk>/cancelar/', views.cancelarInscripcion, name='cancelarInscripcion'),
]
