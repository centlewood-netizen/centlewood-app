from datetime import timedelta

from django.contrib.admin.models import ADDITION, CHANGE, DELETION, LogEntry
from django.contrib.auth import get_user_model
from django.core.paginator import Paginator
from django.db.models import Case, CharField, Count, F, GenericIPAddressField, Q, Sum, Value, When
from django.db.models.functions import Cast, Concat, ExtractHour, TruncDate, TruncMonth, TruncWeek
from django.utils import timezone
from rest_framework.decorators import api_view, permission_classes
from rest_framework.response import Response

from centlewood.api.permissions import IsSuperUser

from abonnement.models import Abonnement, PaymentAttempt, Subscription
from centlewood.actualite.models import Post
from centlewood.films.models import Episode as FilmEpisode, Film, FilmPart, Trailer
from centlewood.series.models import Episode as SeriesEpisode, Serie
from centlewood.tendances.models import Tendance, TendanceEpisode, TendanceVue
from .models import PlatformActivity, PlaybackSession, SubscriberProfileData

User = get_user_model()


PERIODS = {
    'week': (7, '7 derniers jours', TruncDate),
    'month': (30, '30 derniers jours', TruncWeek),
    'year': (365, '12 derniers mois', TruncMonth),
}


def _timeline_buckets(period, start, now):
    first = start.date()
    last = now.date()
    if period == 'week':
        cursor = first
        step = timedelta(days=1)
    elif period == 'month':
        cursor = first - timedelta(days=first.weekday())
        step = timedelta(days=7)
    else:
        cursor = first.replace(day=1)
        step = None
    buckets = []
    while cursor <= last:
        buckets.append(cursor)
        if period == 'year':
            cursor = cursor.replace(day=28) + timedelta(days=4)
            cursor = cursor.replace(day=1)
        else:
            cursor += step
    return buckets


def _bucket_date(value):
    return value.date() if hasattr(value, 'date') else value


