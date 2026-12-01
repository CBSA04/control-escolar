from django import forms
from catalogos.models import Carrera, Plan, Materia, Docente, Aula, Periodo, Grupo


# Presentation shared by all catalogs; model, routes and views stay separate.
PRESENTACION = {
    'carrera': ('Carrera', 'Carreras', 'Define el programa académico y el tiempo necesario para completarlo.', [
        ('Datos de la carrera', 'Usa una clave corta para identificarla en el sistema.', ['clave', 'nombre']),
        ('Duración del programa', 'Indica cuántos semestres comprende la carrera.', ['duracion'])]),
    'plan': ('Plan de estudio', 'Planes', 'Vincula un plan de estudio con la carrera a la que pertenece.', [
        ('Identificación del plan', 'La clave permite distinguir planes de diferentes generaciones.', ['clave', 'nombre']),
        ('Carrera de origen', 'Selecciona la carrera que utilizará este plan.', ['carrera'])]),
    'materia': ('Materia', 'Materias', 'Registra una asignatura y ubícala dentro de su plan de estudio.', [
        ('Datos de la materia', 'Escribe la clave y el nombre que aparecerán en los listados.', ['clave', 'nombre']),
        ('Ubicación académica', 'Selecciona el plan y define el semestre y los créditos.', ['plan', 'semestre', 'creditos'])]),
    'docente': ('Docente', 'Docentes', 'Completa los datos de identificación y contacto del docente.', [
        ('Identificación', 'Usa el nombre completo para facilitar la asignación de grupos.', ['clave', 'nombre']),
        ('Contacto y especialidad', 'Agrega un correo válido y el área de enseñanza.', ['correo', 'especialidad'])]),
    'aula': ('Aula', 'Aulas', 'Identifica el espacio y cuántos estudiantes puede recibir.', [
        ('Ubicación del aula', 'Usa un nombre que permita reconocer el espacio fácilmente.', ['clave', 'nombre', 'edificio']),
        ('Capacidad del espacio', 'Este límite se toma en cuenta al crear grupos.', ['capacidad'])]),
    'periodo': ('Periodo escolar', 'Periodos', 'Define las fechas y la disponibilidad del periodo escolar.', [
        ('Identificación del periodo', 'Usa un nombre que indique el ciclo escolar.', ['clave', 'nombre']),
        ('Fechas y disponibilidad', 'La fecha final debe ser igual o posterior a la fecha inicial.', ['fecha_inicio', 'fecha_fin', 'activo'])]),
    'grupo': ('Grupo', 'Grupos', 'Reúne una materia, un docente y un espacio para un periodo escolar.', [
        ('Identificación del grupo', 'Distingue este grupo de otras secciones de la misma materia.', ['clave', 'nombre']),
        ('Asignación académica', 'Elige qué se imparte, quién lo enseña y en qué periodo.', ['materia', 'docente', 'periodo']),
        ('Espacio y cupo', 'El cupo del grupo no puede superar la capacidad del aula.', ['aula', 'cupo'])]),
}

AYUDAS = {
    'clave': ('Clave', 'Ej. ISC-01', 'Identificador del registro. Usa una clave fácil de reconocer.'),
    'nombre': ('Nombre', 'Escribe el nombre completo', ''),
    'duracion': ('Duración en semestres', 'Ej. 9', 'Entre 1 y 20 semestres.'),
    'carrera': ('Carrera', '', 'Selecciona la carrera a la que pertenece este plan.'),
    'plan': ('Plan de estudio', '', 'Primero registra la carrera y su plan de estudio.'),
    'semestre': ('Semestre', 'Ej. 1', 'No debe superar la duración de la carrera del plan seleccionado.'),
    'creditos': ('Créditos', 'Ej. 5', 'Entre 1 y 30 créditos.'),
    'correo': ('Correo electrónico', 'Ej. docente@escuela.edu.mx', 'Utiliza un correo de contacto del docente.'),
    'especialidad': ('Especialidad', 'Ej. Programación y bases de datos', 'Área principal de enseñanza.'),
    'edificio': ('Edificio', 'Ej. Edificio A', 'Indica dónde se encuentra el aula.'),
    'capacidad': ('Capacidad del aula', 'Ej. 30', 'Número máximo de estudiantes. Debe ser al menos 1.'),
    'fecha_inicio': ('Fecha de inicio', '', 'Primer día del periodo escolar.'),
    'fecha_fin': ('Fecha de fin', '', 'Último día del periodo escolar.'),
    'activo': ('Periodo activo', '', 'Márcalo si este periodo está disponible para la operación escolar.'),
    'materia': ('Materia', '', 'La opción muestra también su plan de estudio.'),
    'docente': ('Docente', '', 'Selecciona a quien impartirá la materia.'),
    'aula': ('Aula', '', 'La opción muestra el edificio y la capacidad disponible.'),
    'periodo': ('Periodo escolar', '', 'Se indica si el periodo está activo o inactivo.'),
    'cupo': ('Cupo del grupo', 'Ej. 25', 'Cantidad máxima de estudiantes del grupo; debe caber en el aula.'),
}


