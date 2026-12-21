from io import BytesIO
import tempfile
from contextlib import nullcontext
from datetime import date, timedelta
from types import SimpleNamespace
from unittest.mock import ANY, Mock, patch

from django import forms
from django.contrib.admin.models import ADDITION, LogEntry
from django.contrib.contenttypes.models import ContentType
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import SimpleTestCase, TestCase
from django.middleware.csrf import CsrfViewMiddleware
from django.urls import resolve, reverse
from django.test import RequestFactory, override_settings
from django.utils import timezone
from PIL import Image
from rest_framework.test import APIClient, APIRequestFactory, force_authenticate

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group, Permission
from django.apps import apps
from django.db import connection

from abonnement.models import Profile, ProfileMediaState
from centlewood.actualite.models import (
    Comment as NewsComment,
    CommentLike as NewsCommentLike,
    Like as NewsLike,
    Post,
)
from centlewood.films.models import Film, FilmPart, Trailer
from centlewood.Maliste.models import PlaybackPosition, UserList
from centlewood.series.models import Episode, Saison, Serie
from centlewood.tendances.models import (
    Tendance,
    TendanceEpisode,
    TendanceLike,
    TendanceSaison,
)
from centlewood.api.filters import SerieFilter
from centlewood.analytics.services import create_playback_token, record_playback_heartbeat
from centlewood.team_management.constants import DEFAULT_CONTENT_GROUP_NAME
from centlewood.team_management.models import ContentOwnership
from .serializers import (
    ContinueWatchingSerializer,
    EpisodeSerializer,
    FilmDetailSerializer,
    FilmSerializer,
    SerieSerializer,
    TendanceDetailSerializer,
    TendanceEpisodeSerializer,
    TrailerSerializer,
    UserProfileSerializer,
    UserRegistrationSerializer,
    UsernameOrEmailTokenObtainPairSerializer,
)
from .views import (
    AdminDashboardView,
    AdminFilmTitleSuggestionsView,
    AdminGroupManagementView,
    AdminModelCollectionView,
    AdminModelDetailView,
    AdminTrendsDashboardView,
    AdminUserDetailView,
    AdminUserListView,
    ContinueWatchingView,
    EpisodeCommentListCreateView,
    FilmListMembershipView,
    GoogleSignupStartView,
    MyListView,
    NewsCommentCreateView,
    NewsCommentLikeView,
    NewsCommentListView,
    NewsReactionView,
    PlaybackHeartbeatView,
    PostListView,
    SeriesListMembershipView,
    SeriesPlaybackIdentityView,
    TendanceLikeView,
    _admin_owned_queryset,
    _admin_scope_form_fields,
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
            is_staff=False,
            is_superuser=True,
        )

        serializer = UserProfileSerializer(user)

        self.assertTrue(serializer.data['is_superuser'])
        self.assertTrue(serializer.fields['is_superuser'].read_only)
        self.assertFalse(serializer.data['is_staff'])
        self.assertTrue(serializer.fields['is_staff'].read_only)


class AdminContentOwnershipTests(TestCase):
    def setUp(self):
        User = get_user_model()
        self.owner = User.objects.create_user(
            username='content-owner',
            password='test-password-123',
            is_staff=True,
        )
        self.owned_film = Film.objects.create(
            titre='Owned film',
            description='',
            poster='',
            video_file='',
            date_sortie=timezone.localdate(),
            realisateur='',
            acteurs='',
        )
        self.other_film = Film.objects.create(
            titre='Other film',
            description='',
            poster='',
            video_file='',
            date_sortie=timezone.localdate(),
            realisateur='',
            acteurs='',
        )
        ContentOwnership.objects.create(
            owner=self.owner,
            content_type=ContentType.objects.get_for_model(Film),
            object_id=self.owned_film.pk,
        )

    def test_staff_can_only_list_own_content_and_its_children(self):
        owned_part = FilmPart.objects.create(
            film=self.owned_film,
            video_file='',
            ordre=1,
        )
        FilmPart.objects.create(
            film=self.other_film,
            video_file='',
            ordre=1,
        )

        self.assertEqual(
            list(_admin_owned_queryset(Film.objects.all(), self.owner)),
            [self.owned_film],
        )
        self.assertEqual(
            list(_admin_owned_queryset(FilmPart.objects.all(), self.owner)),
            [owned_part],
        )

    def test_related_content_choices_only_include_owned_films(self):
        class FilmChoiceForm(forms.Form):
            film = forms.ModelChoiceField(queryset=Film.objects.all())

        form = FilmChoiceForm()
        _admin_scope_form_fields(form, self.owner)

        self.assertEqual(
            list(form.fields['film'].queryset),
            [self.owned_film],
        )

    def test_group_members_only_see_the_films_they_own_in_the_admin_list(self):
        other_owner = get_user_model().objects.create_user(
            username='other-content-owner',
            password='test-password-123',
            is_staff=True,
        )
        group = Group.objects.create(name='Film publishing team')
        view_film = Permission.objects.get(
            content_type__app_label='films',
            codename='view_film',
        )
        group.permissions.add(view_film)
        group.user_set.add(self.owner, other_owner)
        ContentOwnership.objects.create(
            owner=other_owner,
            content_type=ContentType.objects.get_for_model(Film),
            object_id=self.other_film.pk,
        )

        for user, expected_title in (
            (self.owner, 'Owned film'),
            (other_owner, 'Other film'),
        ):
            with self.subTest(user=user.username):
                request = APIRequestFactory().get('/api/admin/models/films/film/')
                force_authenticate(request, user=user)
                response = AdminModelCollectionView.as_view()(
                    request,
                    app_label='films',
                    model_name='film',
                )

                self.assertEqual(response.status_code, 200)
                self.assertEqual(
                    [row['representation'] for row in response.data['rows']],
                    [expected_title],
                )

    def test_title_suggestions_only_include_films_owned_by_requesting_user(self):
        other_owner = get_user_model().objects.create_user(
            username='other-suggestion-owner',
            password='test-password-123',
            is_staff=True,
        )
        add_film = Permission.objects.get(
            content_type__app_label='films',
            codename='add_film',
        )
        self.owner.user_permissions.add(add_film)
        ContentOwnership.objects.create(
            owner=other_owner,
            content_type=ContentType.objects.get_for_model(Film),
            object_id=self.other_film.pk,
        )
        legacy_owned_film = Film.objects.create(
            titre='Legacy owned film',
            description='',
            poster='',
            video_file='',
            date_sortie=timezone.localdate(),
            realisateur='',
            acteurs='',
        )
        legacy_other_film = Film.objects.create(
            titre='Legacy other film',
            description='',
            poster='',
            video_file='',
            date_sortie=timezone.localdate(),
            realisateur='',
            acteurs='',
        )
        for owner, film in (
            (self.owner, legacy_owned_film),
            (other_owner, legacy_other_film),
        ):
            LogEntry.objects.create(
                user=owner,
                content_type=ContentType.objects.get_for_model(Film),
                object_id=str(film.pk),
                object_repr=film.titre,
                action_flag=ADDITION,
            )
        LogEntry.objects.create(
            user=self.owner,
            content_type=ContentType.objects.get_for_model(Film),
            object_id=str(self.other_film.pk),
            object_repr=self.other_film.titre,
            action_flag=ADDITION,
        )

        request = APIRequestFactory().get('/api/admin/film-title-suggestions/')
        force_authenticate(request, user=self.owner)
        response = AdminFilmTitleSuggestionsView.as_view()(request)

        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            response.data,
            {'titles': ['Legacy owned film', 'Owned film']},
        )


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

    def test_dashboard_allows_active_staff(self):
        user = SimpleNamespace(
            pk=2,
            is_authenticated=True,
            is_superuser=False,
            is_staff=True,
            is_active=True,
        )
        with (
            patch('centlewood.api.views.Film.objects.count', return_value=0),
            patch('centlewood.api.views.Serie.objects.count', return_value=0),
            patch('centlewood.api.views.Post.objects.count', return_value=0),
            patch('centlewood.api.views.django_admin.site.get_app_list', return_value=[]),
            patch('centlewood.api.views.LogEntry.objects.filter') as log_entries,
            patch('centlewood.api.views.GroupManagementGrant.objects.filter') as grants,
        ):
            log_entries.return_value.select_related.return_value.__getitem__.return_value = []
            grants.return_value.exists.return_value = False
            user.groups = SimpleNamespace(all=lambda: [])
            user.has_perm = lambda permission: False
            response = self.request_as(user)

        self.assertEqual(response.status_code, 200)
        self.assertFalse(response.data['is_superuser'])
        self.assertIsNone(response.data['films_count'])
        self.assertIsNone(response.data['series_count'])
        self.assertIsNone(response.data['posts_count'])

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
        self.assertTrue(response.data['is_superuser'])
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
                'perms': {
                    'add': True,
                    'change': False,
                    'view': True,
                },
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
                'can_add': True,
                'can_change': False,
                'can_view': True,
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

    def test_news_comments_and_likes_are_not_exposed_in_admin(self):
        user = SimpleNamespace(pk=1, is_authenticated=True, is_superuser=True)
        for model_name in ('comment', 'like'):
            with self.subTest(model=model_name):
                request = self.factory.get(f'/api/admin/models/actualite/{model_name}/')
                force_authenticate(request, user=user)
                response = self.view(
                    request,
                    app_label='actualite',
                    model_name=model_name,
                )
                self.assertEqual(response.status_code, 404)


