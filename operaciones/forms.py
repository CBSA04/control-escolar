from datetime import timedelta
from django import forms
from django.contrib.auth import get_user_model
from django.utils import timezone
from .models import AutorizacionCorreccion


class MotivoForm(forms.Form):
    motivo=forms.CharField(label='Motivo',max_length=250,widget=forms.Textarea(attrs={'class':'form-control','rows':3}))
    confirmar=forms.BooleanField(label='Confirmo que revisé los datos de esta operación',widget=forms.CheckboxInput(attrs={'class':'form-check-input'}))


class AutorizacionForm(forms.Form):
    usuario=forms.ModelChoiceField(label='Usuario autorizado',queryset=get_user_model().objects.filter(is_active=True).order_by('username'),widget=forms.Select(attrs={'class':'form-select'}))
    horas=forms.IntegerField(label='Vigencia en horas',min_value=1,max_value=72,initial=24,widget=forms.NumberInput(attrs={'class':'form-control'}))
    motivo=forms.CharField(label='Motivo de la corrección',max_length=250,widget=forms.Textarea(attrs={'class':'form-control','rows':3}))
