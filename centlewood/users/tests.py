from django.core import mail
from django.test import SimpleTestCase, TestCase, override_settings
from django.contrib.auth import get_user_model
from django.urls import reverse


@override_settings(EMAIL_BACKEND='django.core.mail.backends.locmem.EmailBackend')
class PasswordResetTests(TestCase):
	def test_reset_request_sends_email_and_shows_confirmation(self):
		user = get_user_model().objects.create_user(
			username='password-reset-member',
			email='password-reset@example.com',
			password='test-password-123',
		)

		response = self.client.post(
			reverse('account_reset_password'),
			{'email': user.email},
		)

		self.assertRedirects(response, reverse('account_reset_password_done'))
		self.assertEqual(len(mail.outbox), 1)
		self.assertIn('/accounts/password/reset/key/', mail.outbox[0].body)


class UserPageRedirectTests(SimpleTestCase):
	@override_settings(FRONTEND_BASE_URL='')
	def test_login_and_signup_redirect_to_localized_next_pages(self):
		login_response = self.client.get('/fr/users/login/')
		signup_response = self.client.get('/fr/users/signup/')
		register_response = self.client.get('/fr/users/register/')

		self.assertEqual(login_response.status_code, 302)
		self.assertEqual(login_response['Location'], '/fr/login/')
		self.assertEqual(signup_response.status_code, 302)
		self.assertEqual(signup_response['Location'], '/fr/register/')
		self.assertEqual(register_response['Location'], '/fr/register/')

	@override_settings(FRONTEND_BASE_URL='')
	def test_profile_actions_redirect_to_next_and_preserve_query(self):
		response = self.client.get('/fr/users/profile/edit/', {'next': '/fr/films/'})

		self.assertEqual(response.status_code, 302)
		self.assertEqual(
			response['Location'],
			'/fr/profile/edit/?next=%2Ffr%2Ffilms%2F',
		)


class AdminDashboardTests(TestCase):
	def test_admin_dashboard_redirects_superuser_to_django_admin(self):
		admin_user = get_user_model().objects.create_superuser(
			username='centlewood-dashboard-admin',
			email='dashboard-admin@example.com',
			password='test-password-123',
		)
		self.client.force_login(admin_user)

		response = self.client.get(reverse('users:admin_dashboard'))

		self.assertRedirects(response, reverse('admin:index'), fetch_redirect_response=False)

	def test_admin_dashboard_rejects_non_superuser_staff(self):
		staff_user = get_user_model().objects.create_user(
			username='centlewood-dashboard-staff',
			email='dashboard-staff@example.com',
			password='test-password-123',
			is_staff=True,
		)
		self.client.force_login(staff_user)

		response = self.client.get(reverse('users:admin_dashboard'))

		self.assertEqual(response.status_code, 302)
		self.assertIn('/users/login/', response['Location'])

	def test_admin_index_renders_streaming_dashboard(self):
		admin_user = get_user_model().objects.create_superuser(
			username='centlewood-admin',
			email='admin@example.com',
			password='test-password-123',
		)
		self.client.force_login(admin_user)

		response = self.client.get('/admin/')

		self.assertEqual(response.status_code, 200)
		self.assertContains(response, 'Site d’administration')
		self.assertContains(response, 'cw-dashboard-search')
		self.assertContains(response, 'Actions récentes')
		self.assertContains(response, 'Films &amp; Trailers')
		self.assertContains(response, 'href="/fr/dashboard/" title="Voir le site"')

	def test_staff_user_is_redirected_from_admin_with_access_denied_message(self):
		staff_user = get_user_model().objects.create_user(
			username='centlewood-staff',
			email='staff@example.com',
			password='test-password-123',
			is_staff=True,
		)
		self.client.force_login(staff_user)

		response = self.client.get('/admin/')

		self.assertRedirects(response, '/fr/users/login/', fetch_redirect_response=False)
		login_response = self.client.get(response['Location'])
		messages = list(login_response.context['messages'])
		self.assertEqual(
			str(messages[0]),
			"Accès refusé. Vous n'avez pas les autorisations nécessaires pour accéder à cet espace.",
		)

	def test_regular_user_is_redirected_from_admin_with_access_denied_message(self):
		regular_user = get_user_model().objects.create_user(
			username='centlewood-member',
			email='member@example.com',
			password='test-password-123',
		)
		self.client.force_login(regular_user)

		response = self.client.get('/admin/')

		self.assertRedirects(response, '/fr/users/login/', fetch_redirect_response=False)
		login_response = self.client.get(response['Location'])
		messages = list(login_response.context['messages'])
		self.assertEqual(
			str(messages[0]),
			"Accès refusé. Vous n'avez pas les autorisations nécessaires pour accéder à cet espace.",
		)

	def test_anonymous_user_can_reach_admin_login(self):
		response = self.client.get('/admin/')

		self.assertEqual(response.status_code, 302)
		self.assertTrue(response['Location'].startswith('/admin/login/'))
