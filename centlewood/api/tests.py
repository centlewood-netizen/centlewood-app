from io import BytesIO
import tempfile
from contextlib import nullcontext
from types import SimpleNamespace
from unittest.mock import ANY, Mock, patch

from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import SimpleTestCase, TestCase
from django.middleware.csrf import CsrfViewMiddleware
from django.urls import resolve, reverse
from django.test import RequestFactory, override_settings
from django.utils import timezone
from PIL import Image
from rest_framework.test import APIRequestFactory, force_authenticate

from django.contrib.auth import get_user_model

from centlewood.actualite.models import Like, Post
from centlewood.films.models import Film, FilmPart, Trailer
from centlewood.series.models import Episode, Saison, Serie
from centlewood.tendances.models import Tendance, TendanceEpisode
from centlewood.api.filters import SerieFilter
from .serializers import (
    ContinueWatchingSerializer,
    EpisodeSerializer,
    FilmSerializer,
    SerieSerializer,
    TendanceEpisodeSerializer,
    TrailerSerializer,
    UserProfileSerializer,
    UsernameOrEmailTokenObtainPairSerializer,
)
from .views import (
    AdminDashboardView,
    AdminModelCollectionView,
    AdminModelDetailView,
    AdminTrendsDashboardView,
    AdminUserDetailView,
    AdminUserListView,
    ContinueWatchingView,
    EpisodeCommentListCreateView,
    PlaybackHeartbeatView,
    SeriesListMembershipView,
    SeriesPlaybackIdentityView,
)


class UserProfileSerializerTests(SimpleTestCase):
    def test_profile_exposes_superuser_status_as_read_only(self):
        user = SimpleNamespace(
            username='centlewood-admin',
            email='admin@example.com',
            first_name='Admin',
            last_name='User',
            date_joined=timezone.now(),
            profile_picture=None,
            is_superuser=True,
        )

        serializer = UserProfileSerializer(user)

        self.assertTrue(serializer.data['is_superuser'])
        self.assertTrue(serializer.fields['is_superuser'].read_only)


class AdminDashboardApiTests(SimpleTestCase):
    def setUp(self):
        self.factory = APIRequestFactory()
        self.view = AdminDashboardView.as_view()

    def request_as(self, user):
        request = self.factory.get('/api/admin/dashboard/')
        force_authenticate(request, user=user)
        return self.view(request)

    def test_dashboard_denies_authenticated_non_superuser(self):
        user = SimpleNamespace(pk=2, is_authenticated=True, is_superuser=False)

        response = self.request_as(user)

        self.assertEqual(response.status_code, 403)

    def test_dashboard_returns_summary_to_superuser(self):
        user = SimpleNamespace(pk=1, is_authenticated=True, is_superuser=True)
        with (
            patch('centlewood.api.views.Film.objects.count', return_value=3),
            patch('centlewood.api.views.Serie.objects.count', return_value=2),
            patch('centlewood.api.views.Post.objects.count', return_value=1),
            patch('centlewood.api.views.django_admin.site.get_app_list', return_value=[]),
            patch('centlewood.api.views.LogEntry.objects.filter') as log_entries,
        ):
            log_entries.return_value.select_related.return_value.__getitem__.return_value = []
            response = self.request_as(user)

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data['films_count'], 3)
        self.assertEqual(response.data['series_count'], 2)
        self.assertEqual(response.data['posts_count'], 1)
        self.assertEqual(response.data['apps'], [])
        self.assertEqual(response.data['recent_actions'], [])

    def test_dashboard_includes_admin_models_and_recent_actions(self):
        user = SimpleNamespace(pk=1, is_authenticated=True, is_superuser=True)
        admin_apps = [{
            'name': 'Films',
            'app_label': 'films',
            'models': [{
                'name': 'Film',
                'model': Film,
            }],
        }]
        entry = SimpleNamespace(
            action_time='2026-03-10T12:00:00Z',
            object_repr='Example film',
            is_addition=lambda: True,
            is_deletion=lambda: False,
            content_type_id=1,
            content_type=SimpleNamespace(app_label='films', model='film'),
            object_id='42',
        )
        with (
            patch('centlewood.api.views.Film.objects.count', return_value=3),
            patch('centlewood.api.views.Serie.objects.count', return_value=2),
            patch('centlewood.api.views.Post.objects.count', return_value=1),
            patch('centlewood.api.views.django_admin.site.get_app_list', return_value=admin_apps),
            patch('centlewood.api.views.LogEntry.objects.filter') as log_entries,
        ):
            log_entries.return_value.select_related.return_value.__getitem__.return_value = [entry]
            response = self.request_as(user)

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data['apps'], [{
            'name': 'Films',
            'app_label': 'films',
            'model_count': 1,
            'models': [{
                'name': 'Film',
                'app_label': 'films',
                'model_name': 'film',
            }],
        }])
        self.assertEqual(response.data['recent_actions'][0]['action'], 'added')
        self.assertEqual(response.data['recent_actions'][0]['app_label'], 'films')
        self.assertEqual(response.data['recent_actions'][0]['model_name'], 'film')
        self.assertEqual(response.data['recent_actions'][0]['object_id'], '42')


    def test_token_login_accepts_email_when_auth_backend_needs_username(self):
        user = SimpleNamespace(is_active=True)
        candidate = SimpleNamespace(get_username=lambda: 'centlewood-user')
        refresh = SimpleNamespace(access_token='access-token')

        with (
            patch('centlewood.api.serializers.authenticate', side_effect=[None, user]) as authenticate,
            patch('centlewood.api.serializers.get_user_model') as get_user_model,
            patch.object(
                UsernameOrEmailTokenObtainPairSerializer,
                'get_token',
                return_value=refresh,
            ),
        ):
            objects = SimpleNamespace(filter=Mock())
            objects.filter.return_value.first.return_value = candidate
            get_user_model.return_value = SimpleNamespace(objects=objects)
            serializer = UsernameOrEmailTokenObtainPairSerializer(data={
                'username': 'person@example.com',
                'password': 'password',
            })

            self.assertTrue(serializer.is_valid(), serializer.errors)

        self.assertEqual(serializer.validated_data['access'], 'access-token')
        self.assertEqual(authenticate.call_args_list[1].kwargs['username'], 'centlewood-user')


