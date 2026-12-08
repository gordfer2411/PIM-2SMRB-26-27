from typing import NoReturn

from django.contrib import messages
from django.contrib.auth import get_user_model
from django.db import transaction
from django.shortcuts import redirect
from django.urls import reverse

from allauth.account.models import EmailAddress
from allauth.core.exceptions import ImmediateHttpResponse
from allauth.socialaccount.adapter import DefaultSocialAccountAdapter

from .authentication import email_is_verified
from .models import EmailVerification


User = get_user_model()


class PachangonSocialAccountAdapter(DefaultSocialAccountAdapter):
    def is_open_for_signup(self, request, sociallogin):
        return sociallogin.account.provider == 'google'

    def pre_social_login(self, request, sociallogin):
        if sociallogin.account.provider != 'google':
            return

        sociallogin.state['next'] = reverse('panel')

        google_email = self._google_email(sociallogin)
        if not google_email:
            self._stop_google_login(
                request,
                'Google no proporcionó un correo electrónico válido.',
                'inicio',
            )

        if sociallogin.is_existing:
            user = sociallogin.user
            if email_is_verified(user):
                if user.email:
                    self._sync_verified_email(user, user.email)
                return
            if self._google_email_is_verified(sociallogin, user.email):
                self._sync_verified_email(user, user.email)
                return
            self._require_pachangon_verification(
                request,
                user,
                'Debes verificar tu correo con Pachangón antes de continuar.',
            )
            if user.email:
                self._sync_verified_email(user, user.email)
            return

        user = User.objects.filter(email__iexact=google_email).first()
        if user is not None:
            if email_is_verified(user):
                self._stop_google_login(
                    request,
                    'No se pudo vincular la cuenta. Inicia sesión con tu correo y contraseña.',
                    'inicio',
                )
            self._require_pachangon_verification(
                request,
                user,
                'Debes verificar tu correo con Pachangón antes de continuar.',
            )
            self._stop_google_login(
                request,
                'No se pudo vincular la cuenta. Inicia sesión con tu correo y contraseña.',
                'inicio',
            )

    def save_user(self, request, sociallogin, form=None):
        if sociallogin.account.provider != 'google':
            return super().save_user(request, sociallogin, form)

        google_email = self._google_email(sociallogin)
        user_email = getattr(sociallogin.user, 'email', '')
        if (
            not google_email
            or not user_email
            or self._normalize_email(google_email) != self._normalize_email(user_email)
        ):
            self._stop_google_login(
                request,
                'No se pudo validar el correo recibido de Google.',
                'inicio',
            )

        email_is_verified_by_google = self._google_email_is_verified(
            sociallogin,
            user_email,
        )
        user = super().save_user(request, sociallogin, form)
        if email_is_verified_by_google:
            self._sync_verified_email(user, user_email)
            return user

        self._require_pachangon_verification(
            request,
            user,
            'Te enviamos un correo para verificar tu cuenta de Pachangón.',
        )
        if email_is_verified(user):
            self._sync_verified_email(user, user_email)
        return user

    @staticmethod
    def _normalize_email(email):
        return email.strip().casefold() if email else ''

    def _google_email(self, sociallogin):
        if sociallogin.account.provider != 'google':
            return None

        for address in sociallogin.email_addresses:
            if address.email:
                return address.email.strip()

        email = getattr(sociallogin.user, 'email', '')
        return email.strip() if email else None

    def _google_email_is_verified(self, sociallogin, email):
        if sociallogin.account.provider != 'google' or not email:
            return False

        normalized_email = self._normalize_email(email)
        return any(
            address.verified
            and self._normalize_email(address.email) == normalized_email
            for address in sociallogin.email_addresses
        )

    @staticmethod
    def _sync_verified_email(user, email):
        if not email:
            raise ValueError('A verified email is required to synchronize verification.')

        with transaction.atomic():
            address, _ = EmailAddress.objects.get_or_create(
                user=user,
                email__iexact=email,
                defaults={
                    'email': email,
                    'primary': True,
                    'verified': True,
                },
            )
            if not address.verified:
                address.verified = True
                address.save(update_fields=['verified'])

            verification, _ = EmailVerification.objects.get_or_create(user=user)
            if not verification.email_verified:
                verification.email_verified = True
                verification.save(update_fields=['email_verified'])

            if not user.is_active:
                user.is_active = True
                user.save(update_fields=['is_active'])

    def _require_pachangon_verification(self, request, user, message):
        if email_is_verified(user):
            return

        if user.is_active:
            user.is_active = False
            user.save(update_fields=['is_active'])

        if user.email:
            from .views import _enviar_correo_verificacion

            email_sent = _enviar_correo_verificacion(request, user)
        else:
            email_sent = False

        if email_sent:
            messages.info(request, message)
        else:
            messages.error(
                request,
                'No se pudo enviar el correo ahora. Solicita otro desde la página de verificación.',
            )
        raise ImmediateHttpResponse(redirect('verificacion_pendiente'))

    @staticmethod
    def _stop_google_login(request, message, destination) -> NoReturn:
        messages.error(request, message)
        raise ImmediateHttpResponse(redirect(destination))
