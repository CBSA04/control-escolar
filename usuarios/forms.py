from django import forms
from django.contrib.auth import get_user_model
from django.contrib.auth.password_validation import validate_password
from django.contrib.auth.validators import UnicodeUsernameValidator
from catalogos.models import Docente
from inscripcion.models import Alumno
from .models import Perfil


class CuentaForm(forms.Form):
    username=forms.CharField(label='Usuario',max_length=150,validators=[UnicodeUsernameValidator()])
    first_name=forms.CharField(label='Nombre(s)',max_length=150,required=False)
    last_name=forms.CharField(label='Apellidos',max_length=150,required=False)
    email=forms.EmailField(label='Correo',required=False)
    rol=forms.ChoiceField(label='Rol',choices=Perfil.Rol.choices)
    alumno=forms.ModelChoiceField(label='Alumno vinculado',queryset=Alumno.objects.all(),required=False)
    docente=forms.ModelChoiceField(label='Docente / tutor vinculado',queryset=Docente.objects.order_by('nombre'),required=False)
    activo=forms.BooleanField(label='Cuenta activa',required=False,initial=True)
    password_inicial=forms.CharField(label='Contraseña inicial',required=False,widget=forms.PasswordInput(),help_text='Al crear una cuenta, puedes dejarla vacía para generar una contraseña segura. No modifica la contraseña al editar.')

    def __init__(self,*args,usuario=None,actor=None,**kwargs):
        self.usuario,self.actor=usuario,actor
        super().__init__(*args,**kwargs)
        for campo in self.fields.values():
            campo.widget.attrs['class']='form-check-input' if isinstance(campo.widget,forms.CheckboxInput) else 'form-select' if isinstance(campo.widget,forms.Select) else 'form-control'
        if usuario:
            self.fields.pop('password_inicial')

    def clean(self):
        datos=super().clean()
        User=get_user_model()
        nombre=datos.get('username','').strip()
        if User.objects.filter(username__iexact=nombre).exclude(pk=getattr(self.usuario,'pk',None)).exists(): self.add_error('username','Este usuario ya está registrado.')
        elegido=datos.get('rol')
        if elegido=='alumno' and not datos.get('alumno'): self.add_error('alumno','Vincula el alumno correspondiente a esta cuenta.')
        if elegido in ('docente','tutor') and not datos.get('docente'): self.add_error('docente','Vincula el docente o tutor correspondiente.')
        for campo in ('alumno','docente'):
            entidad=datos.get(campo)
            if entidad and Perfil.objects.filter(**{campo:entidad}).exclude(usuario=self.usuario).exists(): self.add_error(campo,'Este registro ya tiene una cuenta vinculada.')
        if elegido!='alumno': datos['alumno']=None
        if elegido not in ('docente','tutor'): datos['docente']=None
        if self.usuario:
            if self.usuario==self.actor and not datos.get('activo'): self.add_error('activo','No puedes desactivar tu propia cuenta.')
            if self.usuario.is_superuser and elegido!='administrador': self.add_error('rol','La cuenta propietaria conserva el rol Administrador.')
        elif datos.get('password_inicial'):
            try: validate_password(datos['password_inicial'],User(username=nombre,first_name=datos.get('first_name',''),last_name=datos.get('last_name','')))
            except forms.ValidationError as error: self.add_error('password_inicial',error)
        return datos