class AdminModelApiTests(SimpleTestCase):
    def setUp(self):
        self.factory = APIRequestFactory()
        self.view = AdminModelCollectionView.as_view()

    def test_model_api_denies_authenticated_non_superuser(self):
        request = self.factory.get('/api/admin/models/films/film/')
        force_authenticate(
            request,
            user=SimpleNamespace(pk=2, is_authenticated=True, is_superuser=False),
        )

        response = self.view(request, app_label='films', model_name='film')

        self.assertEqual(response.status_code, 403)

    def test_model_api_rejects_unregistered_models(self):
        request = self.factory.get('/api/admin/models/films/not_registered/')
        force_authenticate(
            request,
            user=SimpleNamespace(pk=1, is_authenticated=True, is_superuser=True),
        )

        response = self.view(request, app_label='films', model_name='not_registered')

        self.assertEqual(response.status_code, 404)


class AdminModelCrudApiTests(TestCase):
    def setUp(self):
        self.factory = APIRequestFactory()
        self.user = get_user_model().objects.create_superuser(
            username='admin-api-test',
            email='admin-api-test@example.com',
            password='test-password',
        )
        self.post = Post.objects.create(
            content='API admin test post',
            author=self.user,
        )

    def call_view(self, view_class, method, data=None, pk=None, query_string=''):
        collection_path = '/api/admin/models/actualite/like/'
        path = (
            f'{collection_path}{pk}/'
            if pk is not None
            else f'{collection_path}{query_string}'
        )
        request_format = 'multipart' if method in {'post', 'patch'} else 'json'
        request = getattr(self.factory, method)(
            path,
            data=data or {},
            format=request_format,
        )
        force_authenticate(request, user=self.user)
        view = view_class.as_view()
        if pk is None:
            return view(request, app_label='actualite', model_name='like')
        return view(request, app_label='actualite', model_name='like', pk=str(pk))

    def call_model_view(
        self,
        view_class,
        method,
        app_label,
        model_name,
        data=None,
        query_string='',
    ):
        path = f'/api/admin/models/{app_label}/{model_name}/{query_string}'
        request_format = 'multipart' if method in {'post', 'patch'} else 'json'
        request = getattr(self.factory, method)(
            path,
            data=data or {},
            format=request_format,
        )
        force_authenticate(request, user=self.user)
        return view_class.as_view()(
            request,
            app_label=app_label,
            model_name=model_name,
        )

    def test_like_admin_add_form_returns_model_fields(self):
        response = self.call_view(
            AdminModelCollectionView,
            'get',
            query_string='?form=add',
        )

        self.assertEqual(response.status_code, 200)
        fields = {field['name']: field for field in response.data['fields']}
        self.assertEqual(fields['post']['type'], 'select')
        self.assertEqual(fields['user']['type'], 'select')
        self.assertEqual(fields['created_at']['type'], 'split-datetime')
        self.assertRegex(fields['created_at']['initial'], r'^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}$')
        self.assertIn('emoji', fields)
        self.assertEqual(response.data['inlines'], [])

    def test_comment_form_preserves_translation_fields_and_admin_fieldsets(self):
        response = self.call_model_view(
            AdminModelCollectionView,
            'get',
            'actualite',
            'comment',
            query_string='?form=add',
        )

        self.assertEqual(response.status_code, 200)
        fields = {field['name'] for field in response.data['fields']}
        self.assertTrue({'content_fr', 'content_en'}.issubset(fields))
        fieldset_names = {
            name for fieldset in response.data['fieldsets'] for name in fieldset['fields']
        }
        self.assertTrue({'content_fr', 'content_en'}.issubset(fieldset_names))

    def test_film_admin_schema_preserves_inline_fields_and_add_exclusions(self):
        response = self.call_model_view(
            AdminModelCollectionView,
            'get',
            'films',
            'film',
            query_string='?form=add',
        )

        self.assertEqual(response.status_code, 200)
        fields = {field['name'] for field in response.data['fields']}
        self.assertNotIn('video_file', fields)
        self.assertNotIn('synopsis', fields)
        inlines = {inline['prefix']: inline for inline in response.data['inlines']}
        self.assertEqual(set(inlines), {'trailers', 'parties'})
        part_fields = {
            field['name']
            for form in inlines['parties']['forms']
            for field in form['fields']
        }
        self.assertNotIn('titre', part_fields)

    def test_film_admin_saves_inline_objects_through_model_admin(self):
        schema = self.call_model_view(
            AdminModelCollectionView,
            'get',
            'films',
            'film',
            query_string='?form=add',
        ).data
        inline_by_prefix = {
            inline['prefix']: inline for inline in schema['inlines']
        }
        poster_bytes = BytesIO()
        Image.new('RGB', (1, 1)).save(poster_bytes, format='PNG')
        data = {
            'titre': 'Inline API film',
            'description': 'Description',
            'poster': SimpleUploadedFile(
                'poster.png',
                poster_bytes.getvalue(),
                content_type='image/png',
            ),
            'date_sortie': '2025-01-01',
            'realisateur': 'Director',
            'acteurs': 'Actor',
            'type_film': 'film',
            'categorie': 'tous',
            'est_nouveau': 'true',
            'est_publie': 'true',
            'rating': '0',
        }
        for prefix, inline in inline_by_prefix.items():
            data.update({
                f'{prefix}-TOTAL_FORMS': str(inline['total_forms']),
                f'{prefix}-INITIAL_FORMS': str(inline['initial_forms']),
                f'{prefix}-MIN_NUM_FORMS': str(inline['min_num']),
                f'{prefix}-MAX_NUM_FORMS': str(inline['max_num']),
            })
        data.update({
            'trailers-0-titre': 'API trailer',
            'trailers-0-video_file': SimpleUploadedFile(
                'trailer.mp4',
                b'test video',
                content_type='video/mp4',
            ),
            'trailers-0-est_officiel': 'true',
            'parties-0-ordre': '1',
            'parties-0-est_publie': 'true',
        })

        with tempfile.TemporaryDirectory() as media_root, override_settings(MEDIA_ROOT=media_root):
            response = self.call_model_view(
                AdminModelCollectionView,
                'post',
                'films',
                'film',
                data=data,
            )

        self.assertEqual(response.status_code, 201, response.data)
        film = Film.objects.get(pk=response.data['id'])
        self.assertTrue(Trailer.objects.filter(film=film, titre='API trailer').exists())
        self.assertFalse(FilmPart.objects.filter(film=film).exists())

    def test_tendance_admin_saves_repeated_episode_fields(self):
        poster_bytes = BytesIO()
        Image.new('RGB', (1, 1)).save(poster_bytes, format='PNG')
        schema = self.call_model_view(
            AdminModelCollectionView,
            'get',
            'tendances',
            'tendance',
            query_string='?form=add',
        ).data
        inline = schema['inlines'][0]
        data = {
            'titre': 'API tendency',
            'description': 'Description',
            'poster': SimpleUploadedFile(
                'tendance.png',
                poster_bytes.getvalue(),
                content_type='image/png',
            ),
            'type_tendance': 'serie',
            'categorie': 'tous',
            'episode_titre': 'Episode one',
            'episode_video_file': SimpleUploadedFile(
                'episode-one.mp4',
                b'episode one',
                content_type='video/mp4',
            ),
            'episode_0_titre': 'Episode two',
            'episode_0_video_file': SimpleUploadedFile(
                'episode-two.mp4',
                b'episode two',
                content_type='video/mp4',
            ),
            f"{inline['prefix']}-TOTAL_FORMS": str(inline['total_forms']),
            f"{inline['prefix']}-INITIAL_FORMS": str(inline['initial_forms']),
            f"{inline['prefix']}-MIN_NUM_FORMS": str(inline['min_num']),
            f"{inline['prefix']}-MAX_NUM_FORMS": str(inline['max_num']),
        }

        with tempfile.TemporaryDirectory() as media_root, override_settings(MEDIA_ROOT=media_root):
            response = self.call_model_view(
                AdminModelCollectionView,
                'post',
                'tendances',
                'tendance',
                data=data,
            )

        self.assertEqual(response.status_code, 201, response.data)
        episodes = list(
            TendanceEpisode.objects.filter(saison__tendance_id=response.data['id'])
            .order_by('numero')
            .values_list('titre', flat=True)
        )
        self.assertEqual(episodes, ['Episode one', 'Episode two'])

    def test_episode_admin_preserves_changeform_initials_and_redirect(self):
        serie = Serie.objects.create(
            titre='Mini-series API',
            description='Description',
            createur=self.user,
            type_serie='mini_serie',
        )
        saison = Saison.objects.create(serie=serie, numero=1)
        add_schema = self.call_model_view(
            AdminModelCollectionView,
            'get',
            'series',
            'episode',
            query_string=f'?form=add&saison={saison.pk}',
        ).data
        add_fields = {field['name']: field for field in add_schema['fields']}
        self.assertEqual(str(add_fields['saison']['initial']), str(saison.pk))
        self.assertTrue(add_fields['saison']['disabled'])
        self.assertEqual(add_fields['numero']['initial'], 1)

        episode = Episode.objects.create(
            saison=saison,
            numero=1,
            titre='Original episode',
            video_file='series/episodes/original.mp4',
        )
        request = self.factory.patch(
            f'/api/admin/models/series/episode/{episode.pk}/',
            data={
                'saison': str(saison.pk),
                'numero': '1',
                'titre': 'Updated episode',
                'description': 'Updated description',
                'statut': 'brouillon',
                'date_programmation': '',
                'date_sortie_0': '',
                'date_sortie_1': '',
            },
            format='multipart',
        )
        force_authenticate(request, user=self.user)
        response = AdminModelDetailView.as_view()(
            request,
            app_label='series',
            model_name='episode',
            pk=str(episode.pk),
        )

        self.assertEqual(response.status_code, 200, response.data)
        self.assertEqual(
            response.data['redirect_url'],
            f'/admin/series/serie/{serie.pk}/change/',
        )
        self.assertEqual(Episode.objects.get(pk=episode.pk).titre, 'Updated episode')

    def test_like_admin_supports_create_update_and_delete(self):
        create_response = self.call_view(
            AdminModelCollectionView,
            'post',
            data={
                'post': self.post.pk,
                'user': self.user.pk,
                'emoji': '🔥',
                'created_at': timezone.localtime().strftime('%Y-%m-%dT%H:%M'),
            },
        )

        self.assertEqual(create_response.status_code, 201, create_response.data)
        like_id = create_response.data['id']
        self.assertTrue(Like.objects.filter(pk=like_id, emoji='🔥').exists())

        update_response = self.call_view(
            AdminModelDetailView,
            'patch',
            pk=like_id,
            data={
                'post': self.post.pk,
                'user': self.user.pk,
                'emoji': '❤️',
                'created_at': timezone.localtime().strftime('%Y-%m-%dT%H:%M'),
            },
        )

        self.assertEqual(update_response.status_code, 200)
        self.assertEqual(Like.objects.get(pk=like_id).emoji, '❤️')

        delete_response = self.call_view(
            AdminModelDetailView,
            'delete',
            pk=like_id,
        )

        self.assertEqual(delete_response.status_code, 204)
        self.assertFalse(Like.objects.filter(pk=like_id).exists())


