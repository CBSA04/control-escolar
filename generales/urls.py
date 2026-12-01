from django.urls import path
from generales import views

urlpatterns = [
    path('', views.home, name='inicio'),
    path('home/', views.home, name='home'), 
    path('json/', views.json, name='json'), 
    path('html/', views.html, name='html'), 
    
]