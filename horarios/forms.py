from django import forms
from catalogos.models import Grupo
from inscripcion.forms import EstiloFormulario
from .models import Horario


class HorarioForm(EstiloFormulario, forms.ModelForm):
    entidad = 'Horario'
    url_inicio = 'homeHorarios'
    titulo_inicio = 'Horarios'
    url_listado = 'homeHorarios'
    descripcion = 'Organiza los bloques semanales. El aula y el docente corresponden al grupo seleccionado.'
    _secciones = [('Grupo y día', 'Las fechas de vigencia corresponden al periodo escolar del grupo.', ['grupo', 'dia']), ('Horas de clase', 'Los bloques contiguos están permitidos. La clase debe terminar el mismo día.', ['hora_inicio', 'hora_fin'])]

    class Meta:
        model = Horario
        fields = ['grupo', 'dia', 'hora_inicio', 'hora_fin']
        labels = {'grupo': 'Grupo', 'dia': 'Día de la semana', 'hora_inicio': 'Hora de inicio', 'hora_fin': 'Hora de fin'}
        widgets = {campo: forms.TimeInput(format='%H:%M', attrs={'type': 'time', 'step': 60}) for campo in ('hora_inicio', 'hora_fin')}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['grupo'].queryset = Grupo.objects.select_related('aula', 'docente', 'periodo').order_by('nombre')
        self.fields['grupo'].empty_label = 'Selecciona un grupo…'
        self.fields['grupo'].label_from_instance = lambda g: f'{g.nombre} · {g.aula.nombre} · {g.docente.nombre} · {g.periodo.nombre}'
        if not self.fields['grupo'].queryset.exists():
            self.avisos = [{'mensaje': 'Registra al menos un grupo antes de agregar horarios.', 'url': 'crearGrupos'}]