class DevelopmentCsrfOriginTests(SimpleTestCase):
    @override_settings(CSRF_TRUSTED_ORIGINS=['http://192.168.1.144:3000'])
    def test_frontend_lan_origin_is_trusted(self):
        request = RequestFactory().post(
            '/api/auth/token/',
            HTTP_ORIGIN='http://192.168.1.144:3000',
        )

        self.assertTrue(CsrfViewMiddleware(lambda request: None)._origin_verified(request))

    @override_settings(CSRF_TRUSTED_ORIGINS=['http://192.168.1.144:3000'])
    def test_other_frontend_origin_is_not_trusted(self):
        request = RequestFactory().post(
            '/api/auth/token/',
            HTTP_ORIGIN='http://untrusted.example:3000',
        )

        self.assertFalse(CsrfViewMiddleware(lambda request: None)._origin_verified(request))


class AdminManagementApiPermissionTests(SimpleTestCase):
    def test_user_management_requires_superuser(self):
        user = SimpleNamespace(pk=2, is_authenticated=True, is_superuser=False)
        list_url = reverse('api-admin-users')
        detail_url = reverse('api-admin-user-detail', kwargs={'pk': 42})

        list_request = APIRequestFactory().get(list_url)
        detail_request = APIRequestFactory().get(detail_url)
        force_authenticate(list_request, user=user)
        force_authenticate(detail_request, user=user)

        self.assertEqual(AdminUserListView.as_view()(list_request).status_code, 403)
        self.assertEqual(
            AdminUserDetailView.as_view()(detail_request, pk=42).status_code,
            403,
        )

    def test_trends_dashboard_requires_superuser(self):
        user = SimpleNamespace(pk=2, is_authenticated=True, is_superuser=False)
        url = reverse('api-admin-trends')
        request = APIRequestFactory().get(url)
        force_authenticate(request, user=user)

        response = AdminTrendsDashboardView.as_view()(request)

        self.assertEqual(response.status_code, 403)


