from datetime import timedelta

from django.contrib.admin.models import ADDITION, CHANGE, DELETION, LogEntry
from django.contrib.auth import get_user_model
from django.core.paginator import Paginator
from django.db.models import Case, CharField, Count, F, GenericIPAddressField, Q, Sum, Value, When
from django.db.models.functions import Cast, Concat, ExtractHour, TruncDate, TruncMonth, TruncWeek
from django.utils import timezone
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import IsAdminUser
from rest_framework.response import Response

from abonnement.models import Abonnement, Subscription
from .models import PlatformActivity, PlaybackSession, SubscriberProfileData

User = get_user_model()


PERIODS = {
    'week': (7, '7 derniers jours', TruncDate),
    'month': (30, '30 derniers jours', TruncWeek),
    'year': (365, '12 derniers mois', TruncMonth),
}


@api_view(['GET'])
@permission_classes([IsAdminUser])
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

    labels = [bucket.strftime('%d/%m' if period != 'year' else '%b %Y') for bucket in grouped]
    colors = {'film': '#e50914', 'series': '#20242b', 'trailer': '#ffd100'}
    type_labels = dict(PlaybackSession.CONTENT_TYPES)
    datasets = []
    watch_datasets = []
    for content_type, label in PlaybackSession.CONTENT_TYPES:
        datasets.append({
            'label': label,
            'data': [grouped[bucket].get(content_type, {}).get('views', 0) for bucket in grouped],
            'borderColor': colors[content_type],
            'backgroundColor': colors[content_type],
            'tension': 0.3,
        })
        watch_datasets.append({
            'label': label,
            'data': [round(grouped[bucket].get(content_type, {}).get('watched_seconds', 0) / 3600, 2) for bucket in grouped],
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
    return Response(context)


@api_view(['GET'])
@permission_classes([IsAdminUser])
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

