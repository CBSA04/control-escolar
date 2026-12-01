from django.urls import path
from . import views
urlpatterns=[path('',views.homeImportaciones,name='homeImportaciones'),path('plantilla/<str:tipo>/',views.plantillaImportacion,name='plantillaImportacion'),path('lote/<uuid:pk>/',views.previewImportacion,name='previewImportacion'),path('lote/<uuid:pk>/aplicar/',views.aplicarImportacion,name='aplicarImportacion')]