class EpisodeCommentApiTests(SimpleTestCase):
    def test_anonymous_user_cannot_create_episode_comment(self):
        url = reverse('api-series-episode-comments', kwargs={'episode_id': 42})
        self.assertEqual(url, '/api/series/episodes/42/comments/')
        request = APIRequestFactory().post(
            url,
            {'content': 'Bel épisode'},
            format='json',
        )

        response = resolve(url).func(request, episode_id=42)

        self.assertEqual(response.status_code, 401)


class UserRegistrationApiTests(SimpleTestCase):
    def test_registration_requires_terms_acceptance(self):
        request = APIRequestFactory().post(
            reverse('api-register'),
            {
                'username': 'new-member',
                'email': 'new-member@example.com',
                'password': 'StrongPassword!123',
                'password_confirm': 'StrongPassword!123',
                'accept_terms': False,
            },
            format='json',
        )
        objects = Mock()
        objects.filter.return_value.exists.return_value = False

        with patch(
            'centlewood.api.serializers.get_user_model',
            return_value=SimpleNamespace(objects=objects),
        ):
            response = resolve(reverse('api-register')).func(request)

        self.assertEqual(response.status_code, 400)
        self.assertIn('accept_terms', response.data)


class SeriesListMembershipApiTests(SimpleTestCase):
    def setUp(self):
        self.factory = APIRequestFactory()
        self.user = SimpleNamespace(pk=7, is_authenticated=True)
        self.serie = SimpleNamespace(pk=12)

    def request_as_user(self, method, data=None):
        url = reverse('api-series-my-list', kwargs={'pk': self.serie.pk})
        request = getattr(self.factory, method)(url, data or {}, format='json')
        force_authenticate(request, user=self.user)
        return request

    def test_anonymous_user_cannot_check_series_list(self):
        url = reverse('api-series-my-list', kwargs={'pk': self.serie.pk})
        response = SeriesListMembershipView.as_view()(self.factory.get(url), pk=self.serie.pk)

        self.assertEqual(response.status_code, 401)

    def test_get_reports_series_membership(self):
        request = self.request_as_user('get')
        with (
            patch.object(SeriesListMembershipView, 'get_serie', return_value=self.serie),
            patch('centlewood.api.views.UserList.objects.filter') as filter_items,
        ):
            filter_items.return_value.exists.return_value = True
            response = SeriesListMembershipView.as_view()(request, pk=self.serie.pk)

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data, {'in_list': True})

    def test_post_toggles_series_membership(self):
        request = self.request_as_user('post')
        with (
            patch.object(SeriesListMembershipView, 'get_serie', return_value=self.serie),
            patch('centlewood.api.views.UserList.objects.filter') as filter_items,
            patch('centlewood.api.views.UserList.objects.create') as create_item,
            patch('centlewood.api.views.transaction.atomic', return_value=nullcontext()),
        ):
            filter_items.return_value.first.return_value = None
            response = SeriesListMembershipView.as_view()(request, pk=self.serie.pk)

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data, {'in_list': True})
        create_item.assert_called_once_with(utilisateur=self.user, serie=self.serie)


