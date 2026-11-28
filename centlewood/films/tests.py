from io import BytesIO

from django.test import TestCase
from django.contrib import admin
from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import RequestFactory
from django.urls import reverse
from elasticsearch import ConnectionError as ElasticsearchConnectionError
from unittest.mock import patch
from PIL import Image

from .admin import FilmAdmin, FilmPartInline, TrailerAdmin, TrailerInline
from .models import Film, Trailer
from .documents import FilmDocument


class FilmAdminUrlTests(TestCase):
	def test_legacy_admin_url_redirects_to_admin_dashboard(self):
		response = self.client.get('/fr/films/admin/')

		self.assertEqual(response.status_code, 302)
		self.assertEqual(response['Location'], '/fr/users/admin/dashboard/')


class FilmAdminFormTests(TestCase):
	def setUp(self):
		self.user = get_user_model().objects.create_superuser(
			username='film-admin',
			email='film-admin@example.com',
			password='test-password-123',
		)

	def test_film_admin_has_single_title_description_director_and_cast(self):
		form = FilmAdmin(Film, admin.site).get_form(request=None)

		for field in ('titre', 'description', 'realisateur', 'acteurs'):
			self.assertIn(field, form.base_fields)

		self.assertNotIn('synopsis', form.base_fields)
		self.assertNotIn('video_file', form.base_fields)
		edit_form = FilmAdmin(Film, admin.site).get_form(
			request=RequestFactory().get('/admin/films/film/1/change/'),
			obj=Film(),
		)
		self.assertIn('video_file', edit_form.base_fields)

		for translated_field in (
			'titre_fr',
			'titre_en',
			'titre_sw',
			'titre_rn',
			'description_fr',
			'description_en',
			'description_sw',
			'description_rn',
			'synopsis_fr',
			'synopsis_en',
			'synopsis_sw',
			'synopsis_rn',
			'realisateur_fr',
			'realisateur_en',
			'realisateur_sw',
			'realisateur_rn',
			'acteurs_fr',
			'acteurs_en',
			'acteurs_sw',
			'acteurs_rn',
			'slug',
		):
			self.assertNotIn(translated_field, form.base_fields)

	def test_trailer_admin_uses_one_title_and_hides_duration(self):
		request = RequestFactory().get('/admin/films/trailer/add/')
		request.user = self.user
		form = TrailerAdmin(Trailer, admin.site).get_form(request=request)

		self.assertIn('titre', form.base_fields)
		self.assertNotIn('duree', form.base_fields)
		for translated_field in ('titre_fr', 'titre_en', 'titre_sw', 'titre_rn'):
			self.assertNotIn(translated_field, form.base_fields)

		self.assertEqual(
			TrailerInline.fields,
			('titre', 'video_file', 'est_officiel'),
		)

	def test_film_add_form_shows_one_trailer_title_without_duration(self):
		self.client.force_login(self.user)
		response = self.client.get('/admin/films/film/add/')

		self.assertEqual(response.status_code, 200)
		self.assertNotContains(response, 'name="video_file"')
		self.assertContains(response, 'name="trailers-0-titre"')
		self.assertContains(response, 'name="trailers-0-video_file"')
		self.assertNotContains(response, 'trailers-0-titre_fr')
		self.assertNotContains(response, 'trailers-0-titre_en')
		self.assertNotContains(response, 'name="trailers-0-duree"')

	def test_film_add_form_hides_part_title_but_keeps_it_for_editing(self):
		self.client.force_login(self.user)
		response = self.client.get('/admin/films/film/add/')

		self.assertEqual(response.status_code, 200)
		self.assertNotContains(response, 'name="parties-0-titre"')
		for language in ('fr', 'en', 'sw', 'rn'):
			self.assertNotContains(response, f'name="parties-0-titre_{language}"')

		inline = FilmPartInline(Film, admin.site)
		request = RequestFactory().get('/admin/films/film/add/')
		add_fields = [
			field
			for _, options in inline.get_fieldsets(request)
			for field in options['fields']
		]
		edit_fields = [
			field
			for _, options in inline.get_fieldsets(request, obj=Film())
			for field in options['fields']
		]
		self.assertNotIn('titre', add_fields)
		self.assertIn('titre', edit_fields)

	@patch('django_elasticsearch_dsl.registries.registry.update')
	def test_film_admin_saves_one_value_for_each_content_field(self, _index_film):
		self.client.force_login(self.user)
		image_data = BytesIO()
		Image.new('RGB', (1, 1)).save(image_data, format='PNG')
		response = self.client.post(
			'/admin/films/film/add/',
			{
				'titre': 'Film unique',
				'description': 'Une description unique',
				'poster': SimpleUploadedFile(
					'poster.png',
					image_data.getvalue(),
					content_type='image/png',
				),
				'date_sortie': '2026-01-01',
				'realisateur': 'Réalisateur unique',
				'acteurs': 'Acteur 1, Acteur 2',
				'type_film': 'film',
				'categorie': 'drame',
				'est_tendance': '',
				'est_nouveau': 'on',
				'est_publie': 'on',
				'rating': '0',
				'trailers-TOTAL_FORMS': '1',
				'trailers-INITIAL_FORMS': '0',
				'trailers-MIN_NUM_FORMS': '0',
				'trailers-MAX_NUM_FORMS': '1000',
				'trailers-0-titre': 'Bande-annonce',
				'trailers-0-video_file': SimpleUploadedFile(
					'trailer.mp4',
					b'trailer data',
					content_type='video/mp4',
				),
				'trailers-0-est_officiel': 'on',
				'parties-TOTAL_FORMS': '0',
				'parties-INITIAL_FORMS': '0',
				'parties-MIN_NUM_FORMS': '0',
				'parties-MAX_NUM_FORMS': '1000',
			},
		)

		self.assertEqual(response.status_code, 302)
		film = Film.objects.get(titre='Film unique')
		self.assertEqual(film.description, 'Une description unique')
		self.assertEqual(film.synopsis, '')
		self.assertEqual(film.realisateur, 'Réalisateur unique')
		self.assertEqual(film.acteurs, 'Acteur 1, Acteur 2')
		self.assertEqual(film.slug, 'film-unique')
		trailer = film.trailers.get()
		self.assertEqual(trailer.titre, 'Bande-annonce')
		self.assertEqual(trailer.duree, 0)

	def test_duplicate_film_titles_receive_unique_slugs(self):
		first_film = Film.objects.create(
			titre='Imbeba',
			description='Description 1',
			poster='films/posters/one.jpg',
			video_file='films/videos/one.mp4',
			date_sortie='2026-01-01',
			realisateur='Réalisateur',
			acteurs='Acteurs',
		)
		second_film = Film.objects.create(
			titre='Imbeba',
			description='Description 2',
			poster='films/posters/two.jpg',
			video_file='films/videos/two.mp4',
			date_sortie='2026-01-01',
			realisateur='Réalisateur',
			acteurs='Acteurs',
		)

		self.assertEqual(first_film.slug, 'imbeba')
		self.assertEqual(second_film.slug, 'imbeba-2')