class AdminModelCrudApiTests(TestCase):
    def setUp(self):
        self.factory = APIRequestFactory()
        self.user = get_user_model().objects.create_superuser(
            username='admin-api-test',
            email='admin-api-test@example.com',
            password='test-password',
        )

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
    def test_only_superuser_can_update_group_permissions(self):
        manager = SimpleNamespace(
            pk=12,
            is_authenticated=True,
            is_active=True,
            is_staff=True,
            is_superuser=False,
        )
        request = APIRequestFactory().patch(
            reverse('api-admin-group-management'),
            {'group_id': '1', 'permission_ids': []},
            format='json',
        )
        force_authenticate(request, user=manager)

        response = AdminGroupManagementView.as_view()(request)

        self.assertEqual(response.status_code, 403)

        remove_request = APIRequestFactory().patch(
            reverse('api-admin-group-management'),
            {'group_id': '1', 'remove_permission_ids': ['1', '2']},
            format='json',
        )
        force_authenticate(remove_request, user=manager)

        remove_response = AdminGroupManagementView.as_view()(remove_request)

        self.assertEqual(remove_response.status_code, 403)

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

    def test_user_management_rejects_superuser_member_tokens(self):
        user = SimpleNamespace(pk=2, is_authenticated=True, is_superuser=True)
        list_request = APIRequestFactory().get(reverse('api-admin-users'))
        detail_request = APIRequestFactory().get(
            reverse('api-admin-user-detail', kwargs={'pk': 42}),
        )
        force_authenticate(
            list_request,
            user=user,
            token={'account_type': 'member'},
        )
        force_authenticate(
            detail_request,
            user=user,
            token={'account_type': 'member'},
        )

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

    def test_member_profile_token_cannot_manage_admin_teams(self):
        user = SimpleNamespace(
            pk=7,
            is_authenticated=True,
            is_active=True,
            is_staff=True,
            is_superuser=False,
        )
        request = APIRequestFactory().get(reverse('api-admin-group-management'))
        force_authenticate(request, user=user, token={'account_type': 'member'})

        response = AdminGroupManagementView.as_view()(request)

        self.assertEqual(response.status_code, 403)