class SeriesPlaybackApiTests(SimpleTestCase):
    def test_playback_identity_route_returns_a_signed_identity(self):
        url = reverse('api-series-playback-token', kwargs={'episode_id': 23})
        request = APIRequestFactory().post(url, {}, format='json')
        force_authenticate(
            request,
            user=SimpleNamespace(pk=7, is_authenticated=True),
        )
        episode = SimpleNamespace(pk=23)
        identity = {'session_id': 'session-id', 'token': 'signed-token'}

        with (
            patch('centlewood.api.views.get_object_or_404', return_value=episode),
            patch('centlewood.api.views.create_playback_token', return_value=identity) as create_token,
        ):
            response = SeriesPlaybackIdentityView.as_view()(request, episode_id=23)

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data, identity)
        create_token.assert_called_once_with(ANY, 'series', 23)

    def test_anonymous_user_cannot_create_a_playback_identity(self):
        response = SeriesPlaybackIdentityView.as_view()(
            APIRequestFactory().post('/api/series/episodes/23/playback-token/', {}, format='json'),
            episode_id=23,
        )

        self.assertEqual(response.status_code, 401)

    def test_heartbeat_rejects_non_object_json(self):
        request = APIRequestFactory().post(
            '/api/analytics/playback/heartbeat/',
            [],
            format='json',
        )
        force_authenticate(
            request,
            user=SimpleNamespace(pk=7, is_authenticated=True),
        )

        response = PlaybackHeartbeatView.as_view()(request)

        self.assertEqual(response.status_code, 400)
        self.assertEqual(response.data['ok'], False)

    def test_anonymous_user_cannot_send_a_playback_heartbeat(self):
        request = APIRequestFactory().post(
            '/api/analytics/playback/heartbeat/',
            {'session_id': 'session-id'},
            format='json',
        )

        response = PlaybackHeartbeatView.as_view()(request)

        self.assertEqual(response.status_code, 401)


