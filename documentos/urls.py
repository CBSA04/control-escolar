from django.urls import path
from . import views
urlpatterns=[path('boleta/<int:pk>/',views.boletaPdf,name='boletaPdf'),path('constancia/<int:pk>/',views.constanciaPdf,name='constanciaPdf'),path('grupo/<int:pk>/',views.grupoPdf,name='grupoPdf')]