class CatalogoForm(forms.ModelForm):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.entidad, plural, self.descripcion, self._secciones = PRESENTACION[self._meta.model._meta.model_name]
        self.url_listado = 'listar' + plural
        self.avisos = []
        for name, field in self.fields.items():
            label, placeholder, help_text = AYUDAS[name]
            field.label, field.help_text = label, help_text
            checkbox = isinstance(field.widget, forms.CheckboxInput)
            select = isinstance(field.widget, forms.Select)
            field.widget.attrs.update({'class': 'form-check-input' if checkbox else 'form-select' if select else 'form-control'})
            if placeholder:
                field.widget.attrs['placeholder'] = placeholder
            if help_text:
                field.widget.attrs['aria-describedby'] = f'id_{name}_ayuda'
            field.error_messages['required'] = f'Completa el campo {label.lower()}.'
            if isinstance(field, forms.ModelChoiceField):
                field.empty_label = 'Selecciona ' + label.lower() + '…'
                field.queryset = field.queryset.order_by('nombre', 'pk')
                if not field.queryset.exists():
                    related_model = field.queryset.model._meta.model_name
                    entidad, related_plural, _, _ = PRESENTACION[related_model]
                    self.avisos.append({'mensaje': f'Para continuar, registra primero: {entidad.lower()}.', 'url': 'crear' + related_plural})
            if name == 'correo':
                field.widget.attrs['autocomplete'] = 'email'
        ejemplos = {
            'carrera': ('Ej. ISC', 'Ej. Ingeniería en Sistemas Computacionales'),
            'plan': ('Ej. ISC-2027', 'Ej. Plan de Sistemas 2027'),
            'materia': ('Ej. PROG-01', 'Ej. Fundamentos de programación'),
            'docente': ('Ej. DOC-001', 'Ej. Ana Torres López'),
            'aula': ('Ej. A-101', 'Ej. Laboratorio de cómputo'),
            'periodo': ('Ej. 2027-A', 'Ej. Enero-junio 2027'),
            'grupo': ('Ej. ISC-1A', 'Ej. Sistemas 1A'),
        }
        clave_ejemplo, nombre_ejemplo = ejemplos[self._meta.model._meta.model_name]
        self.fields['clave'].widget.attrs['placeholder'] = clave_ejemplo
        self.fields['nombre'].widget.attrs['placeholder'] = nombre_ejemplo
        if 'plan' in self.fields:
            self.fields['plan'].queryset = self.fields['plan'].queryset.select_related('carrera')
            self.fields['plan'].label_from_instance = lambda obj: f'{obj.clave} · {obj.nombre} · {obj.carrera.nombre}'
        if 'materia' in self.fields:
            self.fields['materia'].queryset = self.fields['materia'].queryset.select_related('plan')
            self.fields['materia'].label_from_instance = lambda obj: f'{obj.clave} · {obj.nombre} · {obj.plan.nombre}'
        if 'aula' in self.fields:
            self.fields['aula'].label_from_instance = lambda obj: f'{obj.nombre} · Edificio {obj.edificio} · {obj.capacidad} lugares'
        if 'periodo' in self.fields:
            self.fields['periodo'].label_from_instance = lambda obj: f'{obj.nombre} · {"Activo" if obj.activo else "Inactivo"}'
        if self.is_bound:
            for name in self.errors:
                if name in self.fields:
                    widget = self.fields[name].widget
                    widget.attrs['class'] += ' is-invalid'
                    widget.attrs['aria-invalid'] = 'true'
                    describedby = widget.attrs.get('aria-describedby', '')
                    widget.attrs['aria-describedby'] = (describedby + f' id_{name}_errores').strip()

    @property
    def secciones(self):
        return [{'titulo': titulo, 'descripcion': descripcion, 'campos': [self[name] for name in names]}
                for titulo, descripcion, names in self._secciones]


class CarreraForm(CatalogoForm):
    class Meta:
        model = Carrera
        fields = '__all__'

class PlanForm(CatalogoForm):
    class Meta:
        model = Plan
        fields = '__all__'

class MateriaForm(CatalogoForm):
    class Meta:
        model = Materia
        fields = '__all__'

    def clean(self):
        data = super().clean()
        plan, semestre = data.get('plan'), data.get('semestre')
        if plan and semestre and semestre > plan.carrera.duracion:
            self.add_error('semestre', 'El semestre no puede superar la duración de la carrera.')
        if self.instance.pk and plan:
            anterior = Materia.objects.get(pk=self.instance.pk)
            if anterior.plan_id != plan.pk and self.instance.grupo_set.filter(inscripciones__isnull=False).exists():
                self.add_error('plan', 'No puedes cambiar el plan de una materia con historial de inscripciones.')
        return data

