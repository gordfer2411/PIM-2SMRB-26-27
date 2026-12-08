import base64
import re
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta
from email import policy
from email.parser import BytesParser
from threading import Barrier
from types import SimpleNamespace
from urllib.parse import parse_qs, urlparse
from unittest.mock import Mock, patch

from anymail.exceptions import AnymailError
from django.contrib.auth import get_user_model
from django.contrib.auth.tokens import default_token_generator
from django.contrib.messages.storage.fallback import FallbackStorage
from django.core import mail
from django.core.mail import send_mail
from django.contrib.staticfiles import finders
from django.db import close_old_connections
from django.test import (
    Client,
    RequestFactory,
    SimpleTestCase,
    TestCase,
    TransactionTestCase,
    override_settings,
)
from django.templatetags.static import static
from django.urls import NoReverseMatch, resolve, reverse
from django.utils.http import urlsafe_base64_encode
from django.utils.encoding import force_bytes
from django.contrib.sessions.middleware import SessionMiddleware
from allauth.core.exceptions import ImmediateHttpResponse
from allauth.account.models import EmailAddress as AllauthEmailAddress
from allauth.socialaccount.models import SocialAccount, SocialApp, SocialLogin
from allauth.socialaccount.providers.google.provider import GoogleProvider
from requests.exceptions import Timeout

from .authentication import VerifiedAllauthBackend
from .email_backends import (
    GMAIL_MESSAGES_SEND_URL,
    GMAIL_SEND_SCOPE,
    GOOGLE_TOKEN_URI,
    GmailApiError,
)
from .social_adapters import PachangonSocialAccountAdapter

User = get_user_model()


