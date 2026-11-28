from modeltranslation.translator import TranslationOptions, register

from .models import Episode, FilmPart, Saison, Serie


@register(Serie)
class SerieTranslationOptions(TranslationOptions):
    fields = ('titre', 'description')


@register(Saison)
class SaisonTranslationOptions(TranslationOptions):
    fields = ('description',)


@register(Episode)
class EpisodeTranslationOptions(TranslationOptions):
    fields = ('titre',)