class DocenteForm(CatalogoForm):
    class Meta:
        model = Docente
        fields = '__all__'

class AulaForm(CatalogoForm):
    class Meta:
        model = Aula
        fields = '__all__'

    def clean_capacidad(self):
        capacidad = self.cleaned_data['capacidad']
        if self.instance.pk and self.instance.grupo_set.filter(cupo__gt=capacidad).exists():
            raise forms.ValidationError('Hay grupos asignados cuyo cupo supera esta capacidad. Ajusta o reasigna esos grupos primero.')
        return capacidad


class GrupoForm(CatalogoForm):
    class Meta:
        model = Grupo
        fields = '__all__'

    def clean(self):
        data = super().clean()
        aula, cupo = data.get('aula'), data.get('cupo')
        from operaciones.politicas import comprobar_periodo
        if data.get('periodo'):
            try: comprobar_periodo(data['periodo'])
            except forms.ValidationError as error: self.add_error('periodo', error.messages)
        if aula and cupo and cupo > aula.capacidad:
            self.add_error('cupo', 'El cupo no puede superar la capacidad del aula.')
        if self.instance.pk:
            anterior = Grupo.objects.get(pk=self.instance.pk)
            try: comprobar_periodo(anterior.periodo)
            except forms.ValidationError as error: self.add_error(None,error.messages)
            if self.instance.inscripciones.exists():
                for campo in ('materia', 'periodo'):
                    nuevo = data.get(campo)
                    if nuevo and getattr(anterior, campo + '_id') != nuevo.pk:
                        self.add_error(campo, 'El grupo tiene historial de inscripciones. Crea otro grupo para cambiar su materia o periodo.')
            if cupo and cupo < self.instance.inscripciones.filter(estado='activa').count():
                self.add_error('cupo', 'El cupo no puede ser menor que el número de alumnos inscritos.')
        if self.instance.pk and all(data.get(campo) for campo in ('materia', 'docente', 'aula', 'periodo')):
            from horarios.services import validar_horario
            propuesto = Grupo(pk=self.instance.pk, **{campo: data[campo] for campo in ('clave', 'nombre', 'materia', 'docente', 'aula', 'periodo', 'cupo') if campo in data})
            for bloque in self.instance.horarios.all():
                try:
                    validar_horario(bloque, grupo=propuesto)
                except forms.ValidationError as error:
                    self.add_error(None, error)
                    break
        return data

class PeriodoForm(CatalogoForm):
    class Meta:
        model = Periodo
        fields = ['clave', 'nombre', 'fecha_inicio', 'fecha_fin', 'activo']
        widgets = {
            'fecha_inicio': forms.DateInput(format='%Y-%m-%d', attrs={'type': 'date'}),
            'fecha_fin': forms.DateInput(format='%Y-%m-%d', attrs={'type': 'date'}),
        }

    def clean(self):
        data = super().clean()
        inicio, fin = data.get('fecha_inicio'), data.get('fecha_fin')
        if self.instance.pk and Periodo.objects.filter(pk=self.instance.pk,cerrado=True).exists():
            self.add_error(None, 'El periodo está cerrado. Reábrelo antes de modificar sus datos.')
        if inicio and fin and fin < inicio:
            self.add_error('fecha_fin', 'La fecha de fin debe ser igual o posterior a la fecha de inicio.')
        if self.instance.pk and inicio and fin and fin >= inicio:
            from horarios.models import Horario
            from horarios.services import validar_horario
            from tutorias.models import SesionTutoria, AsignacionTutoria
            from asistencia.models import JornadaAsistencia
            if JornadaAsistencia.objects.filter(grupo__periodo=self.instance).exclude(fecha__range=(inicio, fin)).exists():
                self.add_error(None, 'Las nuevas fechas dejarían jornadas de asistencia fuera del periodo.')
            from django.utils import timezone
            if not data.get('activo') and AsignacionTutoria.objects.filter(periodo=self.instance, estado='activa').exists():
                self.add_error('activo', 'Finaliza las asignaciones de tutoría antes de desactivar este periodo.')
            if SesionTutoria.objects.filter(asignacion__periodo=self.instance).exclude(fecha__date__range=(inicio, fin)).exists():
                self.add_error(None, 'Las nuevas fechas dejarían sesiones de tutoría fuera de su periodo.')
            propuesto = Periodo(pk=self.instance.pk, fecha_inicio=inicio, fecha_fin=fin, activo=data.get('activo', True))
            for bloque in Horario.objects.filter(grupo__periodo=self.instance).select_related('grupo__aula', 'grupo__docente'):
                bloque.grupo.periodo = propuesto
                try:
                    validar_horario(bloque, grupo=bloque.grupo)
                except forms.ValidationError as error:
                    self.add_error(None, error)
                    break
        return data
