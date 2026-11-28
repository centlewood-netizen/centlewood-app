from django.contrib.auth.decorators import login_required
from django.conf import settings
from django.db.models import F
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, redirect
from django.views.decorators.http import require_POST

from .models import Tendance, TendanceEpisode, TendanceLike, TendanceVue


def _redirect_to_frontend(request, path):
    query = request.GET.urlencode()
    if query:
        path = f'{path}?{query}'
    return redirect(f'{settings.FRONTEND_BASE_URL}{path}')


def tendance_list(request):
    locale = request.path.strip('/').split('/', 1)[0]
    return _redirect_to_frontend(request, f'/{locale}/trends/')


def tendances_list(request):
    return tendance_list(request)


@login_required
def tendances_dashboard(request):
    locale = request.path.strip('/').split('/', 1)[0]
    return _redirect_to_frontend(request, f'/{locale}/dashboard/trends/')


@require_POST
def increment_views(request, episode_id):
    episode = get_object_or_404(TendanceEpisode, pk=episode_id)
    TendanceEpisode.objects.filter(pk=episode.pk).update(vues=F('vues') + 1)
    TendanceVue.objects.create(
        utilisateur=request.user if request.user.is_authenticated else None,
        tendance=episode.saison.tendance,
        episode=episode,
        ip_address=request.META.get('REMOTE_ADDR') or None,
    )
    episode.refresh_from_db(fields=['vues'])
    return JsonResponse({'success': True, 'views': episode.vues})


@require_POST
def toggle_like(request, tendance_id=None, episode_id=None):
    if not request.user.is_authenticated:
        return JsonResponse({'success': False, 'error': 'Authentification requise'}, status=401)

    if episode_id is not None:
        episode = get_object_or_404(TendanceEpisode, pk=episode_id)
        filters = {'utilisateur': request.user, 'episode': episode}
        target = episode
    elif tendance_id is not None:
        target = get_object_or_404(Tendance, pk=tendance_id)
        filters = {'utilisateur': request.user, 'tendance': target, 'episode__isnull': True}
    else:
        return JsonResponse({'success': False, 'error': 'Contenu manquant'}, status=400)

    like = TendanceLike.objects.filter(**filters).first()
    if like:
        like.delete()
        target_model = Tendance if isinstance(target, Tendance) else TendanceEpisode
        target_model.objects.filter(pk=target.pk).update(likes=F('likes') - 1)
        liked = False
    else:
        TendanceLike.objects.create(**filters)
        target_model = Tendance if isinstance(target, Tendance) else TendanceEpisode
        target_model.objects.filter(pk=target.pk).update(likes=F('likes') + 1)
        liked = True
    target.refresh_from_db(fields=['likes'])
    return JsonResponse({'success': True, 'liked': liked, 'likes': target.likes})


def tendance_detail(request, slug):
    locale = request.path.strip('/').split('/', 1)[0]
    return _redirect_to_frontend(request, f'/{locale}/trends/{slug}/')


def tendance_galerie(request, slug):
    locale = request.path.strip('/').split('/', 1)[0]
    return _redirect_to_frontend(request, f'/{locale}/trends/{slug}/')


def tendance_watch(request, slug, episode_id=None):
    locale = request.path.strip('/').split('/', 1)[0]
    path = f'/{locale}/trends/{slug}/watch/'
    if episode_id is not None:
        path += f'{episode_id}/'
    return _redirect_to_frontend(request, path)
