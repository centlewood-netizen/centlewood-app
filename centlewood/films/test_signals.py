from types import SimpleNamespace
from unittest.mock import patch

from django.test import SimpleTestCase
from elasticsearch import ConnectionError as ElasticsearchConnectionError

from .signals import ResilientSignalProcessor


class ResilientSignalProcessorTests(SimpleTestCase):
    def setUp(self):
        self.processor = object.__new__(ResilientSignalProcessor)
        self.instance = SimpleNamespace(
            _meta=SimpleNamespace(label='films.Film'),
            pk=42,
        )

    @patch('centlewood.films.signals.registry.delete')
    def test_elasticsearch_unavailable_does_not_block_database_delete(self, delete):
        delete.side_effect = ElasticsearchConnectionError('offline')

        with self.assertLogs('centlewood.films.signals', level='ERROR'):
            self.processor.handle_delete(
                sender=object,
                instance=self.instance,
            )

        delete.assert_called_once_with(self.instance, raise_on_error=False)

    @patch('centlewood.films.signals.registry.update')
    @patch('centlewood.films.signals.registry.update_related')
    def test_elasticsearch_unavailable_does_not_escape_save_signal(
        self,
        update_related,
        update,
    ):
        update.side_effect = ElasticsearchConnectionError('offline')

        with self.assertLogs('centlewood.films.signals', level='ERROR'):
            self.processor.handle_save(sender=object, instance=self.instance)

        update.assert_called_once_with(self.instance)
        update_related.assert_not_called()

    @patch('centlewood.films.signals.registry.delete_related')
    def test_elasticsearch_unavailable_does_not_escape_pre_delete_signal(
        self,
        delete_related,
    ):
        delete_related.side_effect = ElasticsearchConnectionError('offline')

        with self.assertLogs('centlewood.films.signals', level='ERROR'):
            self.processor.handle_pre_delete(
                sender=object,
                instance=self.instance,
            )

        delete_related.assert_called_once_with(self.instance)
