import uuid

from django.core import signing
from django.db import transaction
from django.db.models import F
from django.utils import timezone

from abonnement.services import active_member_profile, update_profile_media_state
from .models import PlatformActivity, PlaybackSession

PLAYBACK_TOKEN_SALT = 'centlewood.analytics.playback'


class InvalidPlayback(Exception):
    pass


def record_platform_activity(*, action, request=None, user=None, target='', detail=''):
    meta = request.META if request is not None else {}
    return PlatformActivity.objects.create(
        user=user if getattr(user, 'is_authenticated', False) else None,
        action=action,
        target=target,
        detail=detail,
        ip_address=meta.get('REMOTE_ADDR') or None,
        user_agent=meta.get('HTTP_USER_AGENT', '')[:300],
    )


def create_playback_token(request, content_type, content_id):
    user = request.user if request.user.is_authenticated else None
    session_id = uuid.uuid4()
    token = signing.dumps({
        'content_type': content_type,
        'content_id': int(content_id),
        'user_id': user.pk if user else None,
        'session_id': str(session_id),
    }, salt=PLAYBACK_TOKEN_SALT, compress=True)
    return {'session_id': str(session_id), 'token': token}


def _validate_playback_token(request, payload, content_type, content_id, session_id):
    try:
        token_data = signing.loads(
            payload.get('token', ''),
            salt=PLAYBACK_TOKEN_SALT,
            max_age=6 * 60 * 60,
        )
    except signing.BadSignature as exc:
        raise InvalidPlayback('Jeton de lecture invalide ou expiré') from exc

    user = request.user if request.user.is_authenticated else None
    if (
        token_data.get('content_type') != content_type
        or token_data.get('content_id') != content_id
        or token_data.get('user_id') != (user.pk if user else None)
        or token_data.get('session_id') != str(session_id)
    ):
        raise InvalidPlayback('Jeton de lecture non autorisé pour ce contenu')


def _resolve_content(content_type, content_id):
    try:
        if content_type == 'film':
            from centlewood.films.models import Film

            item = Film.objects.only('pk', 'titre').get(pk=content_id)
            return item.pk, item.titre
        if content_type == 'trailer':
            from centlewood.films.models import Trailer

            item = Trailer.objects.select_related('film').get(pk=content_id)
            title = item.titre
            if item.film_id:
                title = f'{item.film.titre} — {title}'
            return item.pk, title[:240]
        if content_type == 'series':
            from centlewood.series.models import Episode

            item = Episode.objects.select_related('saison__serie').get(pk=content_id)
            title = f'{item.saison.serie.titre} — S{item.saison.numero:02d}E{item.numero:02d} {item.titre}'
            return item.pk, title[:240]
    except (ValueError, TypeError):
        raise InvalidPlayback('Identifiant de contenu invalide')
    except Exception as exc:
        if exc.__class__.__name__ == 'DoesNotExist':
            raise InvalidPlayback('Contenu introuvable')
        raise
    raise InvalidPlayback('Type de contenu invalide')


def _record_member_progress(request, content_type, content_id, position, duration):
    profile = active_member_profile(request)
    if profile is None:
        return
    if content_type == 'film':
        from centlewood.films.models import Film

        target = Film.objects.only('pk').get(pk=content_id)
    elif content_type == 'series':
        from centlewood.series.models import Episode

        target = Episode.objects.only('pk').get(pk=content_id)
    else:
        return
    update_profile_media_state(
        profile,
        'progress',
        target,
        position_seconds=position,
        duration_seconds=duration,
    )


@transaction.atomic
def record_playback_heartbeat(*, request, payload):
    content_type = payload.get('content_type', '')
    content_id = payload.get('content_id')
    try:
        content_id = int(content_id)
        session_id = uuid.UUID(str(payload.get('session_id', '')))
        sequence = max(0, int(payload.get('sequence', 0)))
        position = min(86_400, max(0, int(payload.get('position_seconds', 0))))
        duration = min(86_400, max(0, int(payload.get('duration_seconds', 0))))
        delta = min(45, max(0, int(payload.get('delta_seconds', 0))))
    except (ValueError, TypeError, AttributeError):
        raise InvalidPlayback('Paramètres de lecture invalides')

    content_id, content_title = _resolve_content(content_type, content_id)
    _validate_playback_token(request, payload, content_type, content_id, session_id)
    user = request.user if request.user.is_authenticated else None
    session, created = PlaybackSession.objects.select_for_update().get_or_create(
        session_id=session_id,
        defaults={
            'user': user,
            'content_type': content_type,
            'content_id': content_id,
            'content_title': content_title,
            'last_position_seconds': position,
            'last_heartbeat_sequence': sequence,
            'duration_seconds': duration,
        },
    )

    if session.content_type != content_type or session.content_id != content_id:
        raise InvalidPlayback('Cette session appartient à un autre contenu')
    if session.user_id and user and session.user_id != user.pk:
        raise InvalidPlayback('Cette session appartient à un autre utilisateur')

    if created:
        _record_member_progress(request, content_type, content_id, position, duration)
        return session

    if sequence <= session.last_heartbeat_sequence:
        return session

    now = timezone.now()
    elapsed_seconds = max(0, int((now - session.last_heartbeat_at).total_seconds()))
    delta = min(delta, elapsed_seconds, 45)
    session.last_position_seconds = position
    session.last_heartbeat_sequence = sequence
    session.last_heartbeat_at = now
    session.duration_seconds = max(session.duration_seconds, duration)
    session.completed = session.completed or bool(payload.get('ended')) or (
        session.duration_seconds > 0 and position >= session.duration_seconds * 0.9
    )
    session.watched_seconds = F('watched_seconds') + delta
    if session.user_id is None and user:
        session.user = user
    session.save(update_fields=[
        'last_position_seconds',
        'last_heartbeat_sequence',
        'last_heartbeat_at',
        'duration_seconds',
        'completed',
        'watched_seconds',
        'user',
    ])
    session.refresh_from_db(fields=['watched_seconds'])
    _record_member_progress(request, content_type, content_id, position, duration)
    return session