import re

from django import forms
from django.contrib import admin
from django.contrib.auth import get_user_model
from django.db.models import Max
from django.http import HttpResponseRedirect
from django.urls import reverse
from django.utils.html import format_html, format_html_join

from .models import Genre, Serie, Saison, Episode


class ScheduledPublicationAdmin(admin.ModelAdmin):
    class Media:
        js = ('series/admin.js',)


@admin.register(Genre)
class GenreAdmin(admin.ModelAdmin):
    list_display = ['display_nom']
    search_fields = ['nom']
    fields = ['nom']

    @admin.display(description='Genre')
    def display_nom(self, obj):
        return obj.get_nom_display()


class EpisodeInline(admin.StackedInline):
    model = Episode
    extra = 1
    show_change_link = True
    fields = [
        'numero',
        'titre',
        'description',
        'video_file',
        'statut',
        'date_programmation',
        'date_sortie',
    ]

    class Media:
        js = ('series/admin.js',)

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
                        if field != 'description'
                    ),
                },
            )
            for name, options in fieldsets
        ]


class SerieAdminForm(forms.ModelForm):
    episode_titre = forms.CharField(label="Titre de l'épisode", required=False)
    episode_video_file = forms.FileField(label="Fichier vidéo", required=False)
    episode_statut = forms.ChoiceField(
        label="Statut de l'épisode",
        choices=Episode.STATUT_EPISODE_CHOICES,
        required=False,
        initial='publie',
    )
    episode_date_programmation = forms.DateTimeField(
        label="Date de programmation",
        required=False,
        widget=forms.DateTimeInput(attrs={'type': 'datetime-local'}),
    )
    episode_date_sortie = forms.SplitDateTimeField(
        label="Date de sortie",
        required=False,
        widget=admin.widgets.AdminSplitDateTime(),
    )

    class Meta:
        model = Serie
        fields = '__all__'

    def clean(self):
        cleaned_data = super().clean()
        episode_indexes = sorted({
            int(match.group(1))
            for name in self.fields
            if (match := re.fullmatch(r'episode_(\d+)_titre', name))
        })
        episode_groups = [('episode_', self.fields)] + [
            (f'episode_{index}_', self.fields)
            for index in episode_indexes
        ]
        has_episode_data = any(
            any(cleaned_data.get(f'{prefix}{field}') for field in (
                'titre',
                'video_file',
            ))
            for prefix, _ in episode_groups
        )

        if has_episode_data and cleaned_data.get('type_serie') != 'mini_serie':
            self.add_error(
                'type_serie',
                "Les champs d'épisode ne sont disponibles que pour une mini-série.",
            )
        elif cleaned_data.get('type_serie') == 'mini_serie':
            for prefix, _ in episode_groups:
                group_has_data = any(
                    cleaned_data.get(f'{prefix}{field}')
                    for field in ('titre', 'video_file')
                )
                if group_has_data:
                    for field in ('titre', 'video_file'):
                        field_name = f'{prefix}{field}'
                        if field_name in self.fields and not cleaned_data.get(field_name):
                            self.add_error(
                                field_name,
                                "Ce champ est requis pour ajouter l'épisode.",
                            )
        return cleaned_data


