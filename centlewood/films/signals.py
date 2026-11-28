import logging

from elasticsearch import ApiError, ConnectionError as ElasticsearchConnectionError
from django_elasticsearch_dsl.registries import registry
from django_elasticsearch_dsl.signals import RealTimeSignalProcessor


logger = logging.getLogger(__name__)


class ResilientSignalProcessor(RealTimeSignalProcessor):
    def _run_elasticsearch_sync(self, operation, instance, callback, *args, **kwargs):
        try:
            callback(*args, **kwargs)
        except (ApiError, ElasticsearchConnectionError):
            logger.exception(
                "Elasticsearch %s failed for %s pk=%s; the database operation "
                "succeeded, but the search index may be stale.",
                operation,
                instance._meta.label,
                instance.pk,
            )

    def handle_save(self, sender, instance, **kwargs):
        self._run_elasticsearch_sync(
            'save',
            instance,
            super().handle_save,
            sender,
            instance,
            **kwargs,
        )

    def handle_delete(self, sender, instance, **kwargs):
        self._run_elasticsearch_sync(
            'delete',
            instance,
            super().handle_delete,
            sender,
            instance,
            **kwargs,
        )

    def handle_pre_delete(self, sender, instance, **kwargs):
        self._run_elasticsearch_sync(
            'related delete',
            instance,
            super().handle_pre_delete,
            sender,
            instance,
            **kwargs,
        )
