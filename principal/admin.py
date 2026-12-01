from django.contrib import admin
from .models import Campo, Reserva, Partido, JugadorPartido

admin.site.register(Campo)
admin.site.register(Reserva)
admin.site.register(Partido)
admin.site.register(JugadorPartido)