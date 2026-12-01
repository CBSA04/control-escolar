from django import forms
from catalogos.models import Docente, Periodo
from inscripcion.models import Alumno
from inscripcion.forms import EstiloFormulario
from .models import AsignacionTutoria, SesionTutoria


class AsignacionTutoriaForm(EstiloFormulario, forms.ModelForm):
    entidad = 'Asignación de tutor'
    url_inicio = 'homeTutoria'
    titulo_inicio = 'Tutorías'
    url_listado = 'homeTutoria'
    descripcion = 'Asigna un tutor al alumno para acompañarlo durante un periodo escolar.'
    _secciones = [('Alumno y tutor', 'Se permite una asignación por alumno y periodo.', ['alumno', 'docente']), ('Periodo y seguimiento', 'Antes de finalizar, realiza o cancela las sesiones programadas.', ['periodo', 'estado'])]

    class Meta:
        model = AsignacionTutoria
        fields = ['alumno', 'docente', 'periodo', 'estado']
        labels = {'alumno': 'Alumno', 'docente': 'Tutor', 'periodo': 'Periodo escolar', 'estado': 'Estado de la asignación'}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['alumno'].queryset = Alumno.objects.select_related('plan').all()
        self.fields['docente'].queryset = Docente.objects.order_by('nombre')
        self.fields['periodo'].queryset = Periodo.objects.order_by('-fecha_inicio')
        for campo, etiqueta, url in [('alumno', 'alumnos', 'crearAlumnos'), ('docente', 'docentes', 'crearDocentes'), ('periodo', 'periodos escolares', 'crearPeriodos')]:
            self.fields[campo].empty_label = 'Selecciona ' + self.fields[campo].label.lower() + '…'
            if not self.fields[campo].queryset.exists():
                self.avisos = [*self.avisos, {'mensaje': f'Primero registra {etiqueta}.', 'url': url}]
        self.fields['periodo'].label_from_instance = lambda obj: f'{obj.nombre} · {"Activo" if obj.activo else "Inactivo"}'


class SesionTutoriaForm(EstiloFormulario, forms.ModelForm):
    entidad = 'Sesión de tutoría'
    url_inicio = 'homeTutoria'
    titulo_inicio = 'Tutorías'
    url_listado = 'homeTutoria'
    descripcion = 'Programa la sesión y conserva los acuerdos académicos y las acciones de seguimiento.'
    version_esperada = forms.IntegerField(label='Versión de la sesión', min_value=0, widget=forms.HiddenInput())
    _secciones = [('Agenda de la sesión', 'Se comprobarán cruces con clases y otras tutorías del tutor o del alumno.', ['fecha', 'duracion', 'modalidad']), ('Tema y estado', 'Marca Realizada después de la sesión; las sesiones canceladas liberan la agenda.', ['tema', 'estado']), ('Acuerdos y seguimiento', 'Los acuerdos son obligatorios al registrar una sesión realizada.', ['acuerdos', 'fecha_seguimiento', 'seguimiento_cumplido'])]

    class Meta:
        model = SesionTutoria
        fields = ['fecha', 'duracion', 'modalidad', 'tema', 'estado', 'acuerdos', 'fecha_seguimiento', 'seguimiento_cumplido']
        labels = {'fecha': 'Fecha y hora', 'duracion': 'Duración en minutos', 'modalidad': 'Modalidad', 'tema': 'Tema', 'estado': 'Estado de la sesión', 'acuerdos': 'Acuerdos académicos', 'fecha_seguimiento': 'Fecha de seguimiento', 'seguimiento_cumplido': 'Seguimiento atendido'}
        widgets = {'fecha': forms.DateTimeInput(format='%Y-%m-%dT%H:%M', attrs={'type': 'datetime-local'}), 'fecha_seguimiento': forms.DateInput(format='%Y-%m-%d', attrs={'type': 'date'}), 'acuerdos': forms.Textarea(attrs={'rows': 4, 'placeholder': 'Acciones acordadas, responsables y objetivos de seguimiento.'}), 'tema': forms.TextInput(attrs={'placeholder': 'Ej. Organización del estudio y avance académico'})}
        help_texts = {'fecha': 'Hora local de Ciudad de México, dentro del periodo asignado.', 'duracion': 'Entre 15 y 180 minutos.', 'fecha_seguimiento': 'Opcional. Debe ser igual o posterior a la fecha de la sesión.'}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['version_esperada'].initial = self.instance.version if self.instance.pk else 0