class AdminGroupManagementApiTests(TestCase):
    def setUp(self):
        self.factory = APIRequestFactory()
        self.superuser = get_user_model().objects.create_superuser(
            username='team-owner',
            email='team-owner@example.com',
            password='test-password-123',
        )
        self.member = get_user_model().objects.create_user(
            username='platform-helper',
            email='helper@example.com',
            password='test-password-123',
        )
        self.second_member = get_user_model().objects.create_user(
            username='platform-helper-two',
            email='helper-two@example.com',
            password='test-password-123',
        )

    def test_default_content_group_grants_add_and_view_without_edit_or_delete(self):
        group = Group.objects.get(name=DEFAULT_CONTENT_GROUP_NAME)
        actual = set(group.permissions.values_list(
            'content_type__app_label',
            'codename',
        ))
        expected_models = (
            ('films', 'film'),
            ('films', 'trailer'),
            ('films', 'filmpart'),
            ('series', 'serie'),
            ('series', 'saison'),
            ('series', 'episode'),
            ('tendances', 'tendance'),
            ('tendances', 'tendancesaison'),
            ('tendances', 'tendanceepisode'),
            ('tendances', 'tendancetrailer'),
            ('actualite', 'post'),
        )

        for app_label, model_name in expected_models:
            for action in ('add', 'view'):
                self.assertIn((app_label, f'{action}_{model_name}'), actual)
            for action in ('change', 'delete'):
                self.assertNotIn((app_label, f'{action}_{model_name}'), actual)

    def test_default_content_group_is_preselected_for_superuser(self):
        request = self.factory.get('/api/admin/group-management/')
        force_authenticate(request, user=self.superuser)

        response = AdminGroupManagementView.as_view()(request)

        default_group = Group.objects.get(name=DEFAULT_CONTENT_GROUP_NAME)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data['group_id'], str(default_group.pk))
        self.assertTrue(response.data['can_edit_permissions'])
        change_film_id = str(Permission.objects.get(
            content_type__app_label='films',
            codename='change_film',
        ).pk)
        self.assertIn(
            change_film_id,
            {permission['id'] for permission in response.data['permission_options']},
        )

    def test_superuser_can_add_and_remove_content_permissions_for_a_group(self):
        group = Group.objects.get(name=DEFAULT_CONTENT_GROUP_NAME)
        change_film = Permission.objects.get(
            content_type__app_label='films',
            codename='change_film',
        )
        view_group = Permission.objects.get(
            content_type__app_label='auth',
            codename='view_group',
        )
        group.permissions.add(view_group)
        url = '/api/admin/group-management/'

        add_request = self.factory.patch(
            url,
            {
                'group_id': str(group.pk),
                'permission_ids': [change_film.pk],
            },
            format='json',
        )
        force_authenticate(add_request, user=self.superuser)
        add_response = AdminGroupManagementView.as_view()(add_request)

        self.assertEqual(add_response.status_code, 200)
        self.assertTrue(group.permissions.filter(pk=change_film.pk).exists())
        self.assertTrue(group.permissions.filter(pk=view_group.pk).exists())
        self.assertFalse(group.permissions.filter(codename='add_post').exists())

        invalid_request = self.factory.patch(
            url,
            {
                'group_id': str(group.pk),
                'permission_ids': [view_group.pk],
            },
            format='json',
        )
        force_authenticate(invalid_request, user=self.superuser)
        invalid_response = AdminGroupManagementView.as_view()(invalid_request)
        self.assertEqual(invalid_response.status_code, 400)
        self.assertTrue(group.permissions.filter(pk=change_film.pk).exists())

        remove_request = self.factory.patch(
            url,
            {'group_id': str(group.pk), 'permission_ids': []},
            format='json',
        )
        force_authenticate(remove_request, user=self.superuser)
        remove_response = AdminGroupManagementView.as_view()(remove_request)

        self.assertEqual(remove_response.status_code, 200)
        self.assertFalse(group.permissions.filter(pk=change_film.pk).exists())
        self.assertTrue(group.permissions.filter(pk=view_group.pk).exists())

    def test_superuser_can_remove_selected_group_features_together(self):
        group = Group.objects.get(name=DEFAULT_CONTENT_GROUP_NAME)
        add_film = Permission.objects.get(
            content_type__app_label='films',
            codename='add_film',
        )
        add_trailer = Permission.objects.get(
            content_type__app_label='films',
            codename='add_trailer',
        )
        view_film = Permission.objects.get(
            content_type__app_label='films',
            codename='view_film',
        )
        request = self.factory.patch(
            '/api/admin/group-management/',
            {
                'group_id': str(group.pk),
                'remove_permission_ids': [
                    str(add_film.pk),
                    str(add_trailer.pk),
                ],
            },
            format='json',
        )
        force_authenticate(request, user=self.superuser)

        response = AdminGroupManagementView.as_view()(request)

        self.assertEqual(response.status_code, 200)
        self.assertFalse(group.permissions.filter(pk=add_film.pk).exists())
        self.assertFalse(group.permissions.filter(pk=add_trailer.pk).exists())
        self.assertTrue(group.permissions.filter(pk=view_film.pk).exists())

    def test_group_user_search_matches_one_character_prefixes(self):
        User = get_user_model()
        username_match = User.objects.create_user(
            username='zebra-helper',
            email='helper@example.net',
            password='test-password-123',
        )
        email_match = User.objects.create_user(
            username='email-helper',
            email='zebra@example.net',
            password='test-password-123',
        )
        User.objects.create_user(
            username='helper-zebra',
            email='nonmatch@example.net',
            password='test-password-123',
        )
        group = Group.objects.get(name=DEFAULT_CONTENT_GROUP_NAME)
        request = self.factory.get(
            '/api/admin/group-management/',
            {'group_id': str(group.pk), 'q': 'z'},
        )
        force_authenticate(request, user=self.superuser)

        response = AdminGroupManagementView.as_view()(request)

        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            {user['id'] for user in response.data['users']},
            {str(username_match.pk), str(email_match.pk)},
        )

    def test_group_form_lists_accounts_with_emails_and_assigns_members(self):
        url = '/api/admin/models/auth/group/'
        get_request = self.factory.get(url, {'form': 'add'})
        force_authenticate(get_request, user=self.superuser)

        schema_response = AdminModelCollectionView.as_view()(
            get_request,
            app_label='auth',
            model_name='group',
        )
        members_field = next(
            field for field in schema_response.data['fields']
            if field['name'] == 'members'
        )
        self.assertIn(
            {
                'value': str(self.member.pk),
                'label': 'platform-helper (helper@example.com)',
            },
            members_field['choices'],
        )
        self.assertIn(
            {
                'value': str(self.second_member.pk),
                'label': 'platform-helper-two (helper-two@example.com)',
            },
            members_field['choices'],
        )

        post_request = self.factory.post(
            url,
            {
                'name': 'Platform team',
                'members': [str(self.member.pk), str(self.second_member.pk)],
            },
            format='multipart',
        )
        force_authenticate(post_request, user=self.superuser)
        create_response = AdminModelCollectionView.as_view()(
            post_request,
            app_label='auth',
            model_name='group',
        )

        self.assertEqual(create_response.status_code, 201)
        group = Group.objects.get(name='Platform team')
        self.assertTrue(group.user_set.filter(pk=self.member.pk).exists())
        self.assertTrue(group.user_set.filter(pk=self.second_member.pk).exists())

    def test_staff_access_requires_model_permissions(self):
        staff_user = get_user_model().objects.create_user(
            username='limited-staff',
            email='limited-staff@example.com',
            password='test-password-123',
            is_staff=True,
        )
        staff_user.user_permissions.add(
            Permission.objects.get(
                content_type__app_label='auth',
                codename='view_group',
            )
        )

        request = self.factory.get('/api/admin/models/auth/group/')
        force_authenticate(request, user=staff_user)
        response = AdminModelCollectionView.as_view()(
            request,
            app_label='auth',
            model_name='group',
        )

        self.assertEqual(response.status_code, 200)

    def test_manager_can_only_add_members_to_their_authorized_group(self):
        from centlewood.team_management.models import GroupManagementGrant

        manager = get_user_model().objects.create_user(
            username='team-manager',
            email='manager@example.com',
            password='test-password-123',
            is_staff=True,
        )
        team = Group.objects.create(name='Managed content')
        other_team = Group.objects.create(name='Other content')
        team.user_set.add(manager)
        GroupManagementGrant.objects.create(
            group=team,
            user=manager,
            granted_by=self.superuser,
        )
        url = '/api/admin/group-management/'

        get_request = self.factory.get(url)
        force_authenticate(get_request, user=manager)
        response = AdminGroupManagementView.as_view()(get_request)
        self.assertEqual(response.status_code, 200)
        self.assertFalse(response.data['can_edit_permissions'])
        self.assertEqual(response.data['permission_options'], [])
        self.assertEqual(
            response.data['groups'],
            [{'id': str(team.pk), 'name': team.name}],
        )

        add_request = self.factory.post(
            url,
            {'group_id': str(team.pk), 'user_id': str(self.member.pk)},
            format='json',
        )
        force_authenticate(add_request, user=manager)
        add_response = AdminGroupManagementView.as_view()(add_request)
        self.assertEqual(add_response.status_code, 200)
        self.assertTrue(team.user_set.filter(pk=self.member.pk).exists())
        self.member.refresh_from_db()
        self.assertTrue(self.member.is_staff)

        outside_request = self.factory.post(
            url,
            {'group_id': str(other_team.pk), 'user_id': str(self.second_member.pk)},
            format='json',
        )
        force_authenticate(outside_request, user=manager)
        outside_response = AdminGroupManagementView.as_view()(outside_request)
        self.assertEqual(outside_response.status_code, 403)

        delegate_request = self.factory.post(
            url,
            {
                'group_id': str(team.pk),
                'user_id': str(self.second_member.pk),
                'manage_members': True,
            },
            format='json',
        )
        force_authenticate(delegate_request, user=manager)
        delegate_response = AdminGroupManagementView.as_view()(delegate_request)
        self.assertEqual(delegate_response.status_code, 403)

        permission_update_request = self.factory.patch(
            url,
            {'group_id': str(team.pk), 'permission_ids': []},
            format='json',
        )
        force_authenticate(permission_update_request, user=manager)
        permission_update_response = AdminGroupManagementView.as_view()(
            permission_update_request,
        )
        self.assertEqual(permission_update_response.status_code, 403)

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
    @override_settings(
        ALLOWED_HOSTS=['localhost', '127.0.0.1', '192.168.1.144'],
        USE_X_FORWARDED_HOST=True,
    )
    def test_registration_api_accepts_local_frontend_forwarded_host(self):
        response = APIClient().post(
            reverse('api-register'),
            {
                'username': '',
                'email': 'invalid',
                'password': '',
                'password_confirm': '',
                'accept_terms': False,
            },
            format='json',
            HTTP_X_FORWARDED_HOST='192.168.1.144:3000',
        )

        self.assertEqual(response.status_code, 400)
        self.assertIn('email', response.data)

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

    def test_registration_profile_fields_are_optional(self):
        serializer = UserRegistrationSerializer()

        self.assertFalse(serializer.fields['country_of_origin'].required)
        self.assertFalse(serializer.fields['date_of_birth'].required)

    def test_registration_accepts_blank_optional_birth_date(self):
        user_objects = Mock()
        user_objects.filter.return_value.exists.return_value = False
        data = {
            'username': 'new-member',
            'email': 'new-member@example.com',
            'country_of_origin': '',
            'date_of_birth': '',
            'password': 'StrongPassword!123',
            'password_confirm': 'StrongPassword!123',
            'accept_terms': True,
        }

        with patch(
            'centlewood.api.serializers.get_user_model',
            return_value=SimpleNamespace(objects=user_objects),
        ):
            serializer = UserRegistrationSerializer(data=data)
            self.assertTrue(serializer.is_valid(), serializer.errors)

        self.assertIsNone(serializer.validated_data['date_of_birth'])

    def test_registration_saves_country_and_birth_date(self):
        user_objects = Mock()
        user_objects.filter.return_value.exists.return_value = False
        user = SimpleNamespace(pk=17)
        user_objects.create_user.return_value = user
        data = {
            'username': 'new-member',
            'email': 'new-member@example.com',
            'country_of_origin': 'BI',
            'date_of_birth': '2000-01-02',
            'password': 'StrongPassword!123',
            'password_confirm': 'StrongPassword!123',
            'accept_terms': True,
        }

        with patch(
            'centlewood.api.serializers.get_user_model',
            return_value=SimpleNamespace(objects=user_objects),
        ):
            serializer = UserRegistrationSerializer(data=data)
            self.assertTrue(serializer.is_valid(), serializer.errors)
            self.assertEqual(serializer.save(), user)

        user_objects.create_user.assert_called_once_with(
            username='new-member',
            email='new-member@example.com',
            country_of_origin='BI',
            date_of_birth=date(2000, 1, 2),
            accept_terms=True,
            password='StrongPassword!123',
        )

    def test_google_signup_requires_terms_and_stores_acceptance_in_session(self):
        request = APIRequestFactory().post(
            '/api/auth/google/start/',
            {'accept_terms': True, 'locale': 'fr', 'return_to': '/fr/films/inkuba'},
            format='json',
        )
        request.session = {}

        with override_settings(
            GOOGLE_CLIENT_ID='google-client-id',
            GOOGLE_CLIENT_SECRET='google-client-secret',
        ):
            response = GoogleSignupStartView.as_view()(request)

        self.assertEqual(response.status_code, 200)
        self.assertTrue(request.session['google_signup_terms_accepted'])
        self.assertIn('/fr/accounts/google/login/', response.data['url'])

    def test_google_signup_rejects_untrusted_return_destination(self):
        request = APIRequestFactory().post(
            '/api/auth/google/start/',
            {
                'accept_terms': True,
                'locale': 'fr',
                'return_to': 'https://example.com/fr/films/inkuba',
            },
            format='json',
        )
        request.session = {}

        with override_settings(
            GOOGLE_CLIENT_ID='google-client-id',
            GOOGLE_CLIENT_SECRET='google-client-secret',
        ):
            response = GoogleSignupStartView.as_view()(request)

        self.assertEqual(response.status_code, 400)

    def test_google_signup_start_rejects_requests_without_csrf_token(self):
        client = APIClient(enforce_csrf_checks=True)

        with override_settings(
            GOOGLE_CLIENT_ID='google-client-id',
            GOOGLE_CLIENT_SECRET='google-client-secret',
        ):
            response = client.post(
                '/api/auth/google/start/',
                {'accept_terms': True, 'locale': 'fr'},
                format='json',
            )

        self.assertEqual(response.status_code, 403)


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
        user_model = type('PlaybackUser', (), {})
        user_model._default_manager = Mock()
        user = user_model()
        user.pk = 7
        user.is_authenticated = True
        user.is_superuser = True
        force_authenticate(
            request,
            user=user,
        )
        episode = SimpleNamespace(
            pk=23,
            saison=SimpleNamespace(serie=SimpleNamespace(titre='Example'), numero=1),
            numero=1,
        )
        identity = {'session_id': 'session-id', 'token': 'signed-token'}

        with (
            patch('centlewood.api.views.get_object_or_404', return_value=episode),
            patch('centlewood.api.views.create_playback_token', return_value=identity) as create_token,
            patch('centlewood.api.views.current_subscription', return_value=None),
            patch('centlewood.api.views.transaction.atomic', return_value=nullcontext()),
            patch('centlewood.api.views.PlaybackSession.objects.create'),
        ):
            response = SeriesPlaybackIdentityView.as_view()(request, episode_id=23)

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data, {**identity, 'max_quality': 'ULTRA_HD'})
        create_token.assert_called_once_with(ANY, 'series', 23)

    def test_playback_identity_requires_subscription_for_non_superuser(self):
        request = APIRequestFactory().post(
            reverse('api-series-playback-token', kwargs={'episode_id': 23}),
            {},
            format='json',
        )
        force_authenticate(
            request,
            user=SimpleNamespace(pk=7, is_authenticated=True, is_superuser=False),
        )

        with (
            patch('centlewood.api.views.get_object_or_404', return_value=SimpleNamespace(pk=23)),
            patch('centlewood.api.views.current_subscription', return_value=None),
        ):
            response = SeriesPlaybackIdentityView.as_view()(request, episode_id=23)

        self.assertEqual(response.status_code, 403)
        self.assertEqual(
            response.data['detail'],
            'Un abonnement actif est requis pour regarder ce contenu.',
        )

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
            'request': SimpleNamespace(
                user=SimpleNamespace(is_authenticated=True, is_superuser=False),
                auth=None,
            ),
        })
        film = SimpleNamespace(video_file=self.video_file)

        with patch('centlewood.api.serializers.current_subscription', return_value=SimpleNamespace()):
            self.assertEqual(serializer.get_video_url(film), '/media/films/example.mp4')

    def test_superuser_without_subscription_receives_media_url(self):
        serializer = FilmSerializer(context={
            'request': SimpleNamespace(
                user=SimpleNamespace(is_authenticated=True, is_superuser=True),
                auth=None,
            ),
        })
        film = SimpleNamespace(video_file=self.video_file)

        with patch('centlewood.api.serializers.current_subscription') as subscription:
            self.assertEqual(serializer.get_video_url(film), '/media/films/example.mp4')

        subscription.assert_not_called()

    def test_member_profile_of_superuser_does_not_bypass_subscription(self):
        serializer = FilmSerializer(context={
            'request': SimpleNamespace(
                user=SimpleNamespace(is_authenticated=True, is_superuser=True),
                auth={'account_type': 'member'},
            ),
        })
        film = SimpleNamespace(video_file=self.video_file)

        with patch('centlewood.api.serializers.current_subscription', return_value=None):
            self.assertIsNone(serializer.get_video_url(film))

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


