# films/views.py
import logging

from django.conf import settings
from django.shortcuts import redirect, get_object_or_404
from django.http import HttpResponse, JsonResponse, Http404
from django.db.models import Q
from django.contrib.auth.decorators import login_required
from elasticsearch import ApiError, ConnectionError as ElasticsearchConnectionError
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework import status
from centlewood.analytics.services import create_playback_token
from centlewood.tendances.models import TendanceTrailer
from .documents import FilmDocument
from .models import Film, Trailer, Serie, WatchHistory, FilmPart, FilmPartWatchHistory


logger = logging.getLogger(__name__)


def _redirect_to_frontend(request, path=None):
    target_path = path or request.path
    query = request.GET.urlencode()
    if query:
        target_path = f'{target_path}?{query}'
    return redirect(f'{settings.FRONTEND_BASE_URL}{target_path}')


def index(request):
    """Keep the legacy URL while serving the homepage from Next.js."""
    return _redirect_to_frontend(request)


def dashboard(request):
    """Keep the legacy URL while serving the dashboard from Next.js."""
    return _redirect_to_frontend(request)


def films_list(request):
    """Keep the legacy catalog URL while serving films from Next.js."""
    return _redirect_to_frontend(request)


@api_view(['GET'])
@permission_classes([AllowAny])
def search_films_api(request):
    query = request.query_params.get('q', '').strip()[:100]
    if not query:
        return Response({'results': []})

    try:
        hits = FilmDocument.search().filter('term', est_publie=True).query(
            'multi_match',
            query=query,
            fields=['titre^3', 'description', 'synopsis', 'realisateur', 'acteurs'],
            fuzziness='AUTO',
        )[:20].execute()
    except (ElasticsearchConnectionError, ApiError):
        logger.exception(
            'Elasticsearch film search failed; falling back to the database.'
        )
        matching_films = Film.objects.filter(est_publie=True).filter(
            Q(titre__icontains=query)
            | Q(description__icontains=query)
            | Q(synopsis__icontains=query)
            | Q(realisateur__icontains=query)
            | Q(acteurs__icontains=query)
        )[:20]
        return Response({
            'results': [
                {
                    'slug': film.slug,
                    'titre': film.titre,
                    'description': film.description,
                    'categorie': film.categorie,
                }
                for film in matching_films
            ]
        })

    return Response({
        'results': [
            {
                'slug': hit.slug,
                'titre': hit.titre,
                'description': hit.description,
                'categorie': hit.categorie,
            }
            for hit in hits
        ]
    })


def film_detail(request, slug):
    """Keep the legacy URL while serving film details from Next.js."""
    return _redirect_to_frontend(request)


def watch_film(request, slug):
    """Keep the legacy player URL while serving playback from Next.js."""
    return _redirect_to_frontend(request)


def trailers_list(request):
    """Keep the legacy trailer catalog URL while serving it from Next.js."""
    return _redirect_to_frontend(request)


def watch_trailer(request, trailer_id):
    """Keep the legacy trailer player URL while serving it from Next.js."""
    locale_prefix = request.path.strip('/').split('/', 1)[0]
    return _redirect_to_frontend(
        request,
        f'/{locale_prefix}/trailers/?play={trailer_id}',
    )


@login_required
def save_watch_position(request):
    """Enregistre la position de lecture d'une vidéo (API AJAX)."""
    if request.method == 'POST':
        film_id = request.POST.get('film_id')
        partie = request.POST.get('partie')
        position_secondes = request.POST.get('position_secondes', 0)
        duree_totale = request.POST.get('duree_totale', 0)

        try:
            position_secondes = int(position_secondes)
            duree_totale = int(duree_totale)

            if film_id:
                film = get_object_or_404(Film, id=film_id)

                if partie:  # Si c'est une partie spécifique
                    partie_obj = get_object_or_404(FilmPart, film=film, ordre=partie)
                    watch_history, created = FilmPartWatchHistory.objects.get_or_create(
                        user=request.user,
                        film_part=partie_obj,
                        defaults={'duree_totale': duree_totale}
                    )
                else:  # Position pour le film principal
                    watch_history, created = WatchHistory.objects.get_or_create(
                        user=request.user,
                        film=film,
                        defaults={'duree_totale': duree_totale}
                    )

                watch_history.position_secondes = position_secondes
                watch_history.duree_totale = duree_totale
                watch_history.save()

                return JsonResponse({
                    'success': True,
                    'position': position_secondes,
                    'duree': duree_totale,
                    'pourcentage': watch_history.pourcentage_regarde()
                })
        except Exception as e:
            return JsonResponse({'success': False, 'error': str(e)}, status=400)

    return JsonResponse({'success': False, 'error': 'Invalid request'}, status=400)


@login_required
def get_watch_position(request):
    """Récupère la position de lecture précédente pour un film ou une partie (API AJAX)."""
    film_id = request.GET.get('film_id')
    partie = request.GET.get('partie')

    if not film_id:
        return JsonResponse({'success': False, 'error': 'Missing film_id'}, status=400)

    try:
        film = get_object_or_404(Film, id=film_id)

        if partie:  # Position pour une partie spécifique
            partie_obj = get_object_or_404(FilmPart, film=film, ordre=partie)
            watch_history = FilmPartWatchHistory.objects.get(user=request.user, film_part=partie_obj)
        else:  # Position pour le film principal
            watch_history = WatchHistory.objects.get(user=request.user, film=film)

        return JsonResponse({
            'success': True,
            'position_secondes': watch_history.position_secondes,
            'duree_totale': watch_history.duree_totale,
            'pourcentage': watch_history.pourcentage_regarde()
        })
    except (WatchHistory.DoesNotExist, FilmPartWatchHistory.DoesNotExist):
        return JsonResponse({
            'success': True,
            'position_secondes': 0,
            'duree_totale': 0,
            'pourcentage': 0
        })
    except Exception as e:
        return JsonResponse({'success': False, 'error': str(e)}, status=400)
