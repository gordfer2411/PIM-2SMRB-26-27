from functools import wraps

from django.contrib import messages
from django.contrib.auth import logout
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.shortcuts import redirect

from .authentication import email_is_verified


def verified_required(view_func):
    @wraps(view_func)
    def _wrapped_view(request, *args, **kwargs):
        if not email_is_verified(request.user):
            logout(request)
            messages.info(
                request,
                'Debes verificar tu correo antes de acceder a esta sección.',
            )
            return redirect('verificacion_pendiente')
        return view_func(request, *args, **kwargs)

    return login_required(login_url='inicio')(_wrapped_view)


def staff_admin_required(view_func):
    @wraps(view_func)
    def _wrapped_view(request, *args, **kwargs):
        if not request.user.is_active or not request.user.is_staff:
            raise PermissionDenied
        return view_func(request, *args, **kwargs)

    return verified_required(_wrapped_view)