class TendanceDetailSerializerTests(TestCase):
    def setUp(self):
        user = get_user_model().objects.create_user(username='trend-owner')
        trend = Tendance.objects.create(
            titre='Tendance publiée',
            description='',
            poster='tendances/posters/trend.jpg',
            statut='publie',
            est_publie=True,
            createur=user,
        )
        season = TendanceSaison.objects.create(
            tendance=trend,
            numero=1,
            titre='Saison 1',
        )
        TendanceEpisode.objects.create(
            saison=season,
            numero=1,
            titre='',
            video_file='tendances/episodes/published.mp4',
            statut='publie',
        )
        TendanceEpisode.objects.create(
            saison=season,
            numero=2,
            titre='Épisode programmé',
            video_file='tendances/episodes/available.mp4',
            statut='programme',
            date_programmation=timezone.now() - timedelta(minutes=1),
        )
        TendanceEpisode.objects.create(
            saison=season,
            numero=3,
            titre='Brouillon',
            video_file='tendances/episodes/draft.mp4',
            statut='brouillon',
        )
        TendanceEpisode.objects.create(
            saison=season,
            numero=4,
            titre='À venir',
            video_file='tendances/episodes/future.mp4',
            statut='programme',
            date_programmation=timezone.now() + timedelta(days=1),
        )
        self.data = TendanceDetailSerializer(trend).data

    def test_detail_shows_published_and_due_episodes_only(self):
        self.assertEqual(self.data['episode_count'], 2)
        episodes = self.data['seasons'][0]['episodes']
        self.assertEqual([episode['number'] for episode in episodes], [1, 2])
        self.assertEqual(episodes[0]['title'], 'Épisode 1')


