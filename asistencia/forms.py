from django import forms
from django.utils import timezone
from catalogos.models import Periodo
from .models import RegistroAsistencia


class FiltroAsistenciaForm(forms.Form):
    fecha = forms.DateField(label='Fecha de clase', required=False, widget=forms.DateInput(format='%Y-%m-%d', attrs={'type':'date','class':'form-control'}))
    periodo = forms.ModelChoiceField(label='Periodo', queryset=Periodo.objects.order_by('-fecha_inicio'), required=False, empty_label='Todos los periodos', widget=forms.Select(attrs={'class':'form-select'}))
    q = forms.CharField(label='Grupo o materia', max_length=100, required=False, widget=forms.TextInput(attrs={'class':'form-control','placeholder':'Buscar grupo o materia'}))

    def clean_fecha(self):
        fecha = self.cleaned_data.get('fecha') or timezone.localdate()
        if fecha > timezone.localdate():
            raise forms.ValidationError('Selecciona hoy o una fecha anterior.')
        return fecha


class CabeceraAsistenciaForm(forms.Form):
    version = forms.IntegerField(label='Versión de la lista', min_value=0, widget=forms.HiddenInput())
    observaciones = forms.CharField(label='Observaciones de la clase', max_length=250, required=False, widget=forms.TextInput(attrs={'class':'form-control','placeholder':'Opcional. Tema visto o nota general de la clase.'}))
    motivo = forms.CharField(label='Motivo de la corrección', max_length=250, required=False, widget=forms.TextInput(attrs={'class':'form-control','placeholder':'Ej. Corrección después de verificar la lista.'}))


class LineaAsistenciaForm(forms.Form):
    inscripcion = forms.IntegerField(label='Inscripción', min_value=1, widget=forms.HiddenInput())
    estado = forms.ChoiceField(label='Estado de asistencia', choices=RegistroAsistencia.Estado.choices, widget=forms.Select(attrs={'class':'form-select attendance-state'}))
    observacion = forms.CharField(label='Observación', max_length=200, required=False, widget=forms.TextInput(attrs={'class':'form-control','placeholder':'Obligatorio si la falta es justificada.'}))

    def clean(self):
        datos = super().clean()
        if datos.get('estado') == 'justificada' and not datos.get('observacion', '').strip():
            self.add_error('observacion', 'Escribe el motivo de la justificación.')
        return datos


ListaAsistenciaFormSet = forms.formset_factory(LineaAsistenciaForm, extra=0, max_num=1000, validate_max=True, absolute_max=1000)
