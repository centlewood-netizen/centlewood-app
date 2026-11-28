from datetime import timedelta

from django.db.models import Q
from django_filters import rest_framework as filters
from django.utils import timezone

from centlewood.series.models import Genre, Serie


class SerieFilter(filters.FilterSet):
    genre = filters.CharFilter(method='filter_genre')
    type_serie = filters.ChoiceFilter(choices=Serie.TYPE_SERIE_CHOICES)
    q = filters.CharFilter(method='filter_search')
    category = filters.ChoiceFilter(
        choices=(('tendance', 'Trending'), ('nouveau', 'New')),
        method='filter_category',
    )

    class Meta:
        model = Serie
        fields = ('genre', 'type_serie', 'q', 'category')

    def filter_search(self, queryset, name, value):
        query = value.strip()
        if not query:
            return queryset
        return queryset.filter(
            Q(titre__icontains=query)
            | Q(description__icontains=query)
            | Q(saisons__episodes__titre__icontains=query)
        ).distinct()

    def filter_category(self, queryset, name, value):
        if value == 'tendance':
            return queryset.filter(est_tendance=True)
        if value == 'nouveau':
            return queryset.filter(date_creation__gte=timezone.now() - timedelta(days=30))
        return queryset

    def filter_genre(self, queryset, name, value):
        requested = value.strip().casefold()
        if not requested:
            return queryset

        genre_ids = []
        for genre in Genre.objects.all():
            candidates = {
                genre.nom.casefold(),
                genre.icone.casefold(),
                genre.get_nom_display().casefold(),
                f'{genre.icone} {genre.get_nom_display()}'.casefold(),
            }
            if requested in candidates:
                genre_ids.append(genre.pk)

        if not genre_ids:
            return queryset.none()
        return queryset.filter(genres__in=genre_ids).distinct()
