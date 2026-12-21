import re

from django import forms
from django.contrib import admin
from django.db.models import Max
from django.utils.html import format_html
from .models import Tendance, TendanceSaison, TendanceEpisode, TendanceTrailer

class TendanceTrailerInline(admin.TabularInline):
    model = TendanceTrailer
    extra = 1
    fields = ('titre', 'video_file', 'poster', 'est_principal')

class TendanceEpisodeInline(admin.TabularInline):
    model = TendanceEpisode
    extra = 1
    fields = ('numero', 'titre', 'video_file', 'statut', 'date_programmation')

class TendanceAdminForm(forms.ModelForm):
    episode_titre = forms.CharField(label="Titre de l'épisode", required=False)
    episode_video_file = forms.FileField(label="Vidéo de l'épisode", required=False)

    class Meta:
        model = Tendance
        fields = '__all__'

    def clean(self):
        cleaned_data = super().clean()
        episode_indexes = sorted({
            int(match.group(1))
            for name in self.fields
            if (match := re.fullmatch(r'episode_(\d+)_titre', name))
        })
        prefixes = ['episode_'] + [f'episode_{index}_' for index in episode_indexes]
        for prefix in prefixes:
            title_field = f'{prefix}titre'
            video_field = f'{prefix}video_file'
            title = cleaned_data.get(title_field)
            video_file = cleaned_data.get(video_field)
            if title and not video_file:
                self.add_error(video_field, "La vidéo est requise pour ajouter l'épisode.")
            elif video_file and not title:
                self.add_error(title_field, "Le titre est requis pour ajouter l'épisode.")
        return cleaned_data