class FilmDetailSerializerTests(TestCase):
    def setUp(self):
        self.film = Film.objects.create(
            titre='Film avec parties',
            description='',
            poster='films/posters/movie.jpg',
            video_file='films/videos/movie.mp4',
            date_sortie=timezone.localdate(),
            realisateur='',
            acteurs='',
            est_publie=True,
        )
        FilmPart.objects.create(
            film=self.film,
            ordre=2,
            titre='Deuxième partie',
            video_file='films/parts/part-2.mp4',
            est_publie=True,
        )
        FilmPart.objects.create(
            film=self.film,
            ordre=1,
            titre='Première partie',
            video_file='films/parts/part-1.mp4',
            est_publie=True,
        )
        FilmPart.objects.create(
            film=self.film,
            ordre=3,
            titre='Partie brouillon',
            video_file='films/parts/draft.mp4',
            est_publie=False,
        )

    def test_detail_returns_published_parts_in_playback_order(self):
        data = FilmDetailSerializer(self.film).data

        self.assertEqual(
            [(part['order'], part['title']) for part in data['parts']],
            [(1, 'Première partie'), (2, 'Deuxième partie')],
        )
        self.assertTrue(all(part['has_video'] for part in data['parts']))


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


class ProfileMediaIsolationTests(TestCase):
    def setUp(self):
        self.user = get_user_model().objects.create_user(
            username='profile-media-owner',
            password='Test-only-password-123!',
        )
        self.profile_a = Profile.objects.create(
            user=self.user,
            name='Profile A',
            account_password_hash='configured-member-password',
        )
        self.profile_b = Profile.objects.create(
            user=self.user,
            name='Profile B',
            account_password_hash='configured-member-password',
        )
        self.film = Film.objects.create(
            titre='Profile media film',
            description='A profile-specific movie',
            poster='films/posters/profile-media.jpg',
            video_file='films/videos/profile-media.mp4',
            date_sortie=timezone.localdate(),
            realisateur='Test',
            acteurs='Test',
            est_publie=True,
        )
        self.trend = Tendance.objects.create(
            titre='Profile media trend',
            description='A profile-specific trend',
            poster='tendances/posters/profile-media.jpg',
            statut='publie',
            est_publie=True,
            createur=self.user,
        )
        self.factory = APIRequestFactory()

    def member_request(self, profile, method, url):
        request = getattr(self.factory, method)(url, {}, format='json')
        force_authenticate(
            request,
            user=self.user,
            token={
                'account_type': 'member',
                'member_profile_id': profile.pk,
            },
        )
        return request

    def test_list_and_likes_are_separate_for_owner_and_each_member_profile(self):
        list_url = reverse(
            'api-movie-my-list',
            kwargs={'slug': self.film.slug},
        )
        response = FilmListMembershipView.as_view()(
            self.member_request(self.profile_a, 'post', list_url),
            slug=self.film.slug,
        )
        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.data['in_list'])
        self.assertTrue(
            ProfileMediaState.objects.filter(
                profile=self.profile_a,
                state='saved',
            ).exists()
        )
        self.assertFalse(
            ProfileMediaState.objects.filter(
                profile=self.profile_b,
                state='saved',
            ).exists()
        )

        UserList.objects.create(utilisateur=self.user, film=self.film)
        member_list = MyListView.as_view()(
            self.member_request(
                self.profile_a,
                'get',
                reverse('api-my-list'),
            )
        )
        owner_list_request = self.factory.get(reverse('api-my-list'))
        force_authenticate(owner_list_request, user=self.user)
        owner_list = MyListView.as_view()(owner_list_request)
        self.assertEqual([item['content_type'] for item in member_list.data], ['film'])
        self.assertEqual([item['content_type'] for item in owner_list.data], ['film'])

        like_url = reverse('api-trend-like', kwargs={'slug': self.trend.slug})
        member_like = TendanceLikeView.as_view()(
            self.member_request(self.profile_a, 'post', like_url),
            slug=self.trend.slug,
        )
        self.assertTrue(member_like.data['liked'])
        self.assertEqual(member_like.data['likes'], 1)
        self.assertFalse(
            ProfileMediaState.objects.filter(
                profile=self.profile_b,
                state='liked',
            ).exists()
        )

        owner_like_request = self.factory.post(like_url, {}, format='json')
        force_authenticate(owner_like_request, user=self.user)
        owner_like = TendanceLikeView.as_view()(
            owner_like_request,
            slug=self.trend.slug,
        )
        self.assertTrue(owner_like.data['liked'])
        self.assertEqual(owner_like.data['likes'], 2)

    def test_existing_owner_media_is_copied_to_each_non_main_profile(self):
        UserList.objects.create(utilisateur=self.user, film=self.film)
        TendanceLike.objects.create(utilisateur=self.user, tendance=self.trend)
        PlaybackPosition.objects.create(
            utilisateur=self.user,
            film=self.film,
            position=45,
            duree_totale=300,
        )

        migration = __import__(
            'abonnement.migrations.0009_profile_media_state',
            fromlist=['copy_existing_profile_media'],
        )
        migration.copy_existing_profile_media(
            apps,
            SimpleNamespace(connection=connection),
        )

        for profile in (self.profile_a, self.profile_b):
            self.assertTrue(
                ProfileMediaState.objects.filter(
                    profile=profile,
                    state='saved',
                    object_id=self.film.pk,
                ).exists()
            )
            self.assertTrue(
                ProfileMediaState.objects.filter(
                    profile=profile,
                    state='liked',
                    object_id=self.trend.pk,
                ).exists()
            )
            progress = ProfileMediaState.objects.get(
                profile=profile,
                state='progress',
                object_id=self.film.pk,
            )
            self.assertEqual(progress.position_seconds, 45)
            self.assertEqual(progress.duration_seconds, 300)
        self.trend.refresh_from_db()
        self.assertEqual(self.trend.likes, 2)
        self.assertTrue(UserList.objects.filter(utilisateur=self.user).exists())
        self.assertTrue(TendanceLike.objects.filter(utilisateur=self.user).exists())

    def test_playback_heartbeat_and_continue_watching_are_profile_scoped(self):
        request = SimpleNamespace(
            user=self.user,
            auth={
                'account_type': 'member',
                'member_profile_id': self.profile_a.pk,
            },
        )
        identity = create_playback_token(request, 'film', self.film.pk)
        record_playback_heartbeat(
            request=request,
            payload={
                **identity,
                'sequence': 0,
                'content_type': 'film',
                'content_id': self.film.pk,
                'position_seconds': 45,
                'duration_seconds': 300,
                'delta_seconds': 0,
            },
        )

        progress = ProfileMediaState.objects.get(
            profile=self.profile_a,
            state='progress',
            object_id=self.film.pk,
        )
        self.assertEqual(progress.position_seconds, 45)
        self.assertFalse(
            ProfileMediaState.objects.filter(
                profile=self.profile_b,
                state='progress',
            ).exists()
        )

        response = ContinueWatchingView.as_view()(
            self.member_request(
                self.profile_a,
                'get',
                reverse('api-continue-watching'),
            )
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data[0]['content_type'], 'film')
        self.assertEqual(response.data[0]['position_seconds'], 45)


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

    def test_news_comments_are_ordered_newest_first(self):
        view = NewsCommentListView()
        view.kwargs = {'post_id': 9}
        view.request = SimpleNamespace(
            user=SimpleNamespace(is_authenticated=False),
            auth=None,
        )
        queryset = Mock()

        with (
            patch(
                'centlewood.api.views.NewsComment.objects.select_related',
                return_value=queryset,
            ) as select_related,
            patch('centlewood.api.views.Prefetch'),
        ):
            view.get_queryset()

        self.assertEqual(
            [call.args for call in select_related.call_args_list],
            [('author', 'author_profile'), ('author', 'author_profile')],
        )
        self.assertEqual(queryset.annotate.call_count, 2)
        base_queryset = queryset.annotate.return_value.prefetch_related.return_value
        base_queryset.order_by.assert_called_once_with('-created_at', '-pk')
        base_queryset.filter.return_value.prefetch_related.return_value.order_by.assert_called_once_with(
            '-created_at',
            '-pk',
        )

    def test_reaction_rejects_unsupported_emoji(self):
        url = reverse('api-news-react', kwargs={'post_id': 9})
        request = self.factory.post(url, {'emoji': '🦄'}, format='json')
        force_authenticate(
            request,
            user=SimpleNamespace(pk=2, is_authenticated=True),
        )

        response = resolve(url).func(request, post_id=9)

        self.assertEqual(response.status_code, 400)


