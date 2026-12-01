from django.contrib import admin
from inscripcion.admin import SoloConsulta
from catalogos.models import Carrera,Plan,Materia,Docente,Aula,Periodo,Grupo
for modelo in (Carrera,Plan,Materia,Docente,Aula,Periodo,Grupo): admin.site.register(modelo,SoloConsulta)
