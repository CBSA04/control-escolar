from django import forms
from catalogos.models import Periodo, Grupo


class FiltroReporteForm(forms.Form):
    tipo = forms.ChoiceField(label='Tipo de reporte', choices=[('alumnos','Alumnos'),('inscripciones','Inscripciones'),('calificaciones','Calificaciones'),('asistencia','Asistencia')], widget=forms.Select(attrs={'class':'form-select'}))
    periodo = forms.ModelChoiceField(label='Periodo escolar', queryset=Periodo.objects.order_by('-fecha_inicio'), required=False, empty_label='Todos los periodos', widget=forms.Select(attrs={'class':'form-select'}))
    grupo = forms.ModelChoiceField(label='Grupo', queryset=Grupo.objects.select_related('periodo').order_by('nombre'), required=False, empty_label='Todos los grupos', widget=forms.Select(attrs={'class':'form-select'}))
    desde = forms.DateField(label='Asistencia desde', required=False, widget=forms.DateInput(format='%Y-%m-%d', attrs={'type':'date','class':'form-control'}))
    hasta = forms.DateField(label='Asistencia hasta', required=False, widget=forms.DateInput(format='%Y-%m-%d', attrs={'type':'date','class':'form-control'}))

    def __init__(self, *args, usuario=None, **kwargs):
        super().__init__(*args, **kwargs)
        if usuario is not None:
            from usuarios.permisos import grupos_visibles
            self.fields['grupo'].queryset=grupos_visibles(usuario).select_related('periodo').order_by('nombre')
        self.fields['grupo'].label_from_instance = lambda g: f'{g.nombre} · {g.periodo.nombre}'

    def clean(self):
        datos = super().clean()
        if datos.get('desde') and datos.get('hasta') and datos['desde'] > datos['hasta']:
            self.add_error('hasta', 'La fecha final debe ser igual o posterior a la inicial.')
        if datos.get('grupo') and datos.get('periodo') and datos['grupo'].periodo_id != datos['periodo'].pk:
            self.add_error('grupo', 'El grupo no pertenece al periodo seleccionado.')
        return datos
