from django import forms
from inscripcion.forms import EstiloFormulario
from .models import Calificacion


class CalificacionForm(EstiloFormulario, forms.ModelForm):
    entidad = 'Calificación'
    url_inicio = 'homeCalificaciones'
    titulo_inicio = 'Calificaciones'
    url_listado = 'homeCalificaciones'
    descripcion = 'Captura los parciales disponibles. El promedio se calcula cuando los tres están completos.'
    texto_guardar = 'Guardar calificaciones'
    version_esperada = forms.IntegerField(label='Versión de la evaluación', min_value=0, widget=forms.HiddenInput())
    motivo = forms.CharField(label='Motivo de la corrección', max_length=250, required=False, help_text='Obligatorio al modificar una evaluación guardada.', widget=forms.Textarea(attrs={'rows': 2, 'placeholder': 'Ej. Corrección del segundo parcial después de revisar el examen.'}))
    _secciones = [
        ('Evaluación por parciales', 'Escala de 0 a 100. Cada parcial tiene el mismo peso. Deja en blanco los que aún no se evalúan.', ['parcial_1', 'parcial_2', 'parcial_3']),
        ('Observaciones y seguimiento', 'Agrega información académica relevante para el seguimiento.', ['observaciones', 'motivo']),
    ]

    class Meta:
        model = Calificacion
        fields = ['parcial_1', 'parcial_2', 'parcial_3', 'observaciones']
        labels = {'parcial_1': 'Primer parcial', 'parcial_2': 'Segundo parcial', 'parcial_3': 'Tercer parcial', 'observaciones': 'Observaciones'}
        widgets = {**{f'parcial_{i}': forms.NumberInput(attrs={'min': 0, 'max': 100, 'step': '0.01', 'inputmode': 'decimal', 'placeholder': 'Ej. 85'}) for i in range(1, 4)}, 'observaciones': forms.Textarea(attrs={'rows': 3, 'placeholder': 'Opcional. Máximo 500 caracteres.'})}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['version_esperada'].initial = self.instance.version if self.instance.pk else 0
        if not self.instance.pk:
            self._secciones = [self._secciones[0], ('Observaciones', 'Este campo es opcional.', ['observaciones'])]

    def clean(self):
        data = super().clean()
        if not self.instance.pk and all(data.get(f'parcial_{i}') is None for i in range(1, 4)):
            raise forms.ValidationError('Captura al menos un parcial. Los parciales en blanco quedan pendientes.')
        if self.instance.pk and any(campo in self.changed_data for campo in ('parcial_1', 'parcial_2', 'parcial_3', 'observaciones')) and not data.get('motivo', '').strip():
            self.add_error('motivo', 'Escribe el motivo de la corrección.')
        return data
