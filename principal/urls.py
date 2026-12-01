from django.urls import path
from . import views

urlpatterns = [
    path('', views.inicio, name='inicio'),
    path('panel/', views.panel, name='panel'),
    path('campos/', views.campos, name='campos'),
    path('partidos/', views.partidos, name='partidos'),
    path('mis-partidos/', views.mis_partidos, name='mis_partidos'),
    path('mis-equipos/', views.mis_equipos, name='mis_equipos'),
    path('perfil/', views.perfil, name='perfil'),
    path('ajustes/', views.ajustes, name='ajustes'),
    path('verificacion-pendiente/', views.verificacion_pendiente, name='verificacion_pendiente'),
    path('reenviar-verificacion/', views.reenviar_verificacion, name='reenviar_verificacion'),
    path('verificar/<uidb64>/<str:token>/', views.verificar_correo, name='verificar_correo'),
    path('cerrar-sesion/', views.cerrar_sesion, name='cerrar_sesion'),
]