class PublicCatalogMediaSerializerTests(SimpleTestCase):
    def setUp(self):
        self.video_file = SimpleNamespace(url='/media/films/example.mp4')

    def test_film_serializer_hides_media_url_but_keeps_public_availability(self):
        serializer = FilmSerializer(context={
            'request': SimpleNamespace(user=SimpleNamespace(is_authenticated=False)),
        })
        film = SimpleNamespace(video_file=self.video_file)

        self.assertIsNone(serializer.get_video_url(film))
        self.assertIsNone(serializer.get_hls_url(film))
        self.assertTrue(serializer.get_has_video(film))

    def test_authenticated_film_serializer_returns_media_url(self):
        serializer = FilmSerializer(context={
            'request': SimpleNamespace(user=SimpleNamespace(is_authenticated=True)),
        })
        film = SimpleNamespace(video_file=self.video_file)

        self.assertEqual(serializer.get_video_url(film), '/media/films/example.mp4')

    def test_episode_serializer_hides_video_urls_for_public_catalog(self):
        serializer = EpisodeSerializer(context={
            'request': SimpleNamespace(user=SimpleNamespace(is_authenticated=False)),
        })
        episode = SimpleNamespace(video_url='', video_file=self.video_file)

        self.assertIsNone(serializer.get_video_url(episode))
        self.assertTrue(serializer.get_has_video(episode))

    def test_series_trailer_url_is_hidden_for_public_catalog(self):
        serializer = SerieSerializer(context={
            'request': SimpleNamespace(user=SimpleNamespace(is_authenticated=False)),
        })
        serie = SimpleNamespace(
            trailer_url='https://media.example/series/trailer.mp4',
            trailer_video=None,
        )

        self.assertIsNone(serializer.get_video_url(serie))
        self.assertTrue(serializer.get_has_video(serie))

    def test_trend_episode_url_is_hidden_for_public_catalog(self):
        serializer = TendanceEpisodeSerializer(context={
            'request': SimpleNamespace(user=SimpleNamespace(is_authenticated=False)),
        })
        episode = SimpleNamespace(video_file=self.video_file)

        self.assertIsNone(serializer.get_video_url(episode))
        self.assertTrue(serializer.get_has_video(episode))

    def test_trailer_serializer_hides_video_urls_for_public_catalog(self):
        serializer = TrailerSerializer(context={
            'request': SimpleNamespace(user=SimpleNamespace(is_authenticated=False)),
        })
        trailer = SimpleNamespace(video_file=self.video_file)

        self.assertIsNone(serializer.get_video_url(trailer))
        self.assertIsNone(serializer.get_hls_url(trailer))
        self.assertTrue(serializer.get_has_video(trailer))