@override_settings(EMAIL_BACKEND='django.core.mail.backends.locmem.EmailBackend')
class AuthenticationFlowTests(TestCase):
    password = 'Pachangon-Safe-Login-82!'

    def test_allauth_confirmation_route_does_not_expose_default_auth_pages(self):
        confirmation_url = reverse(
            'account_confirm_email',
            kwargs={'key': 'test-confirmation-key'},
        )

        self.assertEqual(
            confirmation_url,
            '/accounts/confirm-email/test-confirmation-key/',
        )
        self.assertEqual(
            resolve(confirmation_url).url_name,
            'account_confirm_email',
        )
        with self.assertRaises(NoReverseMatch):
            reverse('account_login')
        with self.assertRaises(NoReverseMatch):
            reverse('account_signup')

    def create_verified_user(self, **kwargs):
        usuario = User.objects.create_user(**kwargs)
        verificacion = usuario.email_verification
        verificacion.email_verified = True
        verificacion.save(update_fields=['email_verified'])
        return usuario

    def test_registration_creates_inactive_user_and_sends_verification_email(self):
        response = self.client.post(reverse('inicio'), {
            'tipo': 'register',
            'nombre': 'Alex García',
            'email': 'alex@example.com',
            'password': self.password,
            'password_confirm': self.password,
        })

        self.assertRedirects(response, reverse('verificacion_pendiente'))
        usuario = User.objects.get(email='alex@example.com')
        self.assertTrue(usuario.check_password(self.password))
        self.assertNotEqual(usuario.password, self.password)
        self.assertFalse(usuario.is_active)
        self.assertFalse(usuario.email_verification.email_verified)
        self.assertNotIn('_auth_user_id', self.client.session)
        self.assertEqual(len(mail.outbox), 1)
        self.assertNotIn(self.password, mail.outbox[0].body)
        link = re.search(r'http://testserver(/verificar/\S+)', mail.outbox[0].body)
        self.assertIsNotNone(link)
        self.assertEqual(len(mail.outbox[0].alternatives), 1)
        html_body, mimetype = mail.outbox[0].alternatives[0]
        self.assertEqual(mimetype, 'text/html')
        self.assertIn('PACHANGÓN', html_body)
        self.assertIn('Verificar mi cuenta', html_body)
        self.assertIn(link.group(1), html_body)

        verification_response = self.client.get(link.group(1))

        self.assertRedirects(verification_response, reverse('inicio'))
        usuario.refresh_from_db()
        self.assertTrue(usuario.is_active)
        self.assertTrue(usuario.email_verification.email_verified)

    def test_registration_handles_email_provider_failure_and_logs_safely(self):
        provider_detail = 'private-provider-response'
        with patch(
            'principal.views.send_mail',
            side_effect=AnymailError(provider_detail),
        ):
            with self.assertLogs('principal.views', level='ERROR') as captured:
                response = self.client.post(reverse('inicio'), {
                    'tipo': 'register',
                    'nombre': 'Alex García',
                    'email': 'alex@example.com',
                    'password': self.password,
                    'password_confirm': self.password,
                }, follow=True)

        self.assertContains(
            response,
            'No se pudo enviar el correo. Puedes solicitar otro.',
        )
        self.assertContains(response, 'Reenviar correo de verificación')
        usuario = User.objects.get(email='alex@example.com')
        self.assertFalse(usuario.is_active)
        self.assertFalse(usuario.email_verification.email_verified)
        self.assertIn('AnymailError', captured.output[0])
        self.assertNotIn(provider_detail, '\n'.join(captured.output))

    def test_failed_resend_shows_clear_message_and_logs_safely(self):
        User.objects.create_user(
            username='alex@example.com',
            email='alex@example.com',
            password=self.password,
            is_active=False,
        )
        provider_detail = 'private-provider-response'
        with patch(
            'principal.views.send_mail',
            side_effect=AnymailError(provider_detail),
        ):
            with self.assertLogs('principal.views', level='ERROR') as captured:
                response = self.client.post(
                    reverse('reenviar_verificacion'),
                    {'email': 'alex@example.com'},
                    follow=True,
                )

        self.assertContains(
            response,
            'No se pudo enviar el correo ahora. Inténtalo de nuevo más tarde.',
        )
        self.assertContains(response, 'Reenviar correo de verificación')
        self.assertIn('AnymailError', captured.output[0])
        self.assertNotIn(provider_detail, '\n'.join(captured.output))

    def test_registration_rejects_case_insensitive_duplicate_email(self):
        User.objects.create_user(
            username='alex@example.com',
            email='alex@example.com',
            password=self.password,
        )

        response = self.client.post(reverse('inicio'), {
            'tipo': 'register',
            'nombre': 'Alex García',
            'email': 'ALEX@example.com',
            'password': self.password,
            'password_confirm': self.password,
        })

        self.assertContains(response, 'Ese correo ya está registrado.')
        self.assertEqual(User.objects.count(), 1)

    def test_registration_rejects_mismatched_passwords(self):
        response = self.client.post(reverse('inicio'), {
            'tipo': 'register',
            'nombre': 'Alex García',
            'email': 'alex@example.com',
            'password': self.password,
            'password_confirm': 'Other-password-62!',
        })

        self.assertContains(response, 'Las contraseñas no coinciden.')
        self.assertFalse(User.objects.filter(email='alex@example.com').exists())

    def test_login_accepts_email_case_insensitively(self):
        self.create_verified_user(
            username='alex@example.com',
            email='alex@example.com',
            password=self.password,
        )

        response = self.client.post(reverse('inicio'), {
            'tipo': 'login',
            'email': 'ALEX@example.com',
            'password': self.password,
        })

        self.assertRedirects(response, reverse('panel'))
        self.assertIn('_auth_user_id', self.client.session)

    def test_login_rejects_invalid_credentials(self):
        response = self.client.post(reverse('inicio'), {
            'tipo': 'login',
            'email': 'alex@example.com',
            'password': 'incorrecta',
        })

        self.assertContains(response, 'Correo o contraseña incorrectos.')
        self.assertNotIn('_auth_user_id', self.client.session)

    def test_allauth_password_login_still_requires_verified_email(self):
        usuario = User.objects.create_user(
            username='alex@example.com',
            email='alex@example.com',
            password=self.password,
        )
        backend = VerifiedAllauthBackend()

        self.assertIsNone(backend.authenticate(
            None,
            username='alex@example.com',
            password=self.password,
        ))

        usuario.email_verification.email_verified = True
        usuario.email_verification.save(update_fields=['email_verified'])
        self.assertEqual(
            backend.authenticate(
                None,
                username='alex@example.com',
                password=self.password,
            ),
            usuario,
        )

    @override_settings(GOOGLE_OAUTH_ENABLED=False)
    def test_google_button_is_disabled_until_credentials_are_configured(self):
        response = self.client.get(reverse('inicio'))

        self.assertContains(response, 'Google')
        self.assertContains(response, 'disabled')
        self.assertContains(response, 'Apple')
        self.assertNotContains(response, '/accounts/google/login/')

    @override_settings(
        GOOGLE_OAUTH_ENABLED=True,
        SOCIALACCOUNT_PROVIDERS={
            'google': {
                'APPS': [{
                    'client_id': 'test-client-id',
                    'secret': 'test-client-secret',
                    'key': '',
                }],
                'AUTH_PARAMS': {
                    'access_type': 'online',
                    'prompt': 'select_account',
                },
                'OAUTH_PKCE_ENABLED': True,
            },
        },
    )
    def test_google_oauth_starts_with_a_csrf_protected_post(self):
        csrf_client = Client(enforce_csrf_checks=True)
        csrf_client.get(reverse('inicio'))
        csrf_token = csrf_client.cookies['csrftoken'].value
        login_url = reverse('google_login')

        rejected_response = csrf_client.post(login_url)
        response = csrf_client.post(
            login_url,
            HTTP_X_CSRFTOKEN=csrf_token,
        )

        self.assertEqual(rejected_response.status_code, 403)
        self.assertEqual(response.status_code, 302)
        self.assertTrue(response.url.startswith(
            'https://accounts.google.com/'
        ))
        authorization_params = parse_qs(urlparse(response.url).query)
        self.assertEqual(
            authorization_params['redirect_uri'],
            ['http://testserver/accounts/google/login/callback/'],
        )
        self.assertEqual(
            authorization_params['prompt'],
            ['select_account'],
        )
        self.assertEqual(
            authorization_params['code_challenge_method'],
            ['S256'],
        )

    def test_logout_clears_the_authenticated_session(self):
        self.create_verified_user(
            username='alex@example.com',
            email='alex@example.com',
            password=self.password,
        )
        self.client.login(username='alex@example.com', password=self.password)

        response = self.client.post(reverse('cerrar_sesion'))

        self.assertRedirects(response, reverse('inicio'))
        self.assertNotIn('_auth_user_id', self.client.session)

    def test_session_remains_authenticated_on_the_panel(self):
        usuario = self.create_verified_user(
            username='alex@example.com',
            email='alex@example.com',
            password=self.password,
        )
        self.client.post(reverse('inicio'), {
            'tipo': 'login',
            'email': usuario.email,
            'password': self.password,
        })

        response = self.client.get(reverse('panel'))

        self.assertContains(response, 'Cerrar sesión')
        self.assertEqual(
            self.client.session['_auth_user_id'],
            str(usuario.pk),
        )

    def test_admin_redirects_anonymous_users_to_its_login_page(self):
        response = self.client.get('/admin/')

        self.assertRedirects(
            response,
            '/admin/login/?next=/admin/',
            fetch_redirect_response=False,
        )

    def test_login_and_logout_posts_require_csrf_tokens(self):
        csrf_client = Client(enforce_csrf_checks=True)
        csrf_client.get(reverse('inicio'))
        csrf_token = csrf_client.cookies['csrftoken'].value

        login_response = csrf_client.post(reverse('inicio'), {
            'tipo': 'login',
            'email': 'alex@example.com',
            'password': 'incorrecta',
        }, HTTP_X_CSRFTOKEN=csrf_token)
        login_without_csrf = csrf_client.post(reverse('inicio'), {
            'tipo': 'login',
            'email': 'alex@example.com',
            'password': 'incorrecta',
        })
        logout_without_csrf = csrf_client.post(reverse('cerrar_sesion'))

        self.assertEqual(login_response.status_code, 200)
        self.assertEqual(login_without_csrf.status_code, 403)
        self.assertEqual(logout_without_csrf.status_code, 403)


    def test_verification_link_activates_account(self):
        usuario = User.objects.create_user(
            username='alex@example.com',
            email='alex@example.com',
            password=self.password,
            is_active=False,
        )
        uidb64 = urlsafe_base64_encode(force_bytes(usuario.pk))
        token = default_token_generator.make_token(usuario)

        response = self.client.get(reverse(
            'verificar_correo',
            kwargs={'uidb64': uidb64, 'token': token},
        ))

        self.assertRedirects(response, reverse('inicio'))
        usuario.refresh_from_db()
        self.assertTrue(usuario.is_active)
        self.assertTrue(usuario.email_verification.email_verified)

    def test_expired_verification_link_offers_resend(self):
        usuario = User.objects.create_user(
            username='alex@example.com',
            email='alex@example.com',
            password=self.password,
            is_active=False,
        )
        uidb64 = urlsafe_base64_encode(force_bytes(usuario.pk))
        created_at = datetime(2026, 1, 1, 12, 0, 0)
        with override_settings(PASSWORD_RESET_TIMEOUT=1):
            with patch.object(default_token_generator, '_now', return_value=created_at):
                token = default_token_generator.make_token(usuario)
            with patch.object(
                default_token_generator,
                '_now',
                return_value=created_at + timedelta(seconds=2),
            ):
                response = self.client.get(
                    reverse(
                        'verificar_correo',
                        kwargs={'uidb64': uidb64, 'token': token},
                    ),
                    follow=True,
                )

        self.assertContains(response, 'ha caducado')
        self.assertContains(response, 'Reenviar correo de verificación')
        usuario.refresh_from_db()
        self.assertFalse(usuario.is_active)
        self.assertFalse(usuario.email_verification.email_verified)

    def test_unverified_user_cannot_login_and_can_request_another_email(self):
        usuario = User.objects.create_user(
            username='alex@example.com',
            email='alex@example.com',
            password=self.password,
        )
        self.assertTrue(usuario.is_active)
        self.assertFalse(usuario.email_verification.email_verified)

        login_response = self.client.post(reverse('inicio'), {
            'tipo': 'login',
            'email': 'alex@example.com',
            'password': self.password,
        }, follow=True)
        resend_response = self.client.post(
            reverse('reenviar_verificacion'),
            {'email': 'ALEX@example.com'},
            follow=True,
        )

        self.assertContains(login_response, 'Debes verificar tu correo')
        self.assertNotIn('_auth_user_id', self.client.session)
        self.assertContains(resend_response, 'Si existe una cuenta sin verificar')
        self.assertEqual(len(mail.outbox), 1)

    def test_verification_resend_does_not_disclose_unknown_email(self):
        response = self.client.post(
            reverse('reenviar_verificacion'),
            {'email': 'missing@example.com'},
            follow=True,
        )

        self.assertContains(response, 'Si existe una cuenta sin verificar')
        self.assertEqual(len(mail.outbox), 0)

    def test_anonymous_user_is_redirected_from_panel_to_login(self):
        response = self.client.get(reverse('panel'))

        self.assertEqual(response.status_code, 302)
        self.assertTrue(response.url.startswith(reverse('inicio')))
        self.assertIn('next=', response.url)

    def test_all_navigation_pages_render_with_their_own_template(self):
        usuario = self.create_verified_user(
            username='alex@example.com',
            email='alex@example.com',
            password=self.password,
        )
        self.client.force_login(usuario)
        pages = [
            ('panel', 'principal/panel.html'),
            ('campos', 'principal/campos.html'),
            ('partidos', 'principal/partidos.html'),
            ('mis_partidos', 'principal/mis_partidos.html'),
            ('mis_equipos', 'principal/mis_equipos.html'),
            ('perfil', 'principal/perfil.html'),
            ('ajustes', 'principal/ajustes.html'),
        ]
        navigation_urls = [reverse(route_name) for route_name, _ in pages]

        for route_name, template_name in pages:
            with self.subTest(route=route_name):
                response = self.client.get(reverse(route_name))

                self.assertEqual(response.status_code, 200)
                self.assertTemplateUsed(response, template_name)
                self.assertContains(response, 'aria-current="page"')
                for url in navigation_urls:
                    self.assertContains(response, f'href="{url}"')

    def test_interior_pages_have_shared_preferences_and_profile_controls(self):
        usuario = self.create_verified_user(
            username='alex@example.com',
            email='alex@example.com',
            password=self.password,
            first_name='Alex',
        )
        self.client.force_login(usuario)
        page_names = (
            'panel',
            'campos',
            'partidos',
            'mis_partidos',
            'mis_equipos',
            'perfil',
            'ajustes',
        )

        for route_name in page_names:
            with self.subTest(route=route_name):
                response = self.client.get(reverse(route_name))

                self.assertContains(response, 'id="panel-language"')
                self.assertContains(response, 'id="theme-toggle"')
                self.assertContains(response, f'id="profile-link" href="{reverse("perfil")}"')
                self.assertContains(response, 'data-i18n="nav.home"')
                self.assertContains(response, f'src="{static("principal/img/pachangon_pin.png")}"')
                self.assertContains(response, static('principal/js/interior_preferences.js'))
                self.assertContains(response, static('principal/css/interior_preferences.css'))

    def test_interior_logo_static_asset_is_a_valid_png(self):
        logo_path = finders.find('principal/img/pachangon_pin.png')

        self.assertIsNotNone(logo_path)
        with open(logo_path, 'rb') as logo_file:
            header = logo_file.read(24)

        self.assertEqual(header[:8], b'\x89PNG\r\n\x1a\n')
        self.assertEqual(int.from_bytes(header[16:20], 'big'), 192)
        self.assertEqual(int.from_bytes(header[20:24], 'big'), 271)

    def test_demonstration_field_search_supports_the_english_labels(self):
        usuario = self.create_verified_user(
            username='alex@example.com',
            email='alex@example.com',
            password=self.password,
        )
        self.client.force_login(usuario)

        response = self.client.get(reverse('campos'))

        self.assertContains(
            response,
            'data-search="cancha central centro deportivo madrid central pitch sports center madrid"',
        )

    def test_all_navigation_pages_require_authentication(self):
        page_names = (
            'panel',
            'campos',
            'partidos',
            'mis_partidos',
            'mis_equipos',
            'perfil',
            'ajustes',
        )

        for route_name in page_names:
            with self.subTest(route=route_name):
                response = self.client.get(reverse(route_name))

                self.assertEqual(response.status_code, 302)
                self.assertTrue(response.url.startswith(reverse('inicio')))

    def test_inactive_session_is_rejected_by_panel(self):
        usuario = User.objects.create_user(
            username='alex@example.com',
            email='alex@example.com',
            password=self.password,
            is_active=False,
        )
        self.client.force_login(usuario)

        response = self.client.get(reverse('panel'))

        self.assertEqual(response.status_code, 302)
        self.assertTrue(response.url.startswith(reverse('inicio')))
        self.assertIn('next=', response.url)

    def test_unverified_session_is_redirected_for_every_navigation_page(self):
        usuario = User.objects.create_user(
            username='alex@example.com',
            email='alex@example.com',
            password=self.password,
        )
        page_names = (
            'panel',
            'campos',
            'partidos',
            'mis_partidos',
            'mis_equipos',
            'perfil',
            'ajustes',
        )

        for route_name in page_names:
            with self.subTest(route=route_name):
                self.client.force_login(usuario)
                response = self.client.get(reverse(route_name))

                self.assertEqual(response.status_code, 302)
                self.assertEqual(response.url, reverse('verificacion_pendiente'))

    def test_unverified_session_is_rejected_by_panel(self):
        usuario = User.objects.create_user(
            username='alex@example.com',
            email='alex@example.com',
            password=self.password,
        )
        self.client.force_login(usuario)

        response = self.client.get(reverse('panel'))

        self.assertEqual(response.status_code, 302)
        self.assertEqual(response.url, reverse('verificacion_pendiente'))

    def test_unverified_staff_cannot_access_admin(self):
        usuario = User.objects.create_user(
            username='admin@example.com',
            email='admin@example.com',
            password=self.password,
            is_staff=True,
        )
        self.client.force_login(usuario)

        response = self.client.get('/admin/')

        self.assertEqual(response.status_code, 302)
        self.assertIn('/admin/login/', response.url)

    def test_verified_staff_can_access_admin(self):
        usuario = self.create_verified_user(
            username='admin@example.com',
            email='admin@example.com',
            password=self.password,
            is_staff=True,
        )
        self.client.force_login(usuario)

        response = self.client.get('/admin/')

        self.assertEqual(response.status_code, 200)


