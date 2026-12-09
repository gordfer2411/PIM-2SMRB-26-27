from datetime import timedelta

from django.contrib.auth import get_user_model
from django.db import connection
from django.test import Client, TestCase, TransactionTestCase
from django.urls import reverse
from django.utils import timezone

from .models import Campo, Partido, Reserva

User = get_user_model()


def create_verified_user(**kwargs):
    user = User.objects.create_user(**kwargs)
    user.email_verification.email_verified = True
    user.email_verification.save(update_fields=['email_verified'])
    return user


class AdminPanelAccessTests(TestCase):
    password = 'Pachangon-Test-Password-83!'

    def setUp(self):
        self.staff = create_verified_user(
            username='staff@example.com',
            email='staff@example.com',
            password=self.password,
            is_staff=True,
        )
        self.user = create_verified_user(
            username='user@example.com',
            email='user@example.com',
            password=self.password,
        )
        self.superuser = create_verified_user(
            username='root@example.com',
            email='root@example.com',
            password=self.password,
            is_staff=True,
            is_superuser=True,
        )

    def test_anonymous_and_regular_users_cannot_access_the_panel(self):
        response = self.client.get(reverse('admin_dashboard'))
        self.assertEqual(response.status_code, 302)
        self.assertTrue(response.url.startswith(reverse('inicio')))

        self.client.force_login(self.user)
        response = self.client.get(reverse('admin_dashboard'))
        self.assertEqual(response.status_code, 403)

    def test_inactive_staff_cannot_access_the_panel(self):
        inactive_staff = User.objects.create_user(
            username='inactive@example.com',
            email='inactive@example.com',
            password=self.password,
            is_active=False,
            is_staff=True,
        )
        self.client.force_login(inactive_staff)

        response = self.client.get(reverse('admin_dashboard'))

        self.assertNotEqual(response.status_code, 200)

    def test_management_views_reject_delete_requests(self):
        self.client.force_login(self.staff)
        routes = (
            ('admin_user_edit', [self.user.pk]),
            ('admin_field_edit', [1]),
            ('admin_match_edit', [1]),
        )

        for route, args in routes:
            with self.subTest(route=route):
                response = self.client.delete(reverse(route, args=args))
                self.assertEqual(response.status_code, 405)

    def test_unverified_staff_is_redirected_to_verification(self):
        unverified_staff = User.objects.create_user(
            username='unverified@example.com',
            email='unverified@example.com',
            password=self.password,
            is_staff=True,
        )
        self.client.force_login(unverified_staff)

        response = self.client.get(reverse('admin_dashboard'))

        self.assertRedirects(response, reverse('verificacion_pendiente'))

    def test_active_verified_staff_can_render_all_sections(self):
        self.client.force_login(self.staff)
        routes = (
            'admin_dashboard',
            'admin_users',
            'admin_fields',
            'admin_matches',
            'admin_administrators',
        )

        for route in routes:
            with self.subTest(route=route):
                response = self.client.get(reverse(route))
                self.assertEqual(response.status_code, 200)

    def test_user_update_does_not_expose_or_edit_password(self):
        self.client.force_login(self.staff)
        response = self.client.get(
            reverse('admin_user_edit', args=[self.user.pk])
        )

        self.assertEqual(response.status_code, 200)
        self.assertNotContains(response, 'type="password"')
        self.assertNotContains(response, self.user.password)

        response = self.client.post(
            reverse('admin_user_edit', args=[self.user.pk]),
            {'first_name': 'Nuevo', 'last_name': 'Nombre', 'is_active': 'on'},
        )
        self.assertRedirects(response, reverse('admin_users'))
        self.user.refresh_from_db()
        self.assertEqual(self.user.first_name, 'Nuevo')
        self.assertTrue(self.user.is_active)

    def test_panel_cannot_deactivate_the_last_active_superuser(self):
        self.assertTrue(self.superuser.is_superuser)
        self.assertEqual(
            User.objects.filter(is_superuser=True, is_active=True).count(),
            1,
        )

        self.client.force_login(self.staff)
        response = self.client.post(
            reverse('admin_user_edit', args=[self.superuser.pk]),
            {'first_name': '', 'last_name': ''},
        )

        self.assertEqual(response.status_code, 200, getattr(response, 'url', ''))
        self.assertContains(response, 'último superusuario activo')
        self.superuser.refresh_from_db()
        self.assertTrue(self.superuser.is_active)

    def test_user_cannot_deactivate_their_own_account(self):
        self.client.force_login(self.staff)
        response = self.client.post(
            reverse('admin_user_edit', args=[self.staff.pk]),
            {'first_name': '', 'last_name': ''},
        )

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'No puedes desactivar tu propia cuenta')
        self.staff.refresh_from_db()
        self.assertTrue(self.staff.is_active)

    def test_regular_staff_cannot_change_another_admins_active_state(self):
        other_staff = create_verified_user(
            username='otherstaff@example.com',
            email='otherstaff@example.com',
            password=self.password,
            is_staff=True,
        )
        self.client.force_login(self.staff)
        response = self.client.post(
            reverse('admin_user_edit', args=[other_staff.pk]),
            {'first_name': '', 'last_name': ''},
        )

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'Solo un superusuario puede cambiar')
        other_staff.refresh_from_db()
        self.assertTrue(other_staff.is_active)

    def test_only_superusers_can_grant_or_revoke_admin_access(self):
        url = reverse('admin_toggle_administrator', args=[self.user.pk])
        self.client.force_login(self.staff)
        response = self.client.post(url, {'action': 'grant'})
        self.assertEqual(response.status_code, 403)
        self.user.refresh_from_db()
        self.assertFalse(self.user.is_staff)

        self.client.force_login(self.superuser)
        response = self.client.post(url, {'action': 'grant'})
        self.assertRedirects(response, reverse('admin_administrators'))
        self.user.refresh_from_db()
        self.assertTrue(self.user.is_staff)

        response = self.client.post(
            reverse('admin_toggle_administrator', args=[self.user.pk]),
            {'action': 'revoke'},
        )
        self.assertRedirects(response, reverse('admin_administrators'))
        self.user.refresh_from_db()
        self.assertFalse(self.user.is_staff)

    def test_administrator_list_offers_eligible_users_to_superusers(self):
        self.client.force_login(self.superuser)

        response = self.client.get(reverse('admin_administrators'))

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, self.user.username)
        self.assertContains(response, 'Conceder acceso')

    def test_superuser_cannot_grant_access_to_inactive_or_unverified_users(self):
        inactive_user = User.objects.create_user(
            username='inactivecandidate@example.com',
            email='inactivecandidate@example.com',
            password=self.password,
            is_active=False,
        )
        inactive_user.email_verification.email_verified = True
        inactive_user.email_verification.save(update_fields=['email_verified'])
        unverified_user = User.objects.create_user(
            username='unverifiedcandidate@example.com',
            email='unverifiedcandidate@example.com',
            password=self.password,
        )
        self.client.force_login(self.superuser)

        for candidate in (inactive_user, unverified_user):
            with self.subTest(candidate=candidate.username):
                response = self.client.post(
                    reverse('admin_toggle_administrator', args=[candidate.pk]),
                    {'action': 'grant'},
                )
                self.assertRedirects(response, reverse('admin_administrators'))
                candidate.refresh_from_db()
                self.assertFalse(candidate.is_staff)

    def test_regular_staff_cannot_elevate_their_own_privileges(self):
        self.client.force_login(self.staff)
        response = self.client.post(
            reverse('admin_toggle_administrator', args=[self.staff.pk]),
            {'action': 'grant'},
        )

        self.assertEqual(response.status_code, 403)
        self.staff.refresh_from_db()
        self.assertFalse(self.staff.is_superuser)

    def test_superuser_cannot_change_own_admin_privileges(self):
        self.client.force_login(self.superuser)
        response = self.client.post(
            reverse(
                'admin_toggle_administrator',
                args=[self.superuser.pk],
            ),
            {'action': 'revoke'},
        )

        self.assertRedirects(response, reverse('admin_administrators'))
        self.superuser.refresh_from_db()
        self.assertTrue(self.superuser.is_staff)
        self.assertTrue(self.superuser.is_superuser)

    def test_admin_privilege_changes_require_csrf(self):
        csrf_client = Client(enforce_csrf_checks=True)
        csrf_client.force_login(self.superuser)
        url = reverse('admin_toggle_administrator', args=[self.user.pk])

        response = csrf_client.post(url, {'action': 'grant'})

        self.assertEqual(response.status_code, 403)
        self.user.refresh_from_db()
        self.assertFalse(self.user.is_staff)