class NewsCommentThreadTests(TestCase):
    def setUp(self):
        self.factory = APIRequestFactory()
        self.author = get_user_model().objects.create_user(
            username='news-author',
            email='news-author@example.com',
        )
        self.replier = get_user_model().objects.create_user(
            username='news-replier',
            email='news-replier@example.com',
        )
        self.member_profile = Profile.objects.create(
            user=self.replier,
            name='News sub-profile',
            avatar='https://example.com/member-avatar.jpg',
            account_password_hash='configured-member-password',
        )
        self.member_token = {
            'account_type': 'member',
            'member_profile_id': self.member_profile.pk,
        }
        self.post = Post.objects.create(
            title='Community update',
            content='Post content',
            author=self.author,
        )
        self.comment = NewsComment.objects.create(
            post=self.post,
            author=self.author,
            content='A recent comment',
        )

    def test_comment_list_exposes_comments_and_nested_replies(self):
        self.replier.profile_picture = 'profiles/replier.jpg'
        self.replier.save(update_fields=['profile_picture'])
        reply = NewsComment.objects.create(
            post=self.post,
            author=self.replier,
            parent=self.comment,
            content='A reply',
        )
        request = self.factory.get(
            reverse('api-news-comments', kwargs={'post_id': self.post.pk}),
        )

        response = NewsCommentListView.as_view()(request, post_id=self.post.pk)

        self.assertEqual(response.status_code, 200)
        self.assertEqual(len(response.data['results']), 1)
        comment = response.data['results'][0]
        self.assertEqual(comment['id'], self.comment.pk)
        self.assertIsNone(comment['author_profile_picture_url'])
        self.assertEqual(comment['replies'][0]['id'], reply.pk)
        self.assertEqual(comment['replies'][0]['parent_id'], self.comment.pk)
        self.assertEqual(
            comment['replies'][0]['author_profile_picture_url'],
            '/media/profiles/replier.jpg',
        )

    def test_news_feed_includes_three_most_recent_comments(self):
        base_time = timezone.now() - timedelta(minutes=10)
        self.comment.created_at = base_time - timedelta(minutes=1)
        self.comment.save(update_fields=['created_at'])
        for index in range(5):
            NewsComment.objects.create(
                post=self.post,
                author=self.replier,
                content=f'Comment {index}',
                created_at=base_time + timedelta(minutes=index),
            )
        request = self.factory.get(reverse('api-news'))

        response = PostListView.as_view()(request)

        self.assertEqual(response.status_code, 200)
        post = response.data['results'][0]
        self.assertEqual(post['comments_count'], 6)
        self.assertEqual(
            [comment['content'] for comment in post['recent_comments']],
            ['Comment 4', 'Comment 3', 'Comment 2'],
        )

    def test_user_can_add_replace_and_remove_one_news_reaction(self):
        url = reverse('api-news-react', kwargs={'post_id': self.post.pk})
        view = NewsReactionView.as_view()

        def react(user, emoji):
            request = self.factory.post(url, {'emoji': emoji}, format='json')
            force_authenticate(request, user=user)
            return view(request, post_id=self.post.pk)

        author_response = react(self.author, '👍')
        self.assertEqual(author_response.status_code, 200, author_response.data)
        self.assertEqual(author_response.data['likes_count'], 1)

        first_response = react(self.replier, '❤️')
        self.assertEqual(first_response.status_code, 200, first_response.data)
        self.assertEqual(first_response.data['likes_count'], 2)

        replaced_response = react(self.replier, '🔥')
        self.assertEqual(replaced_response.status_code, 200, replaced_response.data)
        self.assertEqual(replaced_response.data['likes_count'], 2)
        self.assertEqual(replaced_response.data['reaction_counts'], {'👍': 1, '🔥': 1})
        self.assertEqual(replaced_response.data['user_reactions'], ['🔥'])
        self.assertEqual(
            NewsLike.objects.filter(post=self.post, user=self.replier).count(),
            1,
        )

        feed_request = self.factory.get(reverse('api-news'))
        force_authenticate(feed_request, user=self.replier)
        feed_response = PostListView.as_view()(feed_request)
        post = next(item for item in feed_response.data['results'] if item['id'] == self.post.pk)
        self.assertEqual(post['user_reactions'], ['🔥'])

        removed_response = react(self.replier, '🔥')
        self.assertEqual(removed_response.status_code, 200, removed_response.data)
        self.assertFalse(removed_response.data['liked'])
        self.assertIsNone(removed_response.data['emoji'])
        self.assertEqual(removed_response.data['likes_count'], 1)
        self.assertEqual(removed_response.data['reaction_counts'], {'👍': 1})
        self.assertEqual(removed_response.data['user_reactions'], [])
        self.assertFalse(
            NewsLike.objects.filter(post=self.post, user=self.replier).exists(),
        )

    def test_subprofile_reaction_is_separate_from_account_owner(self):
        url = reverse('api-news-react', kwargs={'post_id': self.post.pk})
        view = NewsReactionView.as_view()

        owner_request = self.factory.post(url, {'emoji': '👍'}, format='json')
        force_authenticate(owner_request, user=self.replier)
        owner_response = view(owner_request, post_id=self.post.pk)
        self.assertEqual(owner_response.status_code, 200, owner_response.data)

        member_request = self.factory.post(url, {'emoji': '❤️'}, format='json')
        force_authenticate(
            member_request,
            user=self.replier,
            token=self.member_token,
        )
        member_response = view(member_request, post_id=self.post.pk)
        self.assertEqual(member_response.status_code, 200, member_response.data)
        self.assertEqual(member_response.data['likes_count'], 2)
        self.assertEqual(member_response.data['user_reactions'], ['❤️'])
        self.assertEqual(
            NewsLike.objects.filter(post=self.post, user=self.replier).count(),
            2,
        )

        owner_feed_request = self.factory.get(reverse('api-news'))
        force_authenticate(owner_feed_request, user=self.replier)
        owner_feed = PostListView.as_view()(owner_feed_request)
        owner_post = next(
            item for item in owner_feed.data['results'] if item['id'] == self.post.pk
        )
        self.assertEqual(owner_post['user_reactions'], ['👍'])

        member_feed_request = self.factory.get(reverse('api-news'))
        force_authenticate(
            member_feed_request,
            user=self.replier,
            token=self.member_token,
        )
        member_feed = PostListView.as_view()(member_feed_request)
        member_post = next(
            item for item in member_feed.data['results'] if item['id'] == self.post.pk
        )
        self.assertEqual(member_post['user_reactions'], ['❤️'])

    def test_subprofile_cannot_act_as_another_accounts_profile(self):
        other_profile = Profile.objects.create(
            user=self.author,
            name='Another account profile',
            account_password_hash='configured-member-password',
        )
        url = reverse('api-news-react', kwargs={'post_id': self.post.pk})
        request = self.factory.post(url, {'emoji': '👍'}, format='json')
        force_authenticate(
            request,
            user=self.replier,
            token={
                'account_type': 'member',
                'member_profile_id': other_profile.pk,
            },
        )

        response = NewsReactionView.as_view()(request, post_id=self.post.pk)

        self.assertEqual(response.status_code, 404)
        self.assertFalse(NewsLike.objects.filter(post=self.post).exists())

    def test_subprofile_comment_uses_its_own_name_and_avatar(self):
        request = self.factory.post(
            reverse('api-news-comment-create', kwargs={'post_id': self.post.pk}),
            {'content': 'A comment from the sub-profile'},
            format='json',
        )
        force_authenticate(request, user=self.replier, token=self.member_token)

        response = NewsCommentCreateView.as_view()(request, post_id=self.post.pk)

        self.assertEqual(response.status_code, 201, response.data)
        self.assertEqual(response.data['author'], self.member_profile.name)
        self.assertEqual(
            response.data['author_profile_picture_url'],
            self.member_profile.avatar,
        )
        comment = NewsComment.objects.get(pk=response.data['id'])
        self.assertEqual(comment.author_id, self.replier.pk)
        self.assertEqual(comment.author_profile_id, self.member_profile.pk)

    def test_subprofile_comment_like_is_separate_from_account_owner(self):
        url = reverse(
            'api-news-comment-like',
            kwargs={'comment_id': self.comment.pk},
        )
        view = NewsCommentLikeView.as_view()

        owner_request = self.factory.post(url, {}, format='json')
        force_authenticate(owner_request, user=self.replier)
        owner_response = view(owner_request, comment_id=self.comment.pk)
        self.assertTrue(owner_response.data['liked'])

        member_request = self.factory.post(url, {}, format='json')
        force_authenticate(
            member_request,
            user=self.replier,
            token=self.member_token,
        )
        member_response = view(member_request, comment_id=self.comment.pk)
        self.assertTrue(member_response.data['liked'])
        self.assertEqual(member_response.data['likes_count'], 2)

        member_list_request = self.factory.get(
            reverse('api-news-comments', kwargs={'post_id': self.post.pk}),
        )
        force_authenticate(
            member_list_request,
            user=self.replier,
            token=self.member_token,
        )
        member_comment = NewsCommentListView.as_view()(
            member_list_request,
            post_id=self.post.pk,
        ).data['results'][0]
        self.assertTrue(member_comment['user_liked'])

        owner_list_request = self.factory.get(
            reverse('api-news-comments', kwargs={'post_id': self.post.pk}),
        )
        force_authenticate(owner_list_request, user=self.replier)
        owner_comment = NewsCommentListView.as_view()(
            owner_list_request,
            post_id=self.post.pk,
        ).data['results'][0]
        self.assertTrue(owner_comment['user_liked'])

    def test_user_can_reply_to_another_users_comment(self):
        url = reverse('api-news-comment-create', kwargs={'post_id': self.post.pk})
        request = self.factory.post(
            url,
            {'content': 'A reply from another user', 'parent': self.comment.pk},
            format='json',
        )
        force_authenticate(request, user=self.replier)

        response = NewsCommentCreateView.as_view()(request, post_id=self.post.pk)

        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.data['parent_id'], self.comment.pk)
        self.assertTrue(
            NewsComment.objects.filter(
                pk=response.data['id'],
                author=self.replier,
                parent=self.comment,
            ).exists()
        )

    def test_user_can_like_and_unlike_a_comment(self):
        url = reverse('api-news-comment-like', kwargs={'comment_id': self.comment.pk})
        view = NewsCommentLikeView.as_view()

        like_request = self.factory.post(url, {}, format='json')
        force_authenticate(like_request, user=self.replier)
        like_response = view(like_request, comment_id=self.comment.pk)

        self.assertEqual(like_response.status_code, 200)
        self.assertEqual(like_response.data, {'liked': True, 'likes_count': 1})
        self.assertTrue(
            NewsCommentLike.objects.filter(
                comment=self.comment,
                user=self.replier,
            ).exists()
        )

        unlike_request = self.factory.post(url, {}, format='json')
        force_authenticate(unlike_request, user=self.replier)
        unlike_response = view(unlike_request, comment_id=self.comment.pk)

        self.assertEqual(unlike_response.status_code, 200)
        self.assertEqual(unlike_response.data, {'liked': False, 'likes_count': 0})

    def test_comment_list_exposes_like_count_and_viewer_state(self):
        NewsCommentLike.objects.create(comment=self.comment, user=self.replier)
        request = self.factory.get(
            reverse('api-news-comments', kwargs={'post_id': self.post.pk}),
        )
        force_authenticate(request, user=self.replier)

        response = NewsCommentListView.as_view()(request, post_id=self.post.pk)

        self.assertEqual(response.status_code, 200)
        comment = response.data['results'][0]
        self.assertEqual(comment['likes_count'], 1)
        self.assertTrue(comment['user_liked'])

    def test_reply_must_target_a_top_level_comment_on_the_same_post(self):
        other_post = Post.objects.create(
            title='Another update',
            content='Other content',
            author=self.author,
        )
        other_comment = NewsComment.objects.create(
            post=other_post,
            author=self.author,
            content='Not part of this post',
        )
        url = reverse('api-news-comment-create', kwargs={'post_id': self.post.pk})
        request = self.factory.post(
            url,
            {'content': 'Invalid reply', 'parent': other_comment.pk},
            format='json',
        )
        force_authenticate(request, user=self.replier)

        response = NewsCommentCreateView.as_view()(request, post_id=self.post.pk)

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