@admin.register(Tendance)
class TendanceAdmin(admin.ModelAdmin):
    form = TendanceAdminForm
    list_display = ('titre', 'type_tendance', 'categorie', 'vues', 'date_creation')
    
    def save_model(self, request, obj, form, change):
        if not change and not getattr(obj, 'createur_id', None):
            obj.createur = request.user
        obj.est_publie = True
        if obj.statut == 'brouillon':
            obj.statut = 'publie'
        super().save_model(request, obj, form, change)
    list_filter = ('type_tendance', 'categorie', 'date_creation')
    search_fields = ('titre', 'description')
    prepopulated_fields = {'slug': ('titre',)}
    inlines = [TendanceTrailerInline]
    readonly_fields = ('episode_submit_button',)

    class Media:
        js = ('js/tendances-admin.js',)

    fieldsets = (
        (None, {
            'fields': ('titre', 'slug', 'description', 'type_tendance', 'categorie')
        }),
        ('Visuels', {
            'fields': ('poster', 'banniere')
        }),
        ('Synopsis / Aperçu', {
            'fields': ('synopsis',),
            'description': "Description détaillée qui peut servir d'aperçu/trailer textuel."
        }),
    )

    def get_fieldsets(self, request, obj=None):
        if obj is None:
            if request.GET.get('_popup') == '1':
                return ((None, {'fields': ('titre', 'poster')}),)
            fieldsets = [
                (None, {
                    'fields': ('titre', 'description', 'type_tendance', 'categorie')
                }),
                ('Visuels', {'fields': ('poster', 'banniere')}),
            ]
        else:
            fieldsets = list(super().get_fieldsets(request, obj))

        fieldsets.append((
            f"Ajouter l’épisode {self.next_episode_number(obj)}",
            {
                'fields': (
                    'episode_titre',
                    'episode_video_file',
                    'episode_submit_button',
                ),
                'classes': ['tendance-episode-fields'],
            },
        ))
        episode_indexes = sorted({
            int(match.group(1))
            for name in request.POST
            if (match := re.fullmatch(r'episode_(\d+)_titre', name))
        }) if request.method == 'POST' else []
        for index in episode_indexes:
            fieldsets.append((
                f"Épisode {self.next_episode_number(obj) + index + 1}",
                {
                    'fields': (
                        f'episode_{index}_titre',
                        f'episode_{index}_video_file',
                    ),
                    'classes': ['tendance-episode-fields'],
                },
            ))
        return fieldsets

    def next_episode_number(self, tendance):
        if tendance is None or tendance.pk is None:
            return 1
        season = TendanceSaison.objects.filter(
            tendance=tendance,
            numero=1,
        ).first()
        if season is None:
            return 1
        last_number = TendanceEpisode.objects.filter(saison=season).aggregate(
            max_numero=Max('numero'),
        )['max_numero'] or 0
        return last_number + 1

    @admin.display(description='')
    def episode_submit_button(self, obj):
        next_number = self.next_episode_number(obj) + 1
        return format_html(
            '<button type="button" class="default tendance-episode-submit" '
            'data-next-episode-number="{}">Ajouter l’épisode {}</button>',
            next_number,
            next_number,
        )

    def get_prepopulated_fields(self, request, obj=None):
        if obj is None:
            return {}
        return super().get_prepopulated_fields(request, obj)

    def get_form(self, request, obj=None, **kwargs):
        form_class = kwargs.pop('form', self.form)
        if obj is None and request.GET.get('_popup') == '1':
            popup_form = type(
                'TendancePopupAdminForm',
                (form_class,),
                {'episode_titre': None, 'episode_video_file': None},
            )
            form_class = popup_form

        episode_indexes = sorted({
            int(match.group(1))
            for name in request.POST
            if (match := re.fullmatch(r'episode_(\d+)_titre', name))
        }) if request.method == 'POST' else []
        if episode_indexes:
            attributes = {}
            for index in episode_indexes:
                prefix = f'episode_{index}_'
                attributes[f'{prefix}titre'] = forms.CharField(
                    label="Titre de l'épisode",
                    required=False,
                )
                attributes[f'{prefix}video_file'] = forms.FileField(
                    label="Vidéo de l'épisode",
                    required=False,
                )
            form_class = type(
                'TendanceAdminFormWithEpisodes',
                (form_class,),
                attributes,
            )
        return super().get_form(request, obj, form=form_class, **kwargs)

    def get_inline_instances(self, request, obj=None):
        if request.GET.get('_popup') == '1':
            return []
        return super().get_inline_instances(request, obj)

    def save_related(self, request, form, formsets, change):
        super().save_related(request, form, formsets, change)
        episode_indexes = sorted({
            int(match.group(1))
            for name in form.cleaned_data
            if (match := re.fullmatch(r'episode_(\d+)_titre', name))
        })
        prefixes = ['episode_'] + [f'episode_{index}_' for index in episode_indexes]
        for prefix in prefixes:
            title = form.cleaned_data.get(f'{prefix}titre')
            video_file = form.cleaned_data.get(f'{prefix}video_file')
            if not title or not video_file:
                continue
            season, _ = TendanceSaison.objects.get_or_create(
                tendance=form.instance,
                numero=1,
                defaults={'titre': 'Saison 1'},
            )
            TendanceEpisode.objects.create(
                saison=season,
                numero=self.next_episode_number(form.instance),
                titre=title,
                video_file=video_file,
                statut='publie',
            )

@admin.register(TendanceTrailer)
class TendanceTrailerAdmin(admin.ModelAdmin):
    list_display = ('titre', 'tendance', 'est_principal', 'date_ajout')
    list_filter = ('est_principal', 'tendance', 'date_ajout')
    search_fields = ('titre', 'tendance__titre')
    fields = ('tendance', 'titre', 'video_file', 'poster', 'est_principal')

@admin.register(TendanceSaison)
class TendanceSaisonAdmin(admin.ModelAdmin):
    list_display = ('tendance', 'numero', 'titre')
    inlines = [TendanceEpisodeInline]
    list_filter = ('tendance',)
    fields = ('tendance', 'numero', 'titre', 'description', 'date_sortie', 'poster')
