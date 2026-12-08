import logging
import smtplib
from binascii import Error as BinasciiError

from anymail.exceptions import AnymailError
from django.conf import settings
from django.contrib import messages
from django.contrib.auth import authenticate, get_user_model, login, logout
from django.contrib.auth.password_validation import validate_password
from django.contrib.auth.tokens import default_token_generator
from django.core.exceptions import ValidationError
from django.core.mail import BadHeaderError, send_mail
from django.core.validators import validate_email
from django.db import IntegrityError, transaction
from django.db.models import Q
from django.shortcuts import redirect, render
from django.templatetags.static import static
from django.template.loader import render_to_string
from django.urls import reverse
from django.utils.encoding import force_bytes, force_str
from django.utils.http import urlsafe_base64_decode, urlsafe_base64_encode
from django.views.decorators.http import require_POST

from .authentication import email_is_verified
from .decorators import verified_required
from .models import EmailVerification

logger = logging.getLogger(__name__)
User = get_user_model()

CAMPOS_DEMOSTRACION = [
    {
        'nombre': 'Cancha Central',
        'nombre_en': 'Central Pitch',
        'ubicacion': 'Centro deportivo · Madrid',
        'ubicacion_en': 'Sports center · Madrid',
        'precio': 'Desde 45 €/hora',
        'precio_importe': '45',
        'busqueda': 'cancha central centro deportivo madrid',
        'busqueda_en': 'central pitch sports center madrid',
        'icono': 'stadium',
    },
    {
        'nombre': 'Fútbol Park',
        'nombre_en': 'Football Park',
        'ubicacion': 'Zona norte · Madrid',
        'ubicacion_en': 'Northern area · Madrid',
        'precio': 'Desde 38 €/hora',
        'precio_importe': '38',
        'busqueda': 'futbol park zona norte madrid',
        'busqueda_en': 'football park northern area madrid',
        'icono': 'sports_soccer',
    },
    {
        'nombre': 'Arena 7',
        'nombre_en': 'Arena 7',
        'ubicacion': 'Parque del Sur · Madrid',
        'ubicacion_en': 'South Park · Madrid',
        'precio': 'Desde 52 €/hora',
        'precio_importe': '52',
        'busqueda': 'arena 7 parque del sur madrid',
        'busqueda_en': 'arena 7 south park madrid',
        'icono': 'landscape',
    },
]

PARTIDOS_DEMOSTRACION = [
    {
        'titulo': 'Pachanga de tarde',
        'titulo_en': 'Afternoon pickup game',
        'ubicacion': 'Cancha Central',
        'ubicacion_en': 'Central Pitch',
        'fecha': 'Hoy · 19:00',
        'fecha_i18n': 'match.today',
        'hora': '19:00',
        'plazas': '3 plazas disponibles',
        'plazas_count': '3',
    },
    {
        'titulo': 'Fútbol 7 mixto',
        'titulo_en': 'Mixed 7-a-side match',
        'ubicacion': 'Fútbol Park',
        'ubicacion_en': 'Football Park',
        'fecha': 'Mañana · 18:30',
        'fecha_i18n': 'match.tomorrow',
        'hora': '18:30',
        'plazas': '5 plazas disponibles',
        'plazas_count': '5',
    },
]


def _enviar_correo_verificacion(request, usuario):
    uidb64 = urlsafe_base64_encode(force_bytes(usuario.pk))
    token = default_token_generator.make_token(usuario)
    verification_url = request.build_absolute_uri(
        reverse(
            'verificar_correo',
            kwargs={'uidb64': uidb64, 'token': token},
        )
    )
    cuerpo = render_to_string(
        'principal/emails/verificar_correo.txt',
        {
            'nombre': usuario.first_name or usuario.email,
            'verification_url': verification_url,
        },
    )
    cuerpo_html = render_to_string(
        'principal/emails/verificar_correo.html',
        {
            'nombre': usuario.first_name or usuario.email,
            'verification_url': verification_url,
            'logo_url': request.build_absolute_uri(
                static('principal/img/pachangon_pin.png')
            ),
        },
    )

    try:
        sent_count = send_mail(
            'Verifica tu correo de Pachangón',
            cuerpo,
            settings.DEFAULT_FROM_EMAIL,
            [usuario.email],
            fail_silently=False,
            html_message=cuerpo_html,
        )
    except (AnymailError, BadHeaderError, OSError, smtplib.SMTPException) as error:
        logger.error(
            'Falló el envío del correo de verificación (%s).',
            type(error).__name__,
        )
        return False
    if sent_count != 1:
        logger.error(
            'El backend de correo informó %s mensajes enviados; se esperaba 1.',
            sent_count,
        )
        return False
    return True


