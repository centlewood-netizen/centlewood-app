from modeltranslation.translator import TranslationOptions, register

from .models import Tendance, TendanceEpisode, TendanceSaison, TendanceTrailer


@register(Tendance)
class TendanceTranslationOptions(TranslationOptions):
    fields = ('titre', 'description', 'synopsis', 'categorie')


@register(TendanceSaison)
class TendanceSaisonTranslationOptions(TranslationOptions):
    fields = ('titre', 'description')


@register(TendanceEpisode)
class TendanceEpisodeTranslationOptions(TranslationOptions):
    fields = ('titre', 'description')


@register(TendanceTrailer)
class TendanceTrailerTranslationOptions(TranslationOptions):
    fields = ('titre',)
