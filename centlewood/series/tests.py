from types import SimpleNamespace

from django.contrib import admin
from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import RequestFactory, SimpleTestCase, override_settings
from django.test import TestCase
from django.utils import timezone
from django.urls import reverse

from .admin import EpisodeAdmin, SaisonAdmin, SerieAdmin
from .models import Episode, Genre, Saison, Serie


class SeriesListRedirectTests(SimpleTestCase):
	@override_settings(FRONTEND_BASE_URL='')
	def test_legacy_catalog_url_redirects_to_react_and_preserves_query(self):
		response = self.client.get(
			'/fr/series/list/',
			{'q': 'science fiction', 'categorie': 'nouveau'},
			HTTP_HOST='localhost',
		)

		self.assertEqual(response.status_code, 302)
		self.assertEqual(
			response['Location'],
			'/fr/series/?q=science+fiction&categorie=nouveau',
		)

	@override_settings(FRONTEND_BASE_URL='http://127.0.0.1:3000')
	def test_legacy_catalog_redirect_uses_frontend_origin_when_configured(self):
		response = self.client.get('/fr/series/list/', HTTP_HOST='localhost')

		self.assertEqual(response.status_code, 302)
		self.assertEqual(response['Location'], 'http://127.0.0.1:3000/fr/series/')

	@override_settings(FRONTEND_BASE_URL='')
	def test_legacy_series_detail_and_player_urls_redirect_to_react(self):
		detail = self.client.get('/fr/series/17/', HTTP_HOST='localhost')
		player = self.client.get(
			'/fr/series/17/watch/',
			{'episode_id': '23'},
			HTTP_HOST='localhost',
		)

		self.assertEqual(detail.status_code, 302)
		self.assertEqual(detail['Location'], '/fr/series/17/')
		self.assertEqual(player.status_code, 302)
		self.assertEqual(
			player['Location'],
			'/fr/series/17/watch/?episode_id=23',
		)


class AdminSeriesAccessTests(TestCase):
	message = 'Accès interdit. Cet espace est réservé au superutilisateur.'

	def test_superuser_is_redirected_to_django_series_admin(self):
		superuser = get_user_model().objects.create_superuser(
			username='series-admin',
			email='series-admin@example.com',
			password='test-password-123',
		)
		self.client.force_login(superuser)

		response = self.client.get('/fr/series/admin/')

		self.assertRedirects(
			response,
			reverse('admin:series_serie_changelist'),
			fetch_redirect_response=False,
		)

	def test_regular_user_is_redirected_with_access_denied_message(self):
		user = get_user_model().objects.create_user(
			username='series-member',
			email='series-member@example.com',
			password='test-password-123',
		)
		self.client.force_login(user)

		response = self.client.get('/fr/series/admin/')

		self.assertRedirects(response, '/fr/users/login/', fetch_redirect_response=False)
		login_response = self.client.get(response['Location'])
		self.assertEqual(str(list(login_response.context['messages'])[0]), self.message)

	def test_anonymous_user_is_redirected_with_access_denied_message(self):
		response = self.client.get('/fr/series/admin/')

		self.assertRedirects(response, '/fr/users/login/', fetch_redirect_response=False)
		login_response = self.client.get(response['Location'])
		self.assertEqual(str(list(login_response.context['messages'])[0]), self.message)