class FilmSearchFallbackTests(TestCase):
	def setUp(self):
		self.film = Film.objects.create(
			titre='Imbeba',
			description='A published film',
			poster='films/posters/imbeba.jpg',
			video_file='films/videos/imbeba.mp4',
			date_sortie='2026-01-01',
			realisateur='Film director',
			acteurs='Film actor',
			est_publie=True,
		)
		Film.objects.create(
			titre='Hidden film',
			description='Not public',
			poster='films/posters/hidden.jpg',
			video_file='films/videos/hidden.mp4',
			date_sortie='2026-01-01',
			realisateur='Director',
			acteurs='Actor',
			est_publie=False,
		)

	@patch.object(
		FilmDocument,
		'search',
		side_effect=ElasticsearchConnectionError('Elasticsearch offline'),
	)
	def test_search_falls_back_to_published_database_films(self, _search):
		response = self.client.get(
			reverse('films:search_films_api'),
			{'q': 'imbeba'},
		)

		self.assertEqual(response.status_code, 200)
		self.assertEqual(
			response.json(),
			{
				'results': [
					{
						'slug': self.film.slug,
						'titre': self.film.titre,
						'description': self.film.description,
						'categorie': self.film.categorie,
					}
				]
			},
		)


class PublicFilmAccessTests(TestCase):
	def setUp(self):
		self.published_film = Film.objects.create(
			titre='Film public',
			description='Disponible sans abonnement',
			poster='films/posters/public.jpg',
			video_file='films/videos/public.mp4',
			date_sortie='2026-01-01',
			realisateur='Réalisateur',
			acteurs='Acteur',
			est_publie=True,
		)
		self.unpublished_film = Film.objects.create(
			titre='Film non publié',
			description='Ne doit pas être visible',
			poster='films/posters/hidden.jpg',
			video_file='films/videos/hidden.mp4',
			date_sortie='2026-01-01',
			realisateur='Réalisateur',
			acteurs='Acteur',
			est_publie=False,
		)

	def test_catalog_shows_only_published_films_without_subscription(self):
		response = self.client.get(reverse('films:films_list'))

		self.assertEqual(response.status_code, 200)
		self.assertContains(response, self.published_film.titre)
		self.assertNotContains(response, self.unpublished_film.titre)

	@patch(
		'centlewood.films.views.create_playback_token',
		return_value={'token': 'test-token', 'session_id': 'test-session'},
	)
	def test_anonymous_visitor_can_watch_published_film(self, _create_token):
		response = self.client.get(
			reverse('films:watch_film', args=[self.published_film.slug])
		)

		self.assertEqual(response.status_code, 200)
		self.assertContains(response, self.published_film.titre)

	def test_unpublished_film_cannot_be_watched(self):
		response = self.client.get(
			reverse('films:watch_film', args=[self.unpublished_film.slug])
		)

		self.assertEqual(response.status_code, 404)