@admin.register(Serie)
class SerieAdmin(ScheduledPublicationAdmin):
    form = SerieAdminForm
    list_display = ['titre', 'statut', 'type_serie', 'date_creation']
    list_filter = ['statut', 'type_serie', 'date_creation', 'genres']
    exclude = ['est_tendance']
    search_fields = ['titre', 'description']
    filter_horizontal = ['genres']
    save_on_top = True

    def get_form(self, request, obj=None, **kwargs):
        indexes = sorted({
            int(match.group(1))
            for name in request.POST
            if (match := re.fullmatch(r'episode_(\d+)_titre', name))
        }) if request.method == 'POST' else []
        form_class = kwargs.pop('form', self.form)
        if indexes:
            attributes = {}
            for index in indexes:
                prefix = f'episode_{index}_'
                attributes[f'{prefix}titre'] = forms.CharField(
                    label="Titre de l'épisode",
                    required=False,
                )
                attributes[f'{prefix}video_file'] = forms.FileField(
                    label="Fichier vidéo",
                    required=False,
                )
                attributes[f'{prefix}statut'] = forms.ChoiceField(
                    label="Statut de l'épisode",
                    choices=Episode.STATUT_EPISODE_CHOICES,
                    required=False,
                    initial='publie',
                )
                attributes[f'{prefix}date_programmation'] = forms.DateTimeField(
                    label="Date de programmation",
                    required=False,
                    widget=forms.DateTimeInput(attrs={'type': 'datetime-local'}),
                )
                attributes[f'{prefix}date_sortie'] = forms.SplitDateTimeField(
                    label="Date de sortie",
                    required=False,
                    widget=admin.widgets.AdminSplitDateTime(),
                )
            form_class = type(
                'SerieAdminFormWithEpisodes',
                (form_class,),
                attributes,
            )
        return super().get_form(request, obj, form=form_class, **kwargs)

    fieldsets = (
        ('Informations de base', {
            'fields': ('titre', 'description', 'poster', 'banniere')
        }),
        ('Classification', {
            'fields': ('genres', 'type_serie')
        }),
        ('Publication', {
            'fields': ('statut', 'date_programmation', 'date_publication')
        }),
        ('Métadonnées', {
            'fields': ('createur', 'date_creation', 'date_modification')
        }),
    )

    readonly_fields = ['date_creation', 'date_modification']

    def get_fieldsets(self, request, obj=None):
        fieldsets = list(super().get_fieldsets(request, obj))
        additional_episode_indexes = sorted({
            int(match.group(1))
            for name in request.POST
            if (match := re.fullmatch(r'episode_(\d+)_titre', name))
        }) if request.method == 'POST' else []

        fieldsets.append((
            'Ajouter un épisode de mini-série',
            {
                'fields': (
                    'episode_titre',
                    'episode_video_file',
                    'episode_statut',
                    'episode_date_programmation',
                    'episode_date_sortie',
                    'episode_submit_button',
                ),
                'classes': ['mini-series-episode-fields'],
            },
        ))
        for index in additional_episode_indexes:
            prefix = f'episode_{index}_'
            fieldsets.append((
                'Ajouter un épisode de mini-série',
                {
                    'fields': tuple(
                        f'{prefix}{field}'
                        for field in (
                            'titre',
                            'video_file',
                            'statut',
                            'date_programmation',
                            'date_sortie',
                        )
                    ),
                    'classes': ['mini-series-episode-fields'],
                },
            ))
        if obj and obj.type_serie == 'mini_serie':
            fieldsets.append((
                'Épisodes de la mini-série',
                {'fields': ('mini_serie_episodes',)},
            ))
        return fieldsets

    @admin.display(description='Épisodes')
    def mini_serie_episodes(self, obj):
        episodes = Episode.objects.filter(
            saison__serie=obj,
        ).order_by('saison__numero', 'numero')
        episode_links = format_html_join(
            '',
            '<li><a href="{}">{}</a></li>',
            (
                (
                    reverse('admin:series_episode_change', args=(episode.pk,)),
                    str(episode),
                )
                for episode in episodes
            ),
        )
        if not episode_links:
            return 'Aucun épisode ajouté.'
        return format_html('<ul>{}</ul>', episode_links)

    readonly_fields = [
        'date_creation',
        'date_modification',
        'mini_serie_episodes',
        'episode_submit_button',
    ]

    @admin.display(description='')
    def episode_submit_button(self, obj):
        next_number = self.next_mini_episode_number(obj) + 1
        return format_html(
            '<button type="button" class="default mini-series-episode-submit" '
            'data-next-episode-number="{}">Ajouter l’épisode {}</button>',
            next_number,
            next_number,
        )

    def next_mini_episode_number(self, obj):
        if obj is None or obj.pk is None:
            return 1
        season = obj.saisons.order_by('numero').first()
        if season is None:
            return 1
        return (
            Episode.objects.filter(saison=season)
            .aggregate(max_numero=Max('numero'))['max_numero']
            or 0
        ) + 1

    def save_related(self, request, form, formsets, change):
        super().save_related(request, form, formsets, change)
        obj = form.instance
        if obj.type_serie == 'mini_serie':
            season = obj.saisons.order_by('numero').first()
            if season is None:
                season_status = (
                    obj.statut
                    if obj.statut in {'publie', 'programme'}
                    else 'brouillon'
                )
                season = Saison.objects.create(
                    serie=obj,
                    numero=1,
                    titre='Épisodes',
                    statut=season_status,
                    date_programmation=(
                        obj.date_programmation
                        if season_status == 'programme'
                        else None
                    ),
                )
            episode_indexes = [None]
            episode_indexes.extend(
                sorted({
                    int(match.group(1))
                    for field_name in form.cleaned_data
                    if (match := re.fullmatch(r'episode_(\d+)_titre', field_name))
                })
            )
            for index in episode_indexes:
                prefix = 'episode_' if index is None else f'episode_{index}_'
                episode_title = form.cleaned_data.get(f'{prefix}titre')
                if not episode_title:
                    continue
                next_number = (
                    Episode.objects.filter(saison=season)
                    .aggregate(max_numero=Max('numero'))['max_numero']
                    or 0
                ) + 1
                Episode.objects.create(
                    saison=season,
                    numero=next_number,
                    titre=episode_title,
                    description=form.cleaned_data.get(f'{prefix}description', ''),
                    video_file=form.cleaned_data[f'{prefix}video_file'],
                    statut=form.cleaned_data.get(f'{prefix}statut') or 'brouillon',
                    date_programmation=form.cleaned_data.get(
                        f'{prefix}date_programmation'
                    ),
                    date_sortie=form.cleaned_data.get(f'{prefix}date_sortie'),
                )

    def formfield_for_foreignkey(self, db_field, request, **kwargs):
        if db_field.name == 'createur':
            user_model = get_user_model()
            kwargs['queryset'] = user_model._default_manager.filter(
                is_active=True,
                is_staff=True,
            )
        return super().formfield_for_foreignkey(db_field, request, **kwargs)

    def formfield_for_manytomany(self, db_field, request, **kwargs):
        if db_field.name == 'genres':
            kwargs['queryset'] = Genre.objects.filter(
                nom__in=[value for value, _ in Genre.NOM_CHOICES]
            )
        return super().formfield_for_manytomany(db_field, request, **kwargs)