class GoogleSocialAccountAdapterTests(TestCase):
    @override_settings(
        SOCIALACCOUNT_PROVIDERS={
            'google': {'EMAIL_AUTHENTICATION': True},
        },
    )
    def test_verified_google_email_matches_existing_account_without_duplicate(self):
        usuario = User.objects.create_user(
            username='alex@example.com',
            email='alex@example.com',
            password='Pachangon-Safe-Login-82!',
        )
        request = RequestFactory().get('/')
        sociallogin = SocialLogin(
            user=User(),
            account=SocialAccount(
                provider='google',
                uid='google-subject-123',
            ),
            email_addresses=[
                AllauthEmailAddress(
                    email='alex@example.com',
                    verified=True,
                ),
            ],
            provider=GoogleProvider(
                request,
                app=SocialApp(
                    provider='google',
                    name='Google test app',
                    client_id='test-client-id',
                    secret='test-client-secret',
                ),
            ),
        )

        sociallogin.lookup()

        self.assertTrue(sociallogin.is_existing)
        self.assertEqual(sociallogin.user.pk, usuario.pk)
        self.assertEqual(User.objects.count(), 1)

    def test_google_signup_creates_a_verified_local_account(self):
        usuario = User(
            username='',
            email='alex@example.com',
            first_name='Alex',
        )
        sociallogin = SocialLogin(
            user=usuario,
            account=SocialAccount(
                provider='google',
                uid='google-subject-123',
                user=usuario,
            ),
            email_addresses=[
                AllauthEmailAddress(
                    email='alex@example.com',
                    verified=True,
                    primary=True,
                ),
            ],
        )
        request = RequestFactory().get('/')
        SessionMiddleware(lambda req: None).process_request(request)
        request.session.save()

        saved_user = PachangonSocialAccountAdapter().save_user(
            request,
            sociallogin,
        )

        self.assertEqual(saved_user.pk, usuario.pk)
        self.assertFalse(saved_user.has_usable_password())
        self.assertTrue(
            User.objects.get(pk=saved_user.pk)
            .email_verification.email_verified
        )
        self.assertTrue(
            AllauthEmailAddress.objects.get(
                user=saved_user,
                email__iexact='alex@example.com',
            ).verified
        )
        self.assertTrue(saved_user.is_active)

    def make_request(self):
        request = RequestFactory().get('/')
        SessionMiddleware(lambda req: None).process_request(request)
        request.session.save()
        request._messages = FallbackStorage(request)
        return request

    def test_unverified_google_signup_uses_pachangon_verification(self):
        usuario = User(
            username='',
            email='alex@example.com',
            first_name='Alex',
        )
        sociallogin = SocialLogin(
            user=usuario,
            account=SocialAccount(
                provider='google',
                uid='google-subject-456',
                user=usuario,
            ),
            email_addresses=[
                AllauthEmailAddress(
                    email='alex@example.com',
                    verified=False,
                    primary=True,
                ),
            ],
        )
        request = self.make_request()

        with patch(
            'principal.views._enviar_correo_verificacion',
            return_value=True,
        ) as send_verification:
            with self.assertRaises(ImmediateHttpResponse) as raised:
                PachangonSocialAccountAdapter().save_user(request, sociallogin)

        saved_user = User.objects.get(email='alex@example.com')
        self.assertEqual(
            raised.exception.response.url,
            reverse('verificacion_pendiente'),
        )
        self.assertFalse(saved_user.is_active)
        self.assertFalse(saved_user.email_verification.email_verified)
        self.assertFalse(
            AllauthEmailAddress.objects.get(
                user=saved_user,
                email__iexact='alex@example.com',
            ).verified
        )
        send_verification.assert_called_once_with(request, saved_user)

    def make_sociallogin(self, user, email, verified):
        return SimpleNamespace(
            account=SimpleNamespace(provider='google'),
            is_existing=True,
            state={},
            user=user,
            email_addresses=[
                SimpleNamespace(email=email, verified=verified),
            ],
        )

    def test_google_login_redirects_to_panel_instead_of_requested_next(self):
        request = self.make_request()
        sociallogin = SocialLogin(
            user=User(email='new@example.com'),
            account=SocialAccount(provider='google', uid='google-subject-789'),
            email_addresses=[
                AllauthEmailAddress(
                    email='new@example.com',
                    verified=True,
                ),
            ],
        )
        sociallogin.state['next'] = 'https://example.net/'

        PachangonSocialAccountAdapter().pre_social_login(request, sociallogin)

        self.assertEqual(
            sociallogin.get_redirect_url(request),
            reverse('panel'),
        )

    def test_verified_google_email_verifies_existing_account(self):
        usuario = User.objects.create_user(
            username='alex@example.com',
            email='alex@example.com',
            password='Pachangon-Safe-Login-82!',
            is_active=False,
        )
        sociallogin = self.make_sociallogin(
            usuario,
            'ALEX@example.com',
            verified=True,
        )

        PachangonSocialAccountAdapter().pre_social_login(None, sociallogin)

        usuario.refresh_from_db()
        self.assertTrue(usuario.is_active)
        self.assertTrue(usuario.email_verification.email_verified)
        self.assertTrue(
            AllauthEmailAddress.objects.get(
                user=usuario,
                email__iexact='alex@example.com',
            ).verified
        )

    def test_unverified_google_email_does_not_verify_existing_account(self):
        usuario = User.objects.create_user(
            username='alex@example.com',
            email='alex@example.com',
            password='Pachangon-Safe-Login-82!',
            is_active=False,
        )
        sociallogin = self.make_sociallogin(
            usuario,
            'alex@example.com',
            verified=False,
        )

        request = self.make_request()
        with patch(
            'principal.views._enviar_correo_verificacion',
            return_value=True,
        ) as send_verification:
            with self.assertRaises(ImmediateHttpResponse) as raised:
                PachangonSocialAccountAdapter().pre_social_login(
                    request,
                    sociallogin,
                )

        usuario.refresh_from_db()
        self.assertFalse(usuario.is_active)
        self.assertFalse(usuario.email_verification.email_verified)
        self.assertEqual(
            raised.exception.response.url,
            reverse('verificacion_pendiente'),
        )
        send_verification.assert_called_once_with(request, usuario)


