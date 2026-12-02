import re
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta
from threading import Barrier
from unittest.mock import patch

from anymail.exceptions import AnymailError
from django.contrib.auth import get_user_model
from django.contrib.auth.tokens import default_token_generator
from django.core import mail
from django.contrib.staticfiles import finders
from django.db import close_old_connections
from django.test import Client, TestCase, TransactionTestCase, override_settings
from django.templatetags.static import static
from django.urls import reverse
from django.utils.http import urlsafe_base64_encode
from django.utils.encoding import force_bytes

User = get_user_model()


@override_settings(EMAIL_BACKEND='django.core.mail.backends.locmem.EmailBackend')
class AuthenticationFlowTests(TestCase):
    password = 'Pachangon-Safe-Login-82!'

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
