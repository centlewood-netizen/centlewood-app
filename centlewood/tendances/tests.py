from io import BytesIO

from django.contrib import admin
from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import RequestFactory, TestCase
from django.urls import reverse
from PIL import Image

from .admin import (
	TendanceAdmin,
	TendanceEpisodeInline,
	TendanceSaisonAdmin,
	TendanceTrailerAdmin,
	TendanceTrailerInline,
)
from .models import Tendance, TendanceEpisode, TendanceSaison, TendanceTrailer


class SingleLanguageSeasonEpisodeAdminTests(TestCase):
	def setUp(self):
		self.user = get_user_model().objects.create_superuser(
			username='tendances-admin',
			email='tendances-admin@example.com',
			password='test-password-123',
		)
		self.tendance = Tendance.objects.create(
			titre='Tendance',
			description='Description tendance',
			poster='tendances/posters/tendance.jpg',
			createur=self.user,
		)
		self.request = RequestFactory().get('/admin/')
		self.request.user = self.user

	def test_season_and_episode_admin_save_single_base_language_values(self):
		season_admin = TendanceSaisonAdmin(TendanceSaison, admin.site)
		season_form_class = season_admin.get_form(self.request)
		season_form = season_form_class(data={
			'tendance': self.tendance.pk,
			'numero': 1,
			'titre': 'Titre de la saison',
			'description': 'Description de la saison',
			'date_sortie': '',
			'poster': '',
		})

		self.assertFalse(any(
			name.endswith(('_fr', '_en', '_sw', '_rn'))
			for name in season_form.fields
		))
		self.assertTrue(season_form.is_valid(), season_form.errors)
		season = season_form.save()
		self.assertEqual(season.titre, 'Titre de la saison')
		self.assertEqual(season.description, 'Description de la saison')

		episode_form_class = TendanceEpisodeInline(
			TendanceSaison,
			admin.site,
		).get_formset(self.request).form
		episode_form = episode_form_class(
			data={
				'numero': 1,
				'titre': "Titre de l'épisode",
			},
			files={
				'video_file': SimpleUploadedFile(
					'episode.mp4',
					b'video content',
					content_type='video/mp4',
				),
			},
			instance=TendanceEpisode(saison=season),
		)

		self.assertNotIn('duree', episode_form.fields)
		self.assertNotIn('vues', episode_form.fields)
		self.assertFalse(any(
			name.endswith(('_fr', '_en', '_sw', '_rn'))
			for name in episode_form.fields
		))
		self.assertTrue(episode_form.is_valid(), episode_form.errors)
		episode = episode_form.save()
		self.assertEqual(episode.titre, "Titre de l'épisode")
		self.assertEqual(episode.duree, 60)
		self.assertEqual(episode.vues, 0)

	def test_tendance_and_trailer_forms_use_single_language_fields(self):
		tendance_admin = TendanceAdmin(Tendance, admin.site)
		trailer_admin = TendanceTrailerAdmin(TendanceTrailer, admin.site)
		popup_request = RequestFactory().get(
			'/admin/tendances/tendance/add/',
			{'_to_field': 'id', '_popup': '1'},
		)
		popup_request.user = self.user

		tendance_fields = tendance_admin.get_form(self.request).base_fields
		self.assertIn('titre', tendance_fields)
		self.assertIn('description', tendance_fields)
		self.assertFalse(any(
			name.endswith(('_fr', '_en', '_sw', '_rn'))
			for name in tendance_fields
		))

		popup_fields = tendance_admin.get_form(popup_request).base_fields
		self.assertEqual(set(popup_fields), {'titre', 'poster'})

		trailer_fields = trailer_admin.get_form(self.request).base_fields
		self.assertIn('titre', trailer_fields)
		self.assertIn('poster', trailer_fields)
		self.assertNotIn('duree', trailer_fields)
		self.assertFalse(any(
			name.endswith(('_fr', '_en', '_sw', '_rn'))
			for name in trailer_fields
		))
		trailer_inline_fields = TendanceTrailerInline(
			Tendance,
			admin.site,
		).get_formset(self.request).form.base_fields
		self.assertIn('titre', trailer_inline_fields)
		self.assertIn('poster', trailer_inline_fields)
		self.assertNotIn('duree', trailer_inline_fields)
		self.assertFalse(any(
			name.endswith(('_fr', '_en', '_sw', '_rn'))
			for name in trailer_inline_fields
		))

	def test_tendance_category_form_offers_all_film_genres(self):
		form = TendanceAdmin(Tendance, admin.site).get_form(self.request)()
		category_field = form.fields['categorie']

		self.assertEqual(
			list(category_field.choices),
			[
				('', '---------'),
				('tous', '🎬 Tous'),
				('action', '💥 Action'),
				('comedie', '😂 Comédie'),
				('drame', '🎭 Drame'),
				('science_fiction', '🚀 Science-fiction'),
				('horreur', '👻 Horreur'),
				('romance', '💖 Romance'),
				('thriller', '🕵️ Thriller'),
			],
		)
		self.assertEqual(category_field.initial, 'tous')

	def test_trailer_admin_saves_single_base_title(self):
		form_class = TendanceTrailerAdmin(
			TendanceTrailer,
			admin.site,
		).get_form(self.request)
		form = form_class(
			data={
				'tendance': self.tendance.pk,
				'titre': 'Trailer unique',
				'est_principal': '',
			},
			files={
				'video_file': SimpleUploadedFile(
					'trailer.mp4',
					b'trailer content',
					content_type='video/mp4',
				),
				'poster': self.create_poster_upload(),
			},
		)

		self.assertTrue(form.is_valid(), form.errors)
		trailer = form.save()
		self.assertEqual(trailer.titre, 'Trailer unique')
		self.assertTrue(trailer.poster.name.endswith('.jpg'))

	def create_poster_upload(self):
		poster_data = BytesIO()
		Image.new('RGB', (1, 1)).save(poster_data, format='JPEG')
		return SimpleUploadedFile(
			'poster.jpg',
			poster_data.getvalue(),
			content_type='image/jpeg',
		)

	def test_tendance_video_trailer_is_listed_with_poster(self):
		trailer = TendanceTrailer.objects.create(
			tendance=self.tendance,
			titre='Trailer tendance',
			video_file='tendances/trailers/trailer.mp4',
			poster='tendances/trailers/posters/trailer.jpg',
		)

		response = self.client.get(reverse('trailers'))

		self.assertEqual(response.status_code, 200)
		self.assertContains(response, trailer.titre)
		self.assertContains(response, trailer.poster.url)
		self.assertContains(response, trailer.video_file.url)
		self.assertContains(response, 'data-trailer-type="tendance_trailer"')

	def test_dashboard_play_button_receives_episode_video_url(self):
		season = TendanceSaison.objects.create(
			tendance=self.tendance,
			numero=1,
			titre='Saison 1',
		)
		episode = TendanceEpisode.objects.create(
			saison=season,
			numero=1,
			titre='Épisode de lecture',
			video_file='tendances/episodes/dashboard.mp4',
		)
		self.client.force_login(self.user)

		response = self.client.get(reverse('tendances:dashboard'))

		self.assertEqual(response.status_code, 200)
		self.assertContains(response, f'data-video-url="{episode.video_file.url}"')

	def test_tendance_watch_groups_all_published_seasons_and_orders_next_episode(self):
		self.tendance.statut = 'publie'
		self.tendance.save(update_fields=['statut'])
		season_one = TendanceSaison.objects.create(
			tendance=self.tendance,
			numero=1,
			titre='Saison 1',
		)
		season_two = TendanceSaison.objects.create(
			tendance=self.tendance,
			numero=2,
			titre='Saison 2',
		)
		first = TendanceEpisode.objects.create(
			saison=season_one,
			numero=1,
			titre='Épisode 1',
			video_file='tendances/episodes/season-1-episode-1.mp4',
			statut='publie',
		)
		second = TendanceEpisode.objects.create(
			saison=season_one,
			numero=2,
			titre='Épisode 2',
			video_file='tendances/episodes/season-1-episode-2.mp4',
			statut='publie',
		)
		third = TendanceEpisode.objects.create(
			saison=season_two,
			numero=1,
			titre='Épisode 3',
			video_file='tendances/episodes/season-2-episode-1.mp4',
			statut='publie',
		)

		response = self.client.get(
			reverse('tendances:tendance_watch_first', args=[self.tendance.slug])
		)

		self.assertEqual(response.status_code, 200)
		self.assertEqual(response.context['current_episode'], first)
		self.assertEqual(response.context['next_episode'], second)
		self.assertEqual(
			[
				(group['season'].numero, [ep.pk for ep in group['episodes']])
				for group in response.context['season_groups']
			],
			[(1, [first.pk, second.pk]), (2, [third.pk])],
		)

	def test_tendance_popup_only_requests_name_and_poster(self):
		self.client.force_login(self.user)
		popup_url = reverse('admin:tendances_tendance_add')
		popup_query = {'_to_field': 'id', '_popup': '1'}
		response = self.client.get(popup_url, popup_query)

		self.assertEqual(response.status_code, 200)
		self.assertContains(response, 'name="titre"')
		self.assertContains(response, 'name="poster"')
		self.assertNotContains(response, 'name="description"')
		self.assertNotContains(response, 'name="slug"')
		self.assertNotContains(response, 'name="type_tendance"')
		self.assertNotContains(response, 'name="tendencasions-0-numero"')

		poster_data = BytesIO()
		Image.new('RGB', (1, 1)).save(poster_data, format='JPEG')
		response = self.client.post(
			f'{popup_url}?_to_field=id&_popup=1',
			{
				'titre': 'Tendance popup',
				'poster': SimpleUploadedFile(
					'poster.jpg',
					poster_data.getvalue(),
					content_type='image/jpeg',
				),
			},
		)

		self.assertIn(response.status_code, (200, 302))
		self.assertEqual(
			Tendance.objects.filter(titre='Tendance popup').count(),
			1,
			getattr(response.context.get('adminform'), 'form', None).errors
			if response.context and response.context.get('adminform')
			else response.content.decode(),
		)
		created = Tendance.objects.get(titre='Tendance popup')
		self.assertEqual(created.slug, 'tendance-popup')
		self.assertEqual(created.createur, self.user)

	def test_tendance_add_hides_slug_and_synopsis_and_generates_slug(self):
		self.client.force_login(self.user)
		add_url = reverse('admin:tendances_tendance_add')
		response = self.client.get(add_url)

		self.assertEqual(response.status_code, 200)
		self.assertNotContains(response, 'name="slug"')
		self.assertNotContains(response, 'name="synopsis"')
		self.assertNotContains(response, 'Synopsis / Aperçu')

		form_data = {
			'titre': 'Nouvelle tendance',
			'description': 'Description de la tendance',
			'type_tendance': 'serie',
			'categorie': '',
			'banniere': '',
			'poster': self.create_poster_upload(),
		}
		for inline_formset in response.context['inline_admin_formsets']:
			prefix = inline_formset.formset.prefix
			form_data.update({
				f'{prefix}-TOTAL_FORMS': '0',
				f'{prefix}-INITIAL_FORMS': '0',
				f'{prefix}-MIN_NUM_FORMS': '0',
				f'{prefix}-MAX_NUM_FORMS': '1000',
			})
		response = self.client.post(add_url, form_data)

		self.assertEqual(
			response.status_code,
			302,
			getattr(response.context.get('adminform'), 'form', None).errors
			if response.context and response.context.get('adminform')
			else response.content.decode(),
		)
		created = Tendance.objects.get(titre='Nouvelle tendance')
		self.assertEqual(created.slug, 'nouvelle-tendance')
		self.assertEqual(created.synopsis, '')

	def test_tendance_add_creates_episode_in_automatic_first_season(self):
		self.client.force_login(self.user)
		add_url = reverse('admin:tendances_tendance_add')
		response = self.client.get(add_url)

		self.assertContains(response, 'Ajouter l’épisode 1')
		self.assertContains(response, 'name="episode_titre"')
		self.assertContains(response, 'name="episode_video_file"')
		self.assertContains(response, 'class="default tendance-episode-submit"')
		self.assertContains(response, 'data-next-episode-number="2"')
		self.assertContains(response, 'js/tendances-admin.js')
		self.assertNotContains(response, 'Saisons de tendances')

		form_data = {
			'titre': 'Tendance avec épisode',
			'description': 'Description',
			'type_tendance': 'serie',
			'categorie': '',
			'banniere': '',
			'poster': self.create_poster_upload(),
			'episode_titre': 'Premier épisode',
			'episode_video_file': SimpleUploadedFile(
				'episode.mp4',
				b'video content',
				content_type='video/mp4',
			),
			'episode_0_titre': 'Deuxième épisode',
			'episode_0_video_file': SimpleUploadedFile(
				'episode-2.mp4',
				b'video content 2',
				content_type='video/mp4',
			),
			'episode_1_titre': 'Troisième épisode',
			'episode_1_video_file': SimpleUploadedFile(
				'episode-3.mp4',
				b'video content 3',
				content_type='video/mp4',
			),
		}
		for inline_formset in response.context['inline_admin_formsets']:
			prefix = inline_formset.formset.prefix
			form_data.update({
				f'{prefix}-TOTAL_FORMS': '0',
				f'{prefix}-INITIAL_FORMS': '0',
				f'{prefix}-MIN_NUM_FORMS': '0',
				f'{prefix}-MAX_NUM_FORMS': '1000',
			})

		response = self.client.post(add_url, form_data)

		self.assertEqual(response.status_code, 302)
		tendance = Tendance.objects.get(titre='Tendance avec épisode')
		season = tendance.saisons.get(numero=1)
		self.assertEqual(season.titre, 'Saison 1')
		self.assertEqual(
			list(season.episodes.order_by('numero').values_list('numero', flat=True)),
			[1, 2, 3],
		)
		self.assertEqual(
			list(season.episodes.order_by('numero').values_list('titre', flat=True)),
			['Premier épisode', 'Deuxième épisode', 'Troisième épisode'],
		)
		self.assertEqual(
			list(season.episodes.order_by('numero').values_list('statut', flat=True)),
			['publie', 'publie', 'publie'],
		)
		change_url = reverse('admin:tendances_tendance_change', args=(tendance.pk,))
		self.assertContains(
			self.client.get(change_url),
			'data-next-episode-number="5"',
		)