from django.contrib import admin
from modeltranslation.admin import TranslationAdmin, TranslationTabularInline
from .models import Film, Trailer, FilmPart

class TrailerInline(admin.TabularInline):
    model = Trailer
    extra = 1
    fields = ('titre', 'video_file', 'est_officiel')

class FilmPartInline(admin.TabularInline):
    model = FilmPart
    extra = 1
    fields = ('ordre', 'titre', 'video_file', 'est_publie')
    ordering = ('ordre',)

    def get_fieldsets(self, request, obj=None):
        fieldsets = super().get_fieldsets(request, obj)
        if obj is not None:
            return fieldsets

        return [
            (
                name,
                {
                    **options,
                    'fields': tuple(
                        field for field in options['fields']
                        if field != 'titre'
                    ),
                },
            )
            for name, options in fieldsets
        ]

@admin.register(Film)
class FilmAdmin(admin.ModelAdmin):
    list_display = ('titre', 'categorie', 'est_tendance', 'est_publie', 'date_ajout')
    list_filter = ('categorie', 'est_tendance', 'est_publie')
    search_fields = ('titre',)
    exclude = ('slug', 'synopsis')
    inlines = [TrailerInline, FilmPartInline]
    actions = ['marquer_comme_tendance']

    def get_exclude(self, request, obj=None):
        excluded_fields = list(super().get_exclude(request, obj) or ())
        if obj is None and 'video_file' not in excluded_fields:
            excluded_fields.append('video_file')
        return excluded_fields

    def marquer_comme_tendance(self, request, queryset):
        queryset.update(est_tendance=True)


@admin.register(Trailer)
class TrailerAdmin(admin.ModelAdmin):
    list_display = ('titre', 'film', 'est_officiel', 'date_ajout')
    list_filter = ('est_officiel', 'date_ajout')
    search_fields = ('titre', 'film__titre')
    fields = ('titre', 'film', 'video_file', 'est_officiel')
