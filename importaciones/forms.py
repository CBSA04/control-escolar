from django import forms
from .services import CONFIG
class ArchivoImportacionForm(forms.Form):
    tipo=forms.ChoiceField(label='Datos a importar',choices=[(k,k.capitalize()) for k in CONFIG],widget=forms.Select(attrs={'class':'form-select'}))
    archivo=forms.FileField(label='Archivo CSV o Excel',widget=forms.ClearableFileInput(attrs={'class':'form-control','accept':'.csv,.xlsx'}))
