from django import forms
from django.db.models import Count, Q, Exists, OuterRef, F
from catalogos.models import Plan, Grupo
from .models import Alumno, Inscripcion


class EstiloFormulario:
    url_inicio = 'homeInscripcion'
    titulo_inicio = 'Inscripciones'
    avisos = ()

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for name, field in self.fields.items():
            field.widget.attrs['class'] = 'form-check-input' if isinstance(field.widget, forms.CheckboxInput) else 'form-select' if isinstance(field.widget, forms.Select) else 'form-control'
            if field.help_text:
                field.widget.attrs['aria-describedby'] = f'id_{name}_ayuda'
            field.error_messages['required'] = f'Completa el campo {field.label.lower()}.'

    def marcar_errores(self):
        if self.is_bound:
            for name in self.errors:
                if name in self.fields:
                    attrs = self.fields[name].widget.attrs
                    if 'is-invalid' not in attrs['class']:
                        attrs['class'] += ' is-invalid'
                    attrs['aria-invalid'] = 'true'
                    attrs['aria-describedby'] = (attrs.get('aria-describedby', '') + f' id_{name}_errores').strip()

    @property
    def secciones(self):
        self.marcar_errores()
        return [{'titulo': titulo, 'descripcion': descripcion, 'campos': [self[name] for name in names]}
                for titulo, descripcion, names in self._secciones]


class AlumnoForm(EstiloFormulario, forms.ModelForm):
    entidad = 'Alumno'
    url_listado = 'listarAlumnos'
    descripcion = 'Registra al estudiante y su plan para inscribirlo a los grupos correspondientes.'
    _secciones = [
        ('Identificación del alumno', 'La matrícula es única para cada estudiante.', ['matricula', 'nombre', 'apellidos']),
        ('Datos de contacto', 'Estos datos son opcionales.', ['correo', 'telefono']),
        ('Situación académica', 'La carrera se determina a partir del plan de estudio.', ['plan', 'semestre', 'estado']),
    ]

    class Meta:
        model = Alumno
        fields = ['matricula', 'nombre', 'apellidos', 'correo', 'telefono', 'plan', 'semestre', 'estado']
        labels = {'matricula': 'Matrícula', 'nombre': 'Nombre(s)', 'apellidos': 'Apellidos', 'correo': 'Correo electrónico', 'telefono': 'Teléfono', 'plan': 'Plan de estudio', 'semestre': 'Semestre actual', 'estado': 'Estado académico'}
        help_texts = {'matricula': 'Identificador escolar; no puede repetirse.', 'plan': 'Selecciona el plan y la carrera del estudiante.', 'semestre': 'No puede superar la duración de la carrera.', 'estado': 'Solo los alumnos activos pueden inscribirse.'}
        widgets = {
            'matricula': forms.TextInput(attrs={'placeholder': 'Ej. 20270001'}),
            'nombre': forms.TextInput(attrs={'placeholder': 'Ej. Ana María', 'autocomplete': 'given-name'}),
            'apellidos': forms.TextInput(attrs={'placeholder': 'Ej. Torres López', 'autocomplete': 'family-name'}),
            'correo': forms.EmailInput(attrs={'placeholder': 'Ej. alumno@escuela.edu.mx', 'autocomplete': 'email'}),
            'telefono': forms.TextInput(attrs={'placeholder': 'Ej. 5551234567', 'type': 'tel', 'autocomplete': 'tel'}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['plan'].queryset = Plan.objects.select_related('carrera').order_by('carrera__nombre', 'nombre')
        self.fields['plan'].empty_label = 'Selecciona un plan de estudio…'
        self.fields['plan'].label_from_instance = lambda obj: f'{obj.carrera.nombre} · {obj.nombre} ({obj.clave})'
        if not self.fields['plan'].queryset.exists():
            self.avisos = [{'mensaje': 'Registra un plan de estudio antes de agregar alumnos.', 'url': 'crearPlanes'}]

    def clean_matricula(self):
        return self.cleaned_data['matricula'].strip().upper()


class GrupoDisponibleField(forms.ModelChoiceField):
    def label_from_instance(self, obj):
        disponibles = max(0, min(obj.cupo, obj.aula.capacidad) - obj.ocupados)
        return f'{obj.nombre} · {obj.materia.nombre} · {obj.periodo.nombre} · {disponibles} lugares'


class InscripcionForm(EstiloFormulario, forms.Form):
    entidad = 'Inscripción'
    url_listado = 'listarInscripciones'
    descripcion = 'Selecciona el grupo y confirma la inscripción. El sistema verifica los lugares al guardar.'
    texto_guardar = 'Confirmar inscripción'
    _secciones = [('Selecciona un grupo', 'Se muestran grupos con lugares disponibles, del plan del alumno y de materias que no cursa en ese periodo.', ['grupo'])]
    grupo = GrupoDisponibleField(queryset=Grupo.objects.none(), label='Grupo', empty_label='Selecciona un grupo…', help_text='Las inscripciones canceladas no ocupan lugar. La disponibilidad puede cambiar hasta confirmar.')

    def __init__(self, *args, alumno, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['grupo'].queryset = Grupo.objects.filter(periodo__activo=True, periodo__cerrado=False, materia__plan_id=alumno.plan_id).select_related('materia', 'periodo', 'aula').annotate(ocupados=Count('inscripciones', filter=Q(inscripciones__estado='activa'))).annotate(ya_cursa=Exists(Inscripcion.objects.filter(alumno=alumno, estado='activa', grupo__materia_id=OuterRef('materia_id'), grupo__periodo_id=OuterRef('periodo_id')))).filter(ya_cursa=False, ocupados__lt=F('cupo')).filter(ocupados__lt=F('aula__capacidad')).order_by('materia__nombre', 'nombre')
        if not self.fields['grupo'].queryset.exists():
            self.avisos = [{'mensaje': 'No hay grupos disponibles: revisa periodos activos, cupos y las materias en las que el alumno ya está inscrito.', 'url': 'crearGrupos'}]
