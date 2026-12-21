import uuid
import json
from datetime import date, timedelta
from types import SimpleNamespace
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.contrib.auth.models import AnonymousUser
from django.contrib.auth.signals import user_login_failed
from django.contrib.admin.models import ADDITION, LogEntry
from django.contrib.contenttypes.models import ContentType
from django.test import Client, RequestFactory, SimpleTestCase, TestCase, override_settings
from django.urls import resolve, reverse
from django.utils import timezone
from rest_framework.test import APIRequestFactory, force_authenticate

from abonnement.models import Abonnement
from centlewood.films.models import Film
from .models import PlatformActivity, PlaybackSession, SubscriberProfileData
from .services import InvalidPlayback, create_playback_token, record_playback_heartbeat

User = get_user_model()


class PlaybackHeartbeatTests(TestCase):
    def setUp(self):
        self.film = Film.objects.create(
            titre='Analytics smoke film',
            description='Test',
            poster='analytics-smoke.jpg',
            video_file='analytics-smoke.mp4',
            date_sortie=date(2024, 1, 1),
            realisateur='Test',
            acteurs='Test',
        )
        self.request = SimpleNamespace(user=AnonymousUser())
        self.playback_identity = create_playback_token(self.request, 'film', self.film.pk)
        self.session_id = uuid.UUID(self.playback_identity['session_id'])

    def payload(self, sequence, delta):
        return {
            'session_id': str(self.session_id),
            'token': self.playback_identity['token'],
            'sequence': sequence,
            'content_type': 'film',
            'content_id': self.film.pk,
            'position_seconds': sequence * 20,
            'duration_seconds': 600,
            'delta_seconds': delta,
        }

    def test_duplicate_heartbeat_does_not_double_count(self):
        session = record_playback_heartbeat(
            request=self.request,
            payload=self.payload(sequence=0, delta=0),
        )
        later = session.last_heartbeat_at + timedelta(seconds=20)
        with patch('centlewood.analytics.services.timezone.now', return_value=later):
            session = record_playback_heartbeat(
                request=self.request,
                payload=self.payload(sequence=1, delta=45),
            )
            session = record_playback_heartbeat(
                request=self.request,
                payload=self.payload(sequence=1, delta=45),
            )
        session.refresh_from_db()
        self.assertEqual(session.watched_seconds, 20)
        self.assertEqual(PlaybackSession.objects.filter(session_id=self.session_id).count(), 1)

    def test_json_heartbeat_endpoint_creates_one_session(self):
        response = Client().post(
            reverse('api-playback-heartbeat'),
            data=json.dumps(self.payload(sequence=0, delta=0)),
            content_type='application/json',
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(PlaybackSession.objects.filter(session_id=self.session_id).count(), 1)

    def test_playback_token_cannot_be_reused_for_another_content(self):
        payload = self.payload(sequence=0, delta=0)
        other_film = Film.objects.create(
            titre='Another analytics film',
            description='Test',
            poster='another-analytics-smoke.jpg',
            video_file='another-analytics-smoke.mp4',
            date_sortie=date(2024, 1, 1),
            realisateur='Test',
            acteurs='Test',
        )
        payload['content_id'] = other_film.pk
        with self.assertRaises(InvalidPlayback):
            record_playback_heartbeat(request=self.request, payload=payload)

    def test_playback_token_cannot_be_reused_for_another_session(self):
        payload = self.payload(sequence=0, delta=0)
        payload['session_id'] = str(uuid.uuid4())
        with self.assertRaises(InvalidPlayback):
            record_playback_heartbeat(request=self.request, payload=payload)


class SecurityActivityTests(TestCase):
    def test_failed_login_does_not_store_credentials(self):
        request = RequestFactory().post('/login/')
        request.META['REMOTE_ADDR'] = '192.0.2.10'
        request.META['HTTP_USER_AGENT'] = 'Analytics security test'
        user_login_failed.send(
            sender='django.contrib.auth',
            credentials={'username': 'viewer@example.test', 'password': 'never-store-this'},
            request=request,
        )
        activity = PlatformActivity.objects.get(action='login_failed')
        self.assertEqual(activity.ip_address, '192.0.2.10')
        self.assertEqual(activity.user_agent, 'Analytics security test')
        self.assertNotIn('never-store-this', activity.detail)
        self.assertNotIn('viewer@example.test', activity.target)


class AnalyticsApiPermissionTests(SimpleTestCase):
    def test_analytics_json_endpoints_reject_staff_non_superusers(self):
        user = SimpleNamespace(
            pk=17,
            is_authenticated=True,
            is_staff=True,
            is_superuser=False,
        )
        factory = APIRequestFactory()

        for route_name in ('analytics:dashboard', 'analytics:logs'):
            url = reverse(route_name)
            request = factory.get(url)
            force_authenticate(request, user=user)
            response = resolve(url).func(request)
            self.assertEqual(response.status_code, 403)

    def test_analytics_json_endpoints_reject_superuser_member_tokens(self):
        user = SimpleNamespace(
            pk=17,
            is_authenticated=True,
            is_staff=True,
            is_superuser=True,
        )
        factory = APIRequestFactory()

        for route_name in ('analytics:dashboard', 'analytics:logs'):
            url = reverse(route_name)
            request = factory.get(url)
            force_authenticate(request, user=user, token={'account_type': 'member'})
            response = resolve(url).func(request)
            self.assertEqual(response.status_code, 403)


@override_settings(ALLOWED_HOSTS=['testserver'])
class AnalyticsAdminViewTests(TestCase):
    def test_analytics_pages_require_superuser(self):
        client = Client()
        self.assertEqual(client.get(reverse('analytics:dashboard')).status_code, 403)
        self.assertEqual(client.get(reverse('analytics:logs')).status_code, 403)

    def test_staff_can_open_dashboard_and_logs(self):
        user = User.objects.create_user(
            username='analytics-staff',
            email='analytics-staff@example.invalid',
            password='Test-only-password-123!',
            is_staff=True,
            is_superuser=True,
        )
        client = Client()
        client.force_login(user)
        self.assertEqual(client.get(reverse('analytics:dashboard')).status_code, 200)
        Film.objects.create(
            titre='Recent analytics fixture',
            description='Test',
            poster='analytics-recent.jpg',
            video_file='analytics-recent.mp4',
            date_sortie=date.today(),
            realisateur='Test',
            acteurs='Test',
        )
        PlatformActivity.objects.create(user=user, action='login_failed', target='Tentative')
        content_type = ContentType.objects.get_for_model(self._get_test_film_model())
        LogEntry.objects.create(
            user=user,
            content_type=content_type,
            object_id='1',
            object_repr='Film de test',
            action_flag=ADDITION,
            change_message='Ajout de test',
        )
        PlaybackSession.objects.create(
            user=user,
            content_type='film',
            content_id=1,
            content_title='Film de test',
            watched_seconds=7200,
            duration_seconds=9000,
        )
        Abonnement.objects.create(user=user, is_active=True)
        SubscriberProfileData.objects.create(
            user=user,
            gender='woman',
            country='France',
            analytics_consent=True,
        )
        analytics_response = client.get(reverse('analytics:dashboard'), {'period': 'week'})
        self.assertEqual(analytics_response.status_code, 200)
        analytics_data = analytics_response.json()
        for period in ('month', 'year'):
            period_response = client.get(
                reverse('analytics:dashboard'),
                {'period': period},
            )
            self.assertEqual(period_response.status_code, 200)
        self.assertEqual(analytics_data['total_views'], 1)
        self.assertEqual(analytics_data['watch_hours'], 2)
        self.assertEqual(analytics_data['active_subscribers'], 1)
        chart_data = analytics_data['chart_data']
        self.assertEqual(chart_data['genderLabels'], ['Femme'])
        self.assertEqual(chart_data['countryLabels'], ['France'])
        expected_targets = {
            'all': 'Film de test',
            'security': 'Tentative',
            'admin': 'Film de test',
            'playback': 'Film de test',
        }
        for category, expected_target in expected_targets.items():
            response = client.get(reverse('analytics:logs'), {'type': category})
            self.assertEqual(response.status_code, 200)
            self.assertIn(
                expected_target,
                [row['target'] for row in response.json()['rows']],
            )

    def test_staff_non_superuser_cannot_open_analytics_pages(self):
        user = User.objects.create_user(
            username='limited-analytics-staff',
            email='limited-analytics-staff@example.invalid',
            password='Test-only-password-123!',
            is_staff=True,
        )
        client = Client()
        client.force_login(user)

        self.assertEqual(client.get(reverse('analytics:dashboard')).status_code, 403)
        self.assertEqual(client.get(reverse('analytics:logs')).status_code, 403)

    @staticmethod
    def _get_test_film_model():
        return Film
