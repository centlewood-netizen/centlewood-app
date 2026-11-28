from unittest.mock import patch

from django.db import OperationalError
from django.test import RequestFactory, SimpleTestCase

from .views import healthz_view


class HealthCheckTests(SimpleTestCase):
    def test_health_check_succeeds_when_database_is_available(self):
        with patch('centlewood.views.connection.ensure_connection'):
            response = healthz_view(RequestFactory().get('/healthz/'))

        self.assertEqual(response.status_code, 200)
        self.assertJSONEqual(response.content, {'status': 'ok'})

    def test_health_check_reports_unavailable_database(self):
        with patch(
            'centlewood.views.connection.ensure_connection',
            side_effect=OperationalError('database unavailable'),
        ):
            response = healthz_view(RequestFactory().get('/healthz/'))

        self.assertEqual(response.status_code, 503)
        self.assertJSONEqual(
            response.content,
            {'status': 'unavailable', 'database': 'unavailable'},
        )