class ContinueWatchingApiTests(SimpleTestCase):
    def setUp(self):
        self.factory = APIRequestFactory()
        self.view = ContinueWatchingView.as_view()

    def test_anonymous_user_cannot_read_continue_watching(self):
        request = self.factory.get('/api/profile/continue-watching/')

        response = self.view(request)

        self.assertEqual(response.status_code, 401)

    def test_authenticated_user_receives_an_array(self):
        request = self.factory.get('/api/profile/continue-watching/')
        force_authenticate(
            request,
            user=SimpleNamespace(pk=7, is_authenticated=True),
        )
        with patch.object(ContinueWatchingView, 'get_queryset', return_value=[]):
            response = self.view(request)

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data, [])

    def test_progress_percentage_is_clamped_to_one_hundred(self):
        serializer = ContinueWatchingSerializer()
        playback = SimpleNamespace(position=120, duree_totale=100)

        self.assertEqual(serializer.get_progress_percent(playback), 100)

    def test_zero_duration_has_zero_progress(self):
        serializer = ContinueWatchingSerializer()
        playback = SimpleNamespace(position=30, duree_totale=0)

        self.assertEqual(serializer.get_progress_percent(playback), 0)


class NewsInteractionApiTests(SimpleTestCase):
    def setUp(self):
        self.factory = APIRequestFactory()

    def test_anonymous_user_cannot_react_to_news(self):
        url = reverse('api-news-react', kwargs={'post_id': 9})
        request = self.factory.post(url, {'emoji': '👍'}, format='json')

        response = resolve(url).func(request, post_id=9)

        self.assertEqual(response.status_code, 401)

    def test_anonymous_user_cannot_comment_on_news(self):
        url = reverse('api-news-comment-create', kwargs={'post_id': 9})
        request = self.factory.post(url, {'content': 'Great post'}, format='json')

        response = resolve(url).func(request, post_id=9)

        self.assertEqual(response.status_code, 401)

    def test_reaction_rejects_unsupported_emoji(self):
        url = reverse('api-news-react', kwargs={'post_id': 9})
        request = self.factory.post(url, {'emoji': '🦄'}, format='json')
        force_authenticate(
            request,
            user=SimpleNamespace(pk=2, is_authenticated=True),
        )

        response = resolve(url).func(request, post_id=9)

        self.assertEqual(response.status_code, 400)


class SerieFilterTests(SimpleTestCase):
    def test_genre_filter_accepts_emoji(self):
        genre = SimpleNamespace(
            pk=7,
            nom='Action',
            icone='💥',
            get_nom_display=lambda: '💥 Action',
        )
        queryset = Mock()
        queryset.filter.return_value.distinct.return_value = 'filtered-series'

        with patch('centlewood.api.filters.Genre.objects.all', return_value=[genre]):
            serie_filter = SerieFilter(queryset=Mock())
            result = serie_filter.filter_genre(queryset, 'genre', '💥')

        self.assertEqual(result, 'filtered-series')
        queryset.filter.assert_called_once_with(genres__in=[7])

    def test_type_filter_accepts_supported_series_type(self):
        serie_filter = SerieFilter(
            data={'type_serie': 'mini_serie'},
            queryset=Mock(),
        )

        self.assertTrue(serie_filter.is_valid(), serie_filter.errors)