@override_settings(EMAIL_BACKEND='django.core.mail.backends.locmem.EmailBackend')
class ConcurrentRegistrationTests(TransactionTestCase):
    password = 'Pachangon-Concurrent-82!'

    def test_simultaneous_duplicate_registrations_create_one_account(self):
        create_barrier = Barrier(2)
        create_user = User.objects.create_user

        def create_user_after_both_requests_arrive(*args, **kwargs):
            create_barrier.wait(timeout=10)
            return create_user(*args, **kwargs)

        def register():
            close_old_connections()
            try:
                return Client().post(reverse('inicio'), {
                    'tipo': 'register',
                    'nombre': 'Alex García',
                    'email': 'alex@example.com',
                    'password': self.password,
                    'password_confirm': self.password,
                })
            finally:
                close_old_connections()

        with patch.object(
            User.objects,
            'create_user',
            side_effect=create_user_after_both_requests_arrive,
        ):
            with ThreadPoolExecutor(max_workers=2) as executor:
                responses = list(executor.map(lambda _: register(), range(2)))

        self.assertEqual(sorted(response.status_code for response in responses), [200, 302])
        self.assertEqual(
            User.objects.filter(email__iexact='alex@example.com').count(),
            1,
        )
        self.assertEqual(
            sum(
                'Ese correo ya está registrado.'
                in response.content.decode()
                for response in responses
            ),
            1,
        )
        self.assertEqual(len(mail.outbox), 1)


