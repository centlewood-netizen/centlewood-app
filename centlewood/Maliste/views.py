from django.contrib.auth.decorators import login_required
from django.conf import settings
from django.db.models import Q
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, redirect
from django.views.decorators.http import require_http_methods

from centlewood.films.models import Film, Trailer
from centlewood.series.models import Episode, Saison, Serie
from centlewood.tendances.models import Tendance

from .models import PlaybackPosition, UserList


LIST_TYPES = {
    'film': ('film', Film),
    'serie': ('serie', Serie),
    'tendance': ('tendance', Tendance),
    'trailer': ('trailer', Trailer),
}

PLAYBACK_TYPES = {
    'film': ('film', Film),
    'serie': ('serie', Serie),
    'saison': ('saison', Saison),
    'episode': ('episode', Episode),
}


def _selected_content(content_type, content_id, content_types):
    selected = content_types.get(content_type.lower())
    if selected is None:
        return None, None
    field, model = selected
    return field, get_object_or_404(model, pk=content_id)


@login_required
def my_list(request):
    return _redirect_to_frontend(request, 'my-list')


@login_required
def continue_watching(request):
    return _redirect_to_frontend(request, 'continue-watching')


def _redirect_to_frontend(request, route):
    locale = request.path.strip('/').split('/', 1)[0]
    target_path = f'/{locale}/{route}/'
    query = request.GET.urlencode()
    if query:
        target_path = f'{target_path}?{query}'
    return redirect(f'{settings.FRONTEND_BASE_URL}{target_path}')


@login_required
@require_http_methods(['POST'])
def toggle_list(request, content_type, content_id):
    field, item = _selected_content(content_type, content_id, LIST_TYPES)
    if field is None:
        return JsonResponse({'success': False, 'error': 'Type de contenu invalide.'}, status=400)
    filters = {'utilisateur': request.user, field: item}
    existing = UserList.objects.filter(**filters).first()
    if existing:
        existing.delete()
        added = False
    else:
        UserList.objects.create(**filters)
        added = True
    return JsonResponse({'success': True, 'added': added})


@login_required
def check_in_list(request, content_type, content_id):
    field, item = _selected_content(content_type, content_id, LIST_TYPES)
    if field is None:
        return JsonResponse({'success': False, 'error': 'Type de contenu invalide.'}, status=400)
    exists = UserList.objects.filter(utilisateur=request.user, **{field: item}).exists()
    return JsonResponse({'success': True, 'in_list': exists})


@login_required
@require_http_methods(['POST'])
def update_playback_position(request):
    content_type = request.POST.get('content_type', '')
    content_id = request.POST.get('content_id')
    field, item = _selected_content(content_type, content_id, PLAYBACK_TYPES)
    if field is None:
        return JsonResponse({'success': False, 'error': 'Type de contenu invalide.'}, status=400)
    try:
        position = int(request.POST.get('position', '0'))
        duration = int(request.POST.get('duree_totale', '0'))
    except ValueError:
        return JsonResponse({'success': False, 'error': 'Position invalide.'}, status=400)
    if position < 0 or duration < 0:
        return JsonResponse({'success': False, 'error': 'Position invalide.'}, status=400)

    filters = {'utilisateur': request.user, field: item}
    PlaybackPosition.objects.update_or_create(
        **filters,
        defaults={'position': position, 'duree_totale': duration},
    )
    return JsonResponse({'success': True, 'position': position, 'duree_totale': duration})


@login_required
def get_playback_position(request, content_type, content_id):
    field, item = _selected_content(content_type, content_id, PLAYBACK_TYPES)
    if field is None:
        return JsonResponse({'success': False, 'error': 'Type de contenu invalide.'}, status=400)
    position = PlaybackPosition.objects.filter(
        utilisateur=request.user,
        **{field: item},
    ).first()
    return JsonResponse({
        'success': True,
        'position': position.position if position else 0,
        'duree_totale': position.duree_totale if position else 0,
    })