def _catalog_and_subscription_analytics(start, now, period, bucket_function):
    """Return catalog-wide detail and subscription/payment metrics for the selected window."""
    catalog = {
        'films': Film.objects.count(),
        'film_parts': FilmPart.objects.count(),
        'trailers': Trailer.objects.count(),
        'series': Serie.objects.count(),
        'series_episodes': SeriesEpisode.objects.count(),
        'film_episodes': FilmEpisode.objects.count(),
        'trends': Tendance.objects.count(),
        'trend_episodes': TendanceEpisode.objects.count(),
        'news_posts': Post.objects.count(),
    }

    session_rows = PlaybackSession.objects.filter(started_at__gte=start, started_at__lt=now).values(
        'content_type', 'content_id',
    ).annotate(views=Count('pk'), watch_seconds=Sum('watched_seconds'), completions=Count('pk', filter=Q(completed=True)))
    session_metrics = {(row['content_type'], row['content_id']): row for row in session_rows}
    details = []

    for film in Film.objects.all().only('pk', 'titre', 'est_publie', 'date_ajout').iterator():
        metric = session_metrics.get(('film', film.pk), {})
        details.append({'id': film.pk, 'type': 'Film', 'title': film.titre, 'status': 'Publié' if film.est_publie else 'Non publié', 'views': metric.get('views', 0), 'watch_seconds': metric.get('watch_seconds') or 0, 'completions': metric.get('completions', 0), 'interactions': 0, 'created_at': film.date_ajout})
    for part in FilmPart.objects.select_related('film').only('pk', 'titre', 'ordre', 'est_publie', 'film__titre').iterator():
        details.append({'id': part.pk, 'type': 'Partie de film', 'title': f'{part.film.titre} · Partie {part.ordre}' + (f' · {part.titre}' if part.titre else ''), 'status': 'Publié' if part.est_publie else 'Non publié', 'views': 0, 'watch_seconds': 0, 'completions': 0, 'interactions': 0, 'created_at': part.date_ajout})
    for episode in FilmEpisode.objects.select_related('saison__serie').only('pk', 'titre', 'saison__serie__titre').iterator():
        metric = session_metrics.get(('series', episode.pk), {})
        details.append({'id': episode.pk, 'type': 'Épisode vidéo', 'title': f'{episode.saison.serie.titre} · {episode.titre}', 'status': 'Catalogue', 'views': metric.get('views', 0), 'watch_seconds': metric.get('watch_seconds') or 0, 'completions': metric.get('completions', 0), 'interactions': 0, 'created_at': None})

    episodes = list(SeriesEpisode.objects.select_related('saison__serie').only('pk', 'titre', 'statut', 'date_ajout', 'saison__serie__id', 'saison__serie__titre'))
    series_totals = {}
    for episode in episodes:
        metric = session_metrics.get(('series', episode.pk), {})
        series_id = episode.saison.serie_id
        totals = series_totals.setdefault(series_id, {'views': 0, 'watch_seconds': 0, 'completions': 0})
        for key in totals:
            totals[key] += metric.get(key, 0) or 0
        details.append({'id': episode.pk, 'type': 'Épisode', 'title': f'{episode.saison.serie.titre} · {episode.titre}', 'status': episode.statut, 'views': metric.get('views', 0), 'watch_seconds': metric.get('watch_seconds') or 0, 'completions': metric.get('completions', 0), 'interactions': 0, 'created_at': episode.date_ajout})
    for serie in Serie.objects.all().only('pk', 'titre', 'statut', 'date_creation').iterator():
        metric = series_totals.get(serie.pk, {})
        details.append({'id': serie.pk, 'type': 'Série', 'title': serie.titre, 'status': serie.statut, 'views': metric.get('views', 0), 'watch_seconds': metric.get('watch_seconds', 0), 'completions': metric.get('completions', 0), 'interactions': 0, 'created_at': serie.date_creation})

    for trailer in Trailer.objects.select_related('film').only('pk', 'titre', 'film__titre').iterator():
        metric = session_metrics.get(('trailer', trailer.pk), {})
        details.append({'id': trailer.pk, 'type': 'Bande-annonce', 'title': trailer.titre, 'status': 'Publié', 'views': metric.get('views', 0), 'watch_seconds': metric.get('watch_seconds') or 0, 'completions': metric.get('completions', 0), 'interactions': 0, 'created_at': None})

    trend_views = TendanceVue.objects.filter(date_vue__gte=start, date_vue__lt=now).values('tendance_id').annotate(views=Count('pk'), watch_seconds=Sum('duree_visionnage'))
    trend_view_map = {row['tendance_id']: row for row in trend_views if row['tendance_id']}
    episode_views = TendanceVue.objects.filter(date_vue__gte=start, date_vue__lt=now).values('episode_id').annotate(views=Count('pk'), watch_seconds=Sum('duree_visionnage'))
    episode_view_map = {row['episode_id']: row for row in episode_views if row['episode_id']}
    for trend in Tendance.objects.all().only('pk', 'titre', 'statut', 'date_creation', 'likes').iterator():
        metric = trend_view_map.get(trend.pk, {})
        details.append({'id': trend.pk, 'type': 'Tendance', 'title': trend.titre, 'status': trend.statut, 'views': metric.get('views', 0), 'watch_seconds': metric.get('watch_seconds') or 0, 'completions': 0, 'interactions': trend.likes, 'created_at': trend.date_creation})
    for episode in TendanceEpisode.objects.select_related('saison__tendance').only('pk', 'titre', 'statut', 'date_ajout', 'likes', 'saison__tendance__titre').iterator():
        metric = episode_view_map.get(episode.pk, {})
        details.append({'id': episode.pk, 'type': 'Épisode tendance', 'title': f'{episode.saison.tendance.titre} · {episode.titre}', 'status': episode.statut, 'views': metric.get('views', 0), 'watch_seconds': metric.get('watch_seconds') or 0, 'completions': 0, 'interactions': episode.likes, 'created_at': episode.date_ajout})

    for post in Post.objects.annotate(like_count=Count('likes', distinct=True), comment_count=Count('comments', distinct=True)).only('pk', 'title', 'created_at').iterator():
        details.append({'id': post.pk, 'type': 'Actualité', 'title': post.title or f'Publication {post.pk}', 'status': 'Publié', 'views': 0, 'watch_seconds': 0, 'completions': 0, 'interactions': post.like_count + post.comment_count, 'created_at': post.created_at})
    details.sort(key=lambda row: (row['views'], row['interactions'], row['title'].lower()), reverse=True)

    payment_qs = PaymentAttempt.objects.filter(created_at__gte=start, created_at__lt=now)
    successful = payment_qs.filter(status='successful')
    subscription_records = Subscription.objects.filter(created_at__gte=start, created_at__lt=now)
    plan_rows = list(Subscription.objects.values('plan_type').annotate(total=Count('pk')).order_by('plan_type'))
    plan_labels = dict(Subscription.PLAN_CHOICES)
    provider_rows = list(successful.values('provider').annotate(total=Count('pk'), simulated_amount=Sum('amount')).order_by('provider'))
    sub_rows = subscription_records.annotate(bucket=bucket_function('created_at')).values('bucket').annotate(total=Count('pk')).order_by('bucket')
    paid_rows = successful.filter(paid_at__isnull=False).annotate(bucket=bucket_function('paid_at')).values('bucket').annotate(total=Count('pk')).order_by('bucket')
    subscription_counts = {}
    payment_counts = {}
    for row in sub_rows:
        subscription_counts[_bucket_date(row['bucket'])] = row['total']
    for row in paid_rows:
        payment_counts[_bucket_date(row['bucket'])] = row['total']
    content_counts = {}
    for model, date_field in ((Film, 'date_ajout'), (Serie, 'date_creation'), (Tendance, 'date_creation'), (Post, 'created_at'), (SeriesEpisode, 'date_ajout'), (TendanceEpisode, 'date_ajout'), (Trailer, 'date_ajout')):
        rows = model.objects.filter(**{f'{date_field}__gte': start, f'{date_field}__lt': now}).annotate(bucket=bucket_function(date_field)).values('bucket').annotate(total=Count('pk'))
        for row in rows:
            bucket = _bucket_date(row['bucket'])
            content_counts[bucket] = content_counts.get(bucket, 0) + row['total']
    all_buckets = _timeline_buckets(period, start, now)
    format_bucket = lambda value: value.strftime('%d/%m' if period != 'year' else '%b %Y')
    timeline_labels = [format_bucket(value) for value in all_buckets]
    paid_all_time = PaymentAttempt.objects.filter(status='successful').aggregate(total=Sum('amount'))['total'] or 0
    recent_payments = list(payment_qs.select_related('user').order_by('-created_at').values(
        'id', 'user__username', 'user__email', 'provider', 'plan_type', 'status', 'amount', 'currency', 'created_at', 'paid_at', 'provider_transaction_id',
    ))
    recent_subscriptions = list(subscription_records.select_related('user').order_by('-created_at').values(
        'id', 'user__username', 'plan_type', 'status', 'max_screens', 'max_profiles', 'start_date', 'end_date', 'created_at',
    ))
    return {
        'catalog': catalog,
        'content_details': details,
        'subscriptions': {
            'total': Subscription.objects.count(),
            'legacy_total': Abonnement.objects.count(),
            'created_in_period': subscription_records.count(),
            'active': Subscription.objects.filter(status='active', end_date__gt=now).count(),
            'legacy_active': Abonnement.objects.filter(is_active=True).filter(Q(expires_at__isnull=True) | Q(expires_at__gt=now)).count(),
            'expired': Subscription.objects.filter(status='expired').count() + Subscription.objects.filter(status='active', end_date__lte=now).count(),
            'canceled': Subscription.objects.filter(status='canceled').count(),
            'payments_successful': successful.count(),
            'payments_failed': payment_qs.filter(status='failed').count(),
            'payments_pending': payment_qs.filter(status='pending').count(),
            'simulated_amount': str(paid_all_time),
            'simulated_amount_period': str(successful.aggregate(total=Sum('amount'))['total'] or 0),
            'by_plan': [{'label': plan_labels.get(row['plan_type'], row['plan_type']), 'plan': row['plan_type'], 'total': row['total']} for row in plan_rows],
            'by_provider': [{'provider': row['provider'], 'successful': row['total'], 'simulated_amount': str(row['simulated_amount'] or 0)} for row in provider_rows],
            'labels': timeline_labels,
            'created_data': [subscription_counts.get(bucket, 0) for bucket in all_buckets],
            'paid_data': [payment_counts.get(bucket, 0) for bucket in all_buckets],
            'content_labels': timeline_labels,
            'content_created_data': [content_counts.get(bucket, 0) for bucket in all_buckets],
            'recent_payments': recent_payments,
            'recent_subscriptions': recent_subscriptions,
        },
        'content_activity': {'labels': timeline_labels, 'created_data': [content_counts.get(bucket, 0) for bucket in all_buckets]},
    }