class AdminPanelManagedModelTests(TransactionTestCase):
    password = 'Pachangon-Test-Password-84!'
    unmanaged_models = (Campo, Reserva, Partido)

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        with connection.schema_editor() as schema_editor:
            for model in cls.unmanaged_models:
                schema_editor.create_model(model)

    @classmethod
    def tearDownClass(cls):
        with connection.schema_editor() as schema_editor:
            for model in reversed(cls.unmanaged_models):
                schema_editor.delete_model(model)
        super().tearDownClass()

    def setUp(self):
        self.staff = create_verified_user(
            username='fieldstaff@example.com',
            email='fieldstaff@example.com',
            password=self.password,
            is_staff=True,
        )
        self.user = create_verified_user(
            username='creator@example.com',
            email='creator@example.com',
            password=self.password,
        )
        self.client.force_login(self.staff)

    def test_dashboard_uses_real_counts_for_unmanaged_models(self):
        field_count = Campo.objects.count()
        match_count = Partido.objects.count()
        field = Campo.objects.create(
            nombre='Cancha real',
            direccion='Calle 1',
            precio_hora='25.00',
        )
        reservation = Reserva.objects.create(
            usuario_id=self.user.pk,
            campo=field,
            fecha_inicio=timezone.now(),
            fecha_fin=timezone.now() + timedelta(hours=1),
            estado='confirmada',
        )
        Partido.objects.create(
            reserva=reservation,
            creador_id=self.user.pk,
            max_jugadores=10,
            descripcion='Partido de prueba',
        )

        response = self.client.get(reverse('admin_dashboard'))

        self.assertEqual(response.status_code, 200)
        stats = {stat['label']: stat['value'] for stat in response.context['stats']}
        self.assertEqual(stats['Usuarios registrados'], 2)
        self.assertEqual(stats['Campos'], field_count + 1)
        self.assertEqual(stats['Partidos'], match_count + 1)

    def test_field_create_and_update_are_non_destructive(self):
        field_count = Campo.objects.count()
        create_response = self.client.post(
            reverse('admin_field_create'),
            {
                'nombre': 'Campo nuevo',
                'direccion': 'Avenida 2',
                'precio_hora': '30.50',
            },
        )
        self.assertRedirects(create_response, reverse('admin_fields'))
        field = Campo.objects.get(nombre='Campo nuevo')

        update_response = self.client.post(
            reverse('admin_field_edit', args=[field.pk]),
            {
                'nombre': 'Campo actualizado',
                'direccion': 'Avenida 3',
                'precio_hora': '31.00',
            },
        )
        self.assertRedirects(update_response, reverse('admin_fields'))
        field.refresh_from_db()
        self.assertEqual(field.nombre, 'Campo actualizado')
        self.assertEqual(Campo.objects.count(), field_count + 1)

    def test_match_create_and_update_use_existing_reservation_and_user(self):
        match_count = Partido.objects.count()
        field = Campo.objects.create(
            nombre='Campo de partido',
            direccion='Calle 2',
            precio_hora='20.00',
        )
        reservation = Reserva.objects.create(
            usuario_id=self.user.pk,
            campo=field,
            fecha_inicio=timezone.now(),
            fecha_fin=timezone.now() + timedelta(hours=1),
            estado='confirmada',
        )

        create_response = self.client.post(
            reverse('admin_match_create'),
            {
                'reserva': reservation.pk,
                'creador_id': self.user.pk,
                'max_jugadores': 12,
                'descripcion': 'Partido nuevo',
            },
        )
        self.assertRedirects(create_response, reverse('admin_matches'))
        match = Partido.objects.get(reserva=reservation)

        update_response = self.client.post(
            reverse('admin_match_edit', args=[match.pk]),
            {
                'reserva': reservation.pk,
                'creador_id': self.user.pk,
                'max_jugadores': 14,
                'descripcion': 'Partido actualizado',
            },
        )
        self.assertRedirects(update_response, reverse('admin_matches'))
        match.refresh_from_db()
        self.assertEqual(match.max_jugadores, 14)
        self.assertEqual(match.descripcion, 'Partido actualizado')
        self.assertEqual(Partido.objects.count(), match_count + 1)

    def test_match_rejects_creator_ids_without_a_user(self):
        field = Campo.objects.create(
            nombre='Campo inválido',
            direccion='Calle 3',
            precio_hora='20.00',
        )
        reservation = Reserva.objects.create(
            usuario_id=self.user.pk,
            campo=field,
            fecha_inicio=timezone.now(),
            fecha_fin=timezone.now() + timedelta(hours=1),
            estado='confirmada',
        )

        response = self.client.post(
            reverse('admin_match_create'),
            {
                'reserva': reservation.pk,
                'creador_id': 999999,
                'max_jugadores': 12,
                'descripcion': 'Partido inválido',
            },
        )

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'ID de un usuario existente')
        self.assertFalse(Partido.objects.filter(reserva=reservation).exists())