class SerieModelTests(TestCase):
	def setUp(self):
		self.user = get_user_model().objects.create_superuser(
			username='series-model-admin',
			email='series-model-admin@example.com',
			password='test-password-123',
		)

	def test_publication_date_is_set_on_first_publish_and_remains_editable(self):
		serie = Serie.objects.create(
			titre='Test series',
			description='Test description',
			createur=self.user,
			statut='publie',
		)
		self.assertIsNotNone(serie.date_publication)

		manual_date = serie.date_publication.replace(year=2025)
		serie.date_publication = manual_date
		serie.save()
		serie.refresh_from_db()
		self.assertEqual(serie.date_publication, manual_date)

	def test_genre_choices_are_limited_to_the_seven_supported_genres(self):
		self.assertEqual(
			Genre.NOM_CHOICES,
			[
				('Action', '💥 Action'),
				('Comedy', '😂 Comédie'),
				('Drama', '🎭 Drame'),
				('Science fiction', '🚀 Science-fiction'),
				('Horreur', '👻 Horreur'),
				('Romance', '💖 Romance'),
				('Thriller', '🕵️ Thriller'),
			],
		)
		self.assertSetEqual(
			set(Genre.objects.values_list('nom', flat=True)),
			{
				'Action',
				'Comedy',
				'Drama',
				'Science fiction',
				'Horreur',
				'Romance',
				'Thriller',
			},
		)

	def test_series_genre_selector_only_offers_supported_genres(self):
		Genre.objects.get_or_create(nom='drama')
		admin_instance = SerieAdmin(Serie, admin.site)
		genre_field = Serie._meta.get_field('genres')
		form_field = admin_instance.formfield_for_manytomany(
			genre_field,
			request=None,
		)

		self.assertSetEqual(
			set(form_field.queryset.values_list('nom', flat=True)),
			{value for value, _ in Genre.NOM_CHOICES},
		)

	def test_creator_admin_field_only_offers_active_staff(self):
		active_staff = get_user_model().objects.create_user(
			username='active-staff',
			email='active-staff@example.com',
			password='test-password-123',
			is_staff=True,
		)
		get_user_model().objects.create_user(
			username='regular-user',
			email='regular-user@example.com',
			password='test-password-123',
		)
		inactive_staff = get_user_model().objects.create_user(
			username='inactive-staff',
			email='inactive-staff@example.com',
			password='test-password-123',
			is_staff=True,
			is_active=False,
		)

		admin_instance = SerieAdmin(Serie, admin.site)
		creator_field = Serie._meta.get_field('createur')
		form_field = admin_instance.formfield_for_foreignkey(creator_field, request=None)

		self.assertEqual(
			set(form_field.queryset.values_list('pk', flat=True)),
			{self.user.pk, active_staff.pk},
		)

	def test_series_admin_hides_season_inline_and_trending_flag(self):
		admin_instance = SerieAdmin(Serie, admin.site)
		request = RequestFactory().get('/admin/series/serie/add/')
		request.user = self.user

		self.assertEqual(admin_instance.get_inline_instances(request), [])
		self.assertNotIn(
			'est_tendance',
			admin_instance.get_form(request).base_fields,
		)
		self.assertNotIn('est_tendance', admin_instance.list_display)
		self.assertNotIn('est_tendance', admin_instance.list_filter)

	def test_series_form_has_no_season_inline(self):
		self.client.force_login(self.user)

		response = self.client.get(reverse('admin:series_serie_add'))

		self.assertEqual(response.status_code, 200)
		self.assertNotContains(response, 'Saisons')
		self.assertNotContains(response, 'Ajouter un objet Saison supplémentaire')

	def test_adding_a_series_admin_page_does_not_query_unsaved_series(self):
		self.client.force_login(self.user)

		response = self.client.get(reverse('admin:series_serie_add'))

		self.assertEqual(response.status_code, 200)

	def test_mini_series_creates_one_episode_season(self):
		serie = Serie.objects.create(
			titre='Mini test',
			description='Test description',
			createur=self.user,
			type_serie='mini_serie',
		)
		admin_instance = SerieAdmin(Serie, admin.site)
		request = RequestFactory().get('/admin/series/serie/add/')
		request.user = self.user
		form = SimpleNamespace(
			instance=serie,
			save_m2m=lambda: None,
			cleaned_data={},
		)

		admin_instance.save_related(request, form, [], change=False)
		seasons = Saison.objects.filter(serie=serie)

		self.assertEqual(seasons.count(), 1)
		self.assertEqual(seasons.get().numero, 1)

	def test_mini_series_inherits_publication_status_for_new_season(self):
		serie = Serie.objects.create(
			titre='Published mini test',
			description='Test description',
			createur=self.user,
			type_serie='mini_serie',
			statut='publie',
		)
		admin_instance = SerieAdmin(Serie, admin.site)
		request = RequestFactory().get('/admin/series/serie/add/')
		request.user = self.user
		form = SimpleNamespace(
			instance=serie,
			save_m2m=lambda: None,
			cleaned_data={},
		)

		admin_instance.save_related(request, form, [], change=False)

		season = Saison.objects.get(serie=serie)
		self.assertEqual(season.statut, 'publie')

	def test_season_release_date_defaults_to_series_publication_date(self):
		serie = Serie.objects.create(
			titre='Published test',
			description='Test description',
			createur=self.user,
			statut='publie',
		)
		saison = Saison.objects.create(serie=serie, numero=1)

		self.assertEqual(saison.date_sortie, serie.date_publication)

	def test_season_admin_offers_draft_published_and_scheduled_statuses(self):
		self.client.force_login(self.user)
		response = self.client.get(reverse('admin:series_saison_add'))

		self.assertEqual(response.status_code, 200)
		self.assertContains(response, 'name="statut"')
		self.assertContains(response, 'value="brouillon"')
		self.assertContains(response, 'value="publie"')
		self.assertContains(response, 'value="programme"')
		self.assertNotContains(response, 'name="episodes-0-duree"')
		self.assertNotContains(response, 'name="episodes-0-description"')
		self.assertNotContains(response, 'Durée en minutes')
		self.assertContains(response, 'name="date_programmation_0"')
		self.assertContains(response, 'name="date_programmation_1"')
		self.assertContains(response, 'name="date_sortie_0"')
		self.assertContains(response, 'name="date_sortie_1"')
		self.assertContains(response, 'DateTimeShortcuts.js')
		self.assertContains(response, 'class="form-row field-date_sortie"')
		self.assertContains(response, 'series/admin.js')
		self.assertEqual(
			Saison._meta.get_field('statut').choices,
			Saison.STATUT_CHOICES,
		)

	def test_scheduled_season_uses_its_publication_datetime_as_release_date(self):
		serie = Serie.objects.create(
			titre='Scheduled season series',
			description='Test description',
			createur=self.user,
		)
		scheduled_date = timezone.now()
		saison = Saison.objects.create(
			serie=serie,
			numero=1,
			statut='programme',
			date_programmation=scheduled_date,
		)

		self.assertEqual(saison.date_sortie, scheduled_date)

	def test_mini_series_admin_shows_seasons_and_episode_controls(self):
		serie = Serie.objects.create(
			titre='Mini test',
			description='Test description',
			createur=self.user,
			type_serie='mini_serie',
		)
		admin_instance = SerieAdmin(Serie, admin.site)
		request = RequestFactory().get('/admin/series/serie/1/change/')
		request.user = self.user

		admin_instance.save_related(
			request,
			SimpleNamespace(instance=serie, save_m2m=lambda: None, cleaned_data={}),
			[],
			change=False,
		)

		self.assertEqual(admin_instance.get_inline_instances(request, serie), [])
		self.assertIn(
			'mini_serie_episodes',
			[field for _, options in admin_instance.get_fieldsets(request, serie)
			 for field in options['fields']],
		)
		self.assertIn(
			'Aucun épisode ajouté',
			str(admin_instance.mini_serie_episodes(serie)),
		)
		self.client.force_login(self.user)
		response = self.client.get(
			reverse('admin:series_serie_change', args=(serie.pk,))
		)
		self.assertEqual(response.status_code, 200)
		self.assertContains(response, 'Ajouter l’épisode 2')
		self.assertContains(response, 'data-next-episode-number="2"')
		self.assertContains(response, 'class="default mini-series-episode-submit"')
		self.assertContains(
			response,
			'type="button" class="default mini-series-episode-submit" '
			'data-next-episode-number="2"',
		)
		self.assertContains(response, 'name="episode_video_file"')
		self.assertNotContains(response, 'name="episode_description"')
		self.assertContains(response, 'name="episode_date_sortie_0"')
		self.assertContains(response, 'name="episode_date_sortie_1"')
		self.assertNotContains(response, 'name="episode_video_url"')
		self.assertNotContains(response, 'name="episode_duree"')

	def test_mini_series_form_saves_episode_and_video(self):
		serie = Serie.objects.create(
			titre='Mini test',
			description='Test description',
			createur=self.user,
			type_serie='mini_serie',
		)
		admin_instance = SerieAdmin(Serie, admin.site)
		request = RequestFactory().get('/admin/series/serie/1/change/')
		request.user = self.user
		form = SimpleNamespace(
			instance=serie,
			save_m2m=lambda: None,
			cleaned_data={
				'episode_titre': 'Episode 1',
				'episode_video_file': 'series/episodes/episode-1.mp4',
				'episode_statut': 'brouillon',
				'episode_date_programmation': None,
			},
		)

		admin_instance.save_related(request, form, [], change=True)

		episode = Episode.objects.get(saison__serie=serie)
		self.assertEqual(episode.titre, 'Episode 1')
		self.assertEqual(episode.numero, 1)
		self.assertEqual(episode.description, '')
		self.assertEqual(episode.video_file.name, 'series/episodes/episode-1.mp4')
		self.assertEqual(episode.duree, 45)

	def test_mini_series_episode_number_increments_for_each_additional_episode(self):
		serie = Serie.objects.create(
			titre='Mini test',
			description='Test description',
			createur=self.user,
			type_serie='mini_serie',
		)
		admin_instance = SerieAdmin(Serie, admin.site)
		request = RequestFactory().get('/admin/series/serie/1/change/')
		request.user = self.user

		for episode_number in (1, 2):
			form = SimpleNamespace(
				instance=serie,
				save_m2m=lambda: None,
				cleaned_data={
					'episode_titre': f'Episode {episode_number}',
					'episode_video_file': f'series/episodes/{episode_number}.mp4',
					'episode_statut': 'brouillon',
					'episode_date_programmation': None,
				},
			)
			admin_instance.save_related(request, form, [], change=True)

		self.assertEqual(
			list(
				Episode.objects.filter(saison__serie=serie)
				.order_by('numero')
				.values_list('numero', flat=True)
			),
			[1, 2],
		)

	def test_admin_button_adds_successive_mini_series_episodes(self):
		serie = Serie.objects.create(
			titre='Mini test',
			description='Test description',
			createur=self.user,
			type_serie='mini_serie',
			poster='series/posters/test.jpg',
		)
		genre = Genre.objects.get(nom='Drama')
		self.client.force_login(self.user)
		change_url = reverse('admin:series_serie_change', args=(serie.pk,))

		response = self.client.post(
			change_url,
			{
				'titre': serie.titre,
				'description': serie.description,
				'trailer_url': '',
				'trailer_video': '',
				'poster': 'series/posters/test.jpg',
				'banniere': '',
				'genres': [genre.pk],
				'type_serie': 'mini_serie',
				'statut': 'brouillon',
				'date_programmation': '',
				'date_publication': '',
				'createur': self.user.pk,
				'episode_titre': 'Episode 1',
				'episode_statut': 'brouillon',
				'episode_date_programmation': '',
				'episode_video_file': SimpleUploadedFile(
					'episode-1.mp4',
					b'video bytes',
					content_type='video/mp4',
				),
				'episode_1_titre': 'Episode 2',
				'episode_1_statut': 'brouillon',
				'episode_1_date_programmation': '',
				'episode_1_video_file': SimpleUploadedFile(
					'episode-2.mp4',
					b'video bytes',
					content_type='video/mp4',
				),
				'_continue': 'Enregistrer',
			},
		)

		self.assertRedirects(response, change_url, fetch_redirect_response=False)
		self.assertEqual(
			list(
				Episode.objects.filter(saison__serie=serie)
				.order_by('numero')
				.values_list('numero', 'titre')
			),
			[(1, 'Episode 1'), (2, 'Episode 2')],
		)

	def test_mini_series_episode_add_form_starts_at_next_episode_number(self):
		serie = Serie.objects.create(
			titre='Mini test',
			description='Test description',
			createur=self.user,
			type_serie='mini_serie',
		)
		saison = Saison.objects.create(serie=serie, numero=1)
		Episode.objects.create(
			saison=saison,
			numero=1,
			titre='Episode 1',
			description='Test episode',
			duree=30,
			video_file='series/episodes/test.mp4',
		)
		request = RequestFactory().get(f'/admin/series/episode/add/?saison={saison.pk}')
		request.user = self.user
		admin_instance = EpisodeAdmin(Episode, admin.site)
		initial = admin_instance.get_changeform_initial_data(request)
		form = admin_instance.get_form(request)

		self.assertEqual(initial['saison'], saison.pk)
		self.assertEqual(initial['numero'], 2)
		self.assertTrue(form.base_fields['saison'].disabled)

	def test_episode_admin_form_hides_duration_and_video_url(self):
		self.client.force_login(self.user)
		response = self.client.get(reverse('admin:series_episode_add'))

		self.assertEqual(response.status_code, 200)
		self.assertNotContains(response, 'name="duree"')
		self.assertNotContains(response, 'name="video_url"')
		self.assertNotContains(response, 'name="description"')
		self.assertNotContains(response, 'Informations techniques')
		self.assertContains(response, 'name="video_file"')
		self.assertContains(response, 'name="date_sortie_0"')
		self.assertContains(response, 'name="date_sortie_1"')
		self.assertIn(
			'date_sortie',
			[
				field
				for _, options in EpisodeAdmin(Episode, admin.site).fieldsets
				for field in options['fields']
			],
		)
		admin_instance = EpisodeAdmin(Episode, admin.site)
		request = RequestFactory().get('/admin/series/episode/add/')
		add_fields = [
			field
			for _, options in admin_instance.get_fieldsets(request)
			for field in options['fields']
		]
		edit_fields = [
			field
			for _, options in admin_instance.get_fieldsets(request, obj=object())
			for field in options['fields']
		]
		self.assertNotIn('description', add_fields)
		self.assertIn('description', edit_fields)

	def test_new_season_number_defaults_to_the_next_number(self):
		serie = Serie.objects.create(
			titre='Series test',
			description='Test description',
			createur=self.user,
		)
		Saison.objects.create(serie=serie, numero=1)
		request = RequestFactory().get('/admin/series/serie/1/change/')
		request.user = self.user

		saison_admin = SaisonAdmin(Saison, admin.site)
		initial = saison_admin.get_changeform_initial_data(
			RequestFactory().get(f'/admin/series/saison/add/?serie={serie.pk}')
		)

		self.assertEqual(initial['numero'], 2)
