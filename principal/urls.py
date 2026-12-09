from django.urls import path
from . import admin_views, views

urlpatterns = [
    path('', views.inicio, name='inicio'),
    path('panel-administracion/', admin_views.dashboard, name='admin_dashboard'),
    path('panel-administracion/usuarios/', admin_views.users, name='admin_users'),
    path(
        'panel-administracion/usuarios/<int:user_id>/',
        admin_views.user_edit,
        name='admin_user_edit',
    ),
    path('panel-administracion/campos/', admin_views.fields, name='admin_fields'),
    path(
        'panel-administracion/campos/nuevo/',
        admin_views.field_create,
        name='admin_field_create',
    ),
    path(
        'panel-administracion/campos/<int:pk>/',
        admin_views.field_edit,
        name='admin_field_edit',
    ),
    path('panel-administracion/partidos/', admin_views.matches, name='admin_matches'),
    path(
        'panel-administracion/partidos/nuevo/',
        admin_views.match_create,
        name='admin_match_create',
    ),
    path(
        'panel-administracion/partidos/<int:pk>/',
        admin_views.match_edit,
        name='admin_match_edit',
    ),
    path(
        'panel-administracion/administradores/',
        admin_views.administrators,
        name='admin_administrators',
    ),
    path(
        'panel-administracion/administradores/<int:user_id>/permisos/',
        admin_views.toggle_administrator,
        name='admin_toggle_administrator',
    ),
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