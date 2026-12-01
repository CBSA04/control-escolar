from django.urls import path
from django.contrib.auth.views import LogoutView
from . import views

urlpatterns=[
    path('ingresar/',views.IngresoView.as_view(),name='login'),
    path('salir/',LogoutView.as_view(),name='logout'),
    path('clave/',views.CambiarClaveView.as_view(),name='cambiarClave'),
    path('portal/',views.portal,name='portal'),
    path('cuentas/',views.homeUsuarios,name='homeUsuarios'),
    path('cuentas/nueva/',views.crearUsuario,name='crearUsuario'),
    path('cuentas/<int:pk>/',views.editarUsuario,name='editarUsuario'),
    path('bitacora/',views.bitacora,name='bitacora'),
]