def inicio(request):
    error = None
    tipo = 'login'

    if request.method == 'POST':
        tipo = request.POST.get('tipo', 'login')
        email = request.POST.get('email', '').strip().lower()
        password = request.POST.get('password', '')

        if tipo == 'register':
            nombre = request.POST.get('nombre', '').strip()
            confirmacion = request.POST.get('password_confirm', '')

            if not nombre or not email or not password or not confirmacion:
                error = 'Rellena todos los campos.'
            elif len(nombre) > 150:
                error = 'El nombre no puede superar los 150 caracteres.'
            elif len(email) > 150:
                error = 'El correo no puede superar los 150 caracteres.'
            else:
                try:
                    validate_email(email)
                except ValidationError:
                    error = 'Introduce un correo electrónico válido.'

            if error is None and password != confirmacion:
                error = 'Las contraseñas no coinciden.'

            if error is None and User.objects.filter(email__iexact=email).exists():
                error = 'Ese correo ya está registrado.'

            if error is None:
                usuario_nuevo = User(
                    username=email,
                    email=email,
                    first_name=nombre,
                    is_active=False,
                )
                try:
                    validate_password(password, user=usuario_nuevo)
                except ValidationError as validation_error:
                    error = ' '.join(validation_error.messages)

            if error is None:
                try:
                    with transaction.atomic():
                        usuario = User.objects.create_user(
                            username=email,
                            email=email,
                            password=password,
                            first_name=nombre,
                            is_active=False,
                        )
                except IntegrityError:
                    if User.objects.filter(
                        Q(email__iexact=email) | Q(username=email)
                    ).exists():
                        error = 'Ese correo ya está registrado.'
                    else:
                        raise
                else:
                    if _enviar_correo_verificacion(request, usuario):
                        messages.success(
                            request,
                            'Te enviamos un correo para verificar tu cuenta.',
                        )
                    else:
                        messages.error(
                            request,
                            'No se pudo enviar el correo. Puedes solicitar otro.',
                        )
                    return redirect('verificacion_pendiente')

        else:
            usuario = None
            if email and password:
                cuentas = User.objects.filter(email__iexact=email)
                if cuentas.count() == 1:
                    candidato = cuentas.first()
                    if (
                        candidato.check_password(password)
                        and not email_is_verified(candidato)
                    ):
                        messages.info(
                            request,
                            'Debes verificar tu correo antes de iniciar sesión.',
                        )
                        return redirect('verificacion_pendiente')
                    if candidato.is_active:
                        usuario = authenticate(
                            request,
                            username=candidato.get_username(),
                            password=password,
                        )

            if usuario is not None:
                login(request, usuario)
                messages.success(request, '¡Has iniciado sesión correctamente!')
                return redirect('panel')

            error = 'Correo o contraseña incorrectos.'

    return render(request, 'principal/inicio.html', {
        'error': error,
        'current_tab': tipo,
        'google_oauth_enabled': settings.GOOGLE_OAUTH_ENABLED,
    })


def verificacion_pendiente(request):
    return render(request, 'principal/verificacion_pendiente.html')


@require_POST
def reenviar_verificacion(request):
    email = request.POST.get('email', '').strip().lower()
    usuario = None

    if email:
        try:
            validate_email(email)
        except ValidationError:
            pass
        else:
            usuario = User.objects.filter(
                email__iexact=email,
            ).filter(
                Q(email_verification__email_verified=False)
                | Q(email_verification__isnull=True)
            ).first()

    if usuario is not None and not _enviar_correo_verificacion(request, usuario):
        messages.error(
            request,
            'No se pudo enviar el correo ahora. Inténtalo de nuevo más tarde.',
        )
    else:
        messages.success(
            request,
            'Si existe una cuenta sin verificar con ese correo, enviaremos un enlace.',
        )

    return redirect('verificacion_pendiente')


def verificar_correo(request, uidb64, token):
    try:
        usuario_id = force_str(urlsafe_base64_decode(uidb64))
        usuario = User.objects.get(pk=usuario_id)
    except (BinasciiError, TypeError, ValueError, OverflowError, User.DoesNotExist):
        messages.error(
            request,
            'El enlace no es válido o ha caducado. Solicita uno nuevo.',
        )
        return redirect('verificacion_pendiente')

    if email_is_verified(usuario):
        messages.info(request, 'Esta cuenta ya está verificada. Puedes iniciar sesión.')
        return redirect('inicio')

    if not default_token_generator.check_token(usuario, token):
        messages.error(
            request,
            'El enlace no es válido o ha caducado. Solicita uno nuevo.',
        )
        return redirect('verificacion_pendiente')

    with transaction.atomic():
        verificacion, _ = EmailVerification.objects.get_or_create(user=usuario)
        verificacion.email_verified = True
        verificacion.save(update_fields=['email_verified'])
        if not usuario.is_active:
            usuario.is_active = True
            usuario.save(update_fields=['is_active'])
    messages.success(request, 'Tu correo se verificó correctamente. Ya puedes iniciar sesión.')
    return redirect('inicio')


@verified_required
def panel(request):
    campos_destacados = CAMPOS_DEMOSTRACION
    partidos_disponibles = PARTIDOS_DEMOSTRACION
    return render(request, 'principal/panel.html', {
        'campos_destacados': campos_destacados,
        'partidos_disponibles': partidos_disponibles,
    })


@verified_required
def campos(request):
    return render(request, 'principal/campos.html', {
        'campos_destacados': CAMPOS_DEMOSTRACION,
    })


@verified_required
def partidos(request):
    return render(request, 'principal/partidos.html', {
        'partidos_disponibles': PARTIDOS_DEMOSTRACION,
    })


@verified_required
def mis_partidos(request):
    return render(request, 'principal/mis_partidos.html', {
        'proximos_partidos': [],
        'partidos_anteriores': [],
    })


@verified_required
def mis_equipos(request):
    return render(request, 'principal/mis_equipos.html', {
        'equipos': [],
    })


@verified_required
def perfil(request):
    return render(request, 'principal/perfil.html', {
        'estadisticas_demostracion': [
            {'nombre': 'Partidos jugados', 'i18n_key': 'profile.gamesPlayed', 'valor': '12'},
            {'nombre': 'Valoración', 'i18n_key': 'profile.rating', 'valor': '4.8 / 5'},
            {'nombre': 'Asistencia', 'i18n_key': 'profile.attendance', 'valor': '92 %'},
        ],
    })


@verified_required
def ajustes(request):
    return render(request, 'principal/ajustes.html')


@require_POST
def cerrar_sesion(request):
    logout(request)
    messages.success(request, 'Has cerrado sesión correctamente.')
    return redirect('inicio')