@admin.register(Saison)
class SaisonAdmin(ScheduledPublicationAdmin):
    list_display = ['serie', 'numero', 'titre', 'statut', 'date_sortie']
    list_filter = ['serie', 'statut', 'date_sortie', 'date_programmation']
    search_fields = ['serie__titre', 'titre']
    inlines = [EpisodeInline]
    date_hierarchy = 'date_sortie'

    fieldsets = (
        ('Informations de la saison', {
            'fields': ('serie', 'numero', 'titre', 'description')
        }),
        ('Publication', {
            'fields': ('statut', 'date_programmation', 'date_sortie')
        }),
    )

    def get_changeform_initial_data(self, request):
        initial = super().get_changeform_initial_data(request)
        serie_id = request.GET.get('serie')
        if serie_id:
            last_number = (
                Saison.objects.filter(serie_id=serie_id)
                .aggregate(max_numero=Max('numero'))['max_numero']
                or 0
            )
            initial['numero'] = last_number + 1
        return initial


@admin.register(Episode)
class EpisodeAdmin(ScheduledPublicationAdmin):
    list_display = ['titre', 'saison', 'numero', 'statut', 'duree', 'date_programmation']
    list_filter = ['statut', 'saison__serie', 'saison', 'date_programmation']
    search_fields = ['titre', 'description', 'saison__serie__titre']
    date_hierarchy = 'date_programmation'

    fieldsets = (
        ('Informations de l\'épisode', {
            'fields': ('saison', 'numero', 'titre', 'description')
        }),
        ('Fichiers vidéo', {
            'fields': ('video_file',)
        }),
        ('Publication', {
            'fields': ('statut', 'date_programmation', 'date_sortie')
        }),
        ('Métadonnées', {
            'fields': ('date_ajout',)
        }),
    )

    readonly_fields = ['date_ajout']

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
                        if field != 'description'
                    ),
                },
            )
            for name, options in fieldsets
        ]

    def get_form(self, request, obj=None, **kwargs):
        form = super().get_form(request, obj, **kwargs)
        season = None
        if obj:
            season = obj.saison
        elif request.GET.get('saison'):
            season = Saison.objects.filter(pk=request.GET['saison']).select_related(
                'serie'
            ).first()

        if season and season.serie.type_serie == 'mini_serie':
            form.base_fields['saison'].disabled = True
            form.base_fields['saison'].initial = season.pk
        return form

    def get_changeform_initial_data(self, request):
        initial = super().get_changeform_initial_data(request)
        season_id = request.GET.get('saison')
        if season_id:
            season = Saison.objects.get(pk=season_id)
            if season.serie.type_serie == 'mini_serie':
                initial['saison'] = season.pk
                initial['numero'] = (
                    season.episodes.aggregate(max_numero=Max('numero'))['max_numero']
                    or 0
                ) + 1
        return initial

    def response_add(self, request, obj, post_url_continue=None):
        if obj.saison.serie.type_serie == 'mini_serie':
            return HttpResponseRedirect(
                reverse('admin:series_serie_change', args=(obj.saison.serie_id,))
            )
        return super().response_add(request, obj, post_url_continue)

    def response_change(self, request, obj):
        if obj.saison.serie.type_serie == 'mini_serie':
            return HttpResponseRedirect(
                reverse('admin:series_serie_change', args=(obj.saison.serie_id,))
            )
        return super().response_change(request, obj)