@api_view(['GET'])
@permission_classes([IsSuperUser])
def dashboard(request):
    period = request.GET.get('period', 'week')
    if period not in PERIODS:
        period = 'week'

    days, period_label, bucket_function = PERIODS[period]
    now = timezone.now()
    start = now - timedelta(days=days)
    previous_start = start - timedelta(days=days)
    sessions = PlaybackSession.objects.filter(started_at__gte=start, started_at__lt=now)

    chart_rows = sessions.annotate(bucket=bucket_function('started_at')).values(
        'bucket', 'content_type'
    ).annotate(views=Count('pk'), watched_seconds=Sum('watched_seconds')).order_by('bucket')

    grouped = {}
    for row in chart_rows:
        bucket = row['bucket']
        if hasattr(bucket, 'date'):
            bucket = bucket.date()
        grouped.setdefault(bucket, {})[row['content_type']] = row

    timeline_buckets = _timeline_buckets(period, start, now)
    labels = [bucket.strftime('%d/%m' if period != 'year' else '%b %Y') for bucket in timeline_buckets]
    colors = {'film': '#e50914', 'series': '#3978e8', 'trailer': '#d4a900'}
    type_labels = dict(PlaybackSession.CONTENT_TYPES)
    datasets = []
    watch_datasets = []
    for content_type, label in PlaybackSession.CONTENT_TYPES:
        datasets.append({
            'label': label,
            'data': [grouped.get(bucket, {}).get(content_type, {}).get('views', 0) for bucket in timeline_buckets],
            'borderColor': colors[content_type],
            'backgroundColor': colors[content_type],
            'tension': 0.3,
        })
        watch_datasets.append({
            'label': label,
            'data': [round(grouped.get(bucket, {}).get(content_type, {}).get('watched_seconds', 0) / 3600, 2) for bucket in timeline_buckets],
            'borderColor': colors[content_type],
            'backgroundColor': colors[content_type],
            'tension': 0.3,
        })

    total_views = sessions.count()
    watched_seconds = sessions.aggregate(total=Sum('watched_seconds'))['total'] or 0
    active_viewers = sessions.filter(user__isnull=False).values('user_id').distinct().count()
    previous_users = PlaybackSession.objects.filter(
        started_at__gte=previous_start,
        started_at__lt=start,
        user__isnull=False,
    ).values('user_id').distinct()
    previous_viewers = previous_users.count()
    returning_viewers = sessions.filter(user_id__in=previous_users).values('user_id').distinct().count()
    retention_rate = round(returning_viewers * 100 / previous_viewers, 1) if previous_viewers else None

    top_week = PlaybackSession.objects.filter(
        started_at__gte=now - timedelta(days=7),
        content_type__in=['film', 'trailer'],
    ).values(
        'content_type', 'content_id', 'content_title'
    ).annotate(views=Count('pk'), watched_seconds=Sum('watched_seconds')).order_by('-views')[:8]
    top_week = [{**row, 'type_label': type_labels.get(row['content_type'], row['content_type'])} for row in top_week]

    hours = {row['hour']: row['views'] for row in sessions.annotate(
        hour=ExtractHour('started_at')
    ).values('hour').annotate(views=Count('pk'))}
    peak_hour = max(hours, key=hours.get) if hours else None

    demographics = SubscriberProfileData.objects.filter(
        analytics_consent=True,
        user__abonnements__is_active=True,
    ).filter(
        Q(user__abonnements__expires_at__isnull=True)
        | Q(user__abonnements__expires_at__gt=now)
    ).distinct()
    gender_rows = demographics.exclude(gender='').values('gender').annotate(total=Count('pk', distinct=True)).order_by('-total')
    country_rows = demographics.exclude(country='').values('country').annotate(total=Count('pk', distinct=True)).order_by('-total')[:8]
    paid_plan_users = Subscription.objects.filter(status='active', end_date__gt=now).values('user_id')
    legacy_subscribers = Abonnement.objects.filter(is_active=True).filter(
        Q(expires_at__isnull=True) | Q(expires_at__gt=now)
    ).exclude(user_id__in=paid_plan_users).values('user_id').distinct().count()
    active_subscribers = paid_plan_users.distinct().count() + legacy_subscribers

    chart_data = {
        'labels': labels,
        'datasets': datasets,
        'watchDatasets': watch_datasets,
        'hourLabels': [f'{hour:02d}:00' for hour in range(24)],
        'hourData': [hours.get(hour, 0) for hour in range(24)],
        'genderLabels': [dict(SubscriberProfileData.GENDER_CHOICES).get(row['gender'], row['gender']) for row in gender_rows],
        'genderData': [row['total'] for row in gender_rows],
        'countryLabels': [row['country'] for row in country_rows],
        'countryData': [row['total'] for row in country_rows],
    }
    context = {
        'period': period,
        'period_label': period_label,
        'total_views': total_views,
        'watch_hours': round(watched_seconds / 3600, 1),
        'active_viewers': active_viewers,
        'active_subscribers': active_subscribers,
        'retention_rate': retention_rate,
        'peak_hour': f'{peak_hour:02d}:00' if peak_hour is not None else '—',
        'top_week': top_week,
        'gender_rows': list(gender_rows),
        'country_rows': list(country_rows),
        'chart_data': chart_data,
    }
    context.update(_catalog_and_subscription_analytics(start, now, period, bucket_function))
    return Response(context)