@override_settings(
    EMAIL_BACKEND='principal.email_backends.GmailApiEmailBackend',
    DEFAULT_FROM_EMAIL='sender@example.com',
    GMAIL_API_CLIENT_ID='test-client-id',
    GMAIL_API_CLIENT_SECRET='test-client-secret',
    GMAIL_API_REFRESH_TOKEN='test-refresh-token',
    GMAIL_API_TIMEOUT_SECONDS=7.5,
)
class GmailApiEmailBackendTests(SimpleTestCase):
    def test_sends_mime_message_with_only_gmail_send_scope_and_timeout(self):
        with (
            patch('principal.email_backends.Credentials') as credentials_factory,
            patch(
                'principal.email_backends.AuthorizedSession',
            ) as session_factory,
        ):
            response = Mock()
            session = session_factory.return_value
            session.post.return_value = response

            sent_count = send_mail(
                'Verify your account',
                'Plain verification body',
                'sender@example.com',
                ['recipient@example.com'],
                html_message='<p>HTML verification body</p>',
            )

        self.assertEqual(sent_count, 1)
        credentials_factory.assert_called_once_with(
            token=None,
            refresh_token='test-refresh-token',
            token_uri=GOOGLE_TOKEN_URI,
            client_id='test-client-id',
            client_secret='test-client-secret',
            scopes=[GMAIL_SEND_SCOPE],
        )
        session_factory.assert_called_once_with(
            credentials_factory.return_value,
            max_refresh_attempts=1,
            refresh_timeout=7.5,
        )
        session.post.assert_called_once()
        self.assertEqual(
            session.post.call_args.args[0],
            GMAIL_MESSAGES_SEND_URL,
        )
        self.assertEqual(session.post.call_args.kwargs['timeout'], 7.5)
        response.raise_for_status.assert_called_once_with()
        session.close.assert_called_once_with()

        raw_message = session.post.call_args.kwargs['json']['raw']
        decoded_message = base64.urlsafe_b64decode(raw_message)
        parsed_message = BytesParser(policy=policy.default).parsebytes(
            decoded_message,
        )
        self.assertEqual(parsed_message['To'], 'recipient@example.com')
        self.assertEqual(parsed_message['From'], 'sender@example.com')
        self.assertEqual(
            parsed_message.get_body(preferencelist=('plain',)).get_content().strip(),
            'Plain verification body',
        )
        self.assertEqual(
            parsed_message.get_body(preferencelist=('html',)).get_content().strip(),
            '<p>HTML verification body</p>',
        )

    def test_translates_api_timeouts_to_the_existing_mail_error_path(self):
        with (
            patch('principal.email_backends.Credentials'),
            patch(
                'principal.email_backends.AuthorizedSession',
            ) as session_factory,
        ):
            session = session_factory.return_value
            session.post.side_effect = Timeout('unreported transport detail')

            with self.assertRaises(GmailApiError) as raised:
                send_mail(
                    'Verify your account',
                    'Plain verification body',
                    'sender@example.com',
                    ['recipient@example.com'],
                    html_message='<p>HTML verification body</p>',
                )

        self.assertIsInstance(raised.exception, OSError)
        self.assertEqual(str(raised.exception), 'Gmail API request failed.')
        session.close.assert_called_once_with()
