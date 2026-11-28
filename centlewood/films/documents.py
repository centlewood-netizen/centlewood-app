from django_elasticsearch_dsl import Document, fields
from django_elasticsearch_dsl.registries import registry

from .models import Film


@registry.register_document
class FilmDocument(Document):
    titre = fields.TextField(fields={'raw': fields.KeywordField()})
    description = fields.TextField()
    synopsis = fields.TextField()
    realisateur = fields.TextField()
    acteurs = fields.TextField()

    class Index:
        name = 'centlewood-films'
        settings = {'number_of_shards': 1, 'number_of_replicas': 0}

    class Django:
        model = Film
        fields = ['slug', 'categorie', 'date_sortie', 'est_publie']