@api_view(['GET'])
@permission_classes([IsSuperUser])
def activity_logs(request):
    category = request.GET.get('type', 'all')
    if category not in {'all', 'security', 'admin', 'playback'}:
        category = 'all'
    query = request.GET.get('q', '').strip()[:120]

    security_actions = ['login_success', 'login_failed', 'logout', 'profile_updated']
    action_labels = Case(
        When(action='login_success', then=Value('Connexion réussie')),
        When(action='login_failed', then=Value('Échec de connexion')),
        When(action='logout', then=Value('Déconnexion')),
        When(action='profile_updated', then=Value('Profil modifié')),
        default=Value('Action de plateforme'),
        output_field=CharField(max_length=40),
    )

    querysets = []
    if category in {'all', 'admin'}:
        admin_records = LogEntry.objects.all()
        if query:
            admin_records = admin_records.filter(
                Q(object_repr__icontains=query)
                | Q(change_message__icontains=query)
                | Q(user__username__icontains=query)
                | Q(user__email__icontains=query)
            )
        admin_records = admin_records.annotate(
            event_at=F('action_time'),
            actor_id=F('user_id'),
            category_label=Value('Administration', output_field=CharField(max_length=30)),
            action_label=Case(
                When(action_flag=ADDITION, then=Value('Ajout')),
                When(action_flag=CHANGE, then=Value('Modification')),
                When(action_flag=DELETION, then=Value('Suppression')),
                default=Value('Action'),
                output_field=CharField(max_length=20),
            ),
            target_label=F('object_repr'),
            details_label=F('change_message'),
            ip_label=Value(None, output_field=GenericIPAddressField(null=True)),
        ).values('event_at', 'actor_id', 'category_label', 'action_label', 'target_label', 'details_label', 'ip_label')
        querysets.append(admin_records)

    if category in {'all', 'security'}:
        activity_records = PlatformActivity.objects.all()
        if category == 'security':
            activity_records = activity_records.filter(action__in=security_actions)
        if query:
            activity_records = activity_records.filter(
                Q(target__icontains=query)
                | Q(detail__icontains=query)
                | Q(user__username__icontains=query)
                | Q(user__email__icontains=query)
            )
        activity_records = activity_records.annotate(
            event_at=F('created_at'),
            actor_id=F('user_id'),
            category_label=Case(
                When(action__in=security_actions, then=Value('Sécurité')),
                default=Value('Plateforme'),
                output_field=CharField(max_length=20),
            ),
            action_label=action_labels,
            target_label=F('target'),
            details_label=F('detail'),
            ip_label=F('ip_address'),
        ).values('event_at', 'actor_id', 'category_label', 'action_label', 'target_label', 'details_label', 'ip_label')
        querysets.append(activity_records)

    if category in {'all', 'playback'}:
        playback_records = PlaybackSession.objects.all()
        if query:
            playback_records = playback_records.filter(
                Q(content_title__icontains=query)
                | Q(user__username__icontains=query)
                | Q(user__email__icontains=query)
            )
        playback_records = playback_records.annotate(
            event_at=F('started_at'),
            actor_id=F('user_id'),
            category_label=Value('Lecture', output_field=CharField(max_length=20)),
            action_label=Value('Session de visionnage', output_field=CharField(max_length=40)),
            target_label=F('content_title'),
            details_label=Concat(Cast(F('watched_seconds'), CharField()), Value(' s regardées')),
            ip_label=Value(None, output_field=GenericIPAddressField(null=True)),
        ).values('event_at', 'actor_id', 'category_label', 'action_label', 'target_label', 'details_label', 'ip_label')
        querysets.append(playback_records)

    querysets = [queryset.order_by() for queryset in querysets]
    records = querysets[0].union(*querysets[1:], all=True).order_by('-event_at')
    paginator = Paginator(records, 30)
    page_obj = paginator.get_page(request.GET.get('page'))
    actor_ids = {row['actor_id'] for row in page_obj.object_list if row['actor_id']}
    actors = User.objects.in_bulk(actor_ids)
    rows = [
        {
            'created_at': row['event_at'],
            'category': row['category_label'],
            'action': row['action_label'],
            'actor': (
                {
                    'username': actors[row['actor_id']].get_username(),
                    'email': actors[row['actor_id']].email,
                }
                if row['actor_id'] in actors else None
            ),
            'target': row['target_label'],
            'detail': row['details_label'],
            'ip_address': row['ip_label'],
        }
        for row in page_obj.object_list
    ]

    return Response({
        'category': category,
        'query': query,
        'page': page_obj.number,
        'pages': paginator.num_pages,
        'count': paginator.count,
        'rows': rows,
    })

