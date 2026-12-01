from django.contrib import admin
from .authentication import email_is_verified
from .models import Campo, Reserva, Partido, JugadorPartido


class VerifiedAdminSite(admin.AdminSite):
    def has_permission(self, request):
        return (
            super().has_permission(request)
            and email_is_verified(request.user)
        )


admin.site.register(Campo)
admin.site.register(Reserva)
admin.site.register(Partido)
admin.site.register(JugadorPartido)