import logging
import smtplib
from datetime import date, datetime, time, timedelta
from decimal import Decimal

from django import forms
from django.apps import apps
from django.conf import settings
from django.contrib import admin as django_admin
from django.contrib.admin.models import LogEntry
from django.contrib.admin.utils import label_for_field, lookup_field
from django.contrib.auth import get_user_model
from django.core.exceptions import FieldDoesNotExist, ValidationError
from django.core.mail import EmailMessage
from django.core.paginator import Paginator
from django.db import transaction
from django.db.models import Count, F, FileField, Q, Sum
from django.http import Http404
from django.shortcuts import get_object_or_404
from django.utils import timezone
from django.utils.decorators import method_decorator
from django.views.decorators.cache import cache_page
from django.views.decorators.vary import vary_on_headers
from rest_framework import permissions, status
from rest_framework.parsers import FormParser, JSONParser, MultiPartParser
from django_filters.rest_framework import DjangoFilterBackend
from rest_framework.generics import (
    ListAPIView,
    ListCreateAPIView,
    CreateAPIView,
    RetrieveAPIView,
    RetrieveUpdateAPIView,
)
from rest_framework.pagination import PageNumberPagination
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework_simplejwt.views import TokenObtainPairView

from centlewood.actualite.models import Comment as NewsComment
from centlewood.actualite.models import Like as NewsLike
from centlewood.actualite.models import Post
from centlewood.films.models import Film, Trailer
from centlewood.Maliste.models import PlaybackPosition, UserList
from centlewood.series.models import Episode, Serie
from centlewood.tendances.models import (
    Tendance,
    TendanceEpisode,
    TendanceLike,
    TendanceVue,
)
from centlewood.analytics.services import (
    InvalidPlayback,
    create_playback_token,
    record_playback_heartbeat,
)
from abonnement.services import add_profile, current_subscription, subscribe_user
from abonnement.models import Profile
from abonnement.payments import (
    PaymentConfigurationError,
    PaymentProviderError,
    confirm_flutterwave_payment,
    initialize_flutterwave_payment,
)
from centlewood.analytics.models import PlaybackSession

from .filters import SerieFilter
from .permissions import IsSuperUser
from .serializers import (
    CommentaireSerializer,
    ContinueWatchingSerializer,
    ContactMessageSerializer,
    FilmSerializer,
    NewsCommentSerializer,
    NewsReactionSerializer,
    PasswordChangeSerializer,
    ProfileCreateSerializer,
    ProfileSerializer,
    SubscriptionSerializer,
    PostSerializer,
    SerieDetailSerializer,
    SerieSerializer,
    TrailerSerializer,
    TendanceDetailSerializer,
    TendanceSerializer,
    UserProfileSerializer,
    UserListItemSerializer,
    UserManagementSerializer,
    UserRegistrationSerializer,
    UsernameOrEmailTokenObtainPairSerializer,
)

logger = logging.getLogger(__name__)


class CatalogPagination(PageNumberPagination):
    page_size = 24
    page_size_query_param = 'page_size'
    max_page_size = 100


class UsernameOrEmailTokenObtainPairView(TokenObtainPairView):
    serializer_class = UsernameOrEmailTokenObtainPairSerializer


class UserRegistrationView(APIView):
    permission_classes = [permissions.AllowAny]

    def post(self, request):
        serializer = UserRegistrationSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        user = serializer.save()
        refresh = UsernameOrEmailTokenObtainPairSerializer.get_token(user)
        return Response(
            {'access': str(refresh.access_token), 'refresh': str(refresh)},
            status=status.HTTP_201_CREATED,
        )


class SubscriptionView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    def get(self, request):
        subscription = current_subscription(request.user)
        profiles = Profile.objects.filter(user=request.user)
        return Response({
            'subscription': SubscriptionSerializer(subscription).data if subscription else None,
            'profiles': ProfileSerializer(profiles, many=True).data,
            'profile_count': profiles.count(),
            'usable_profile_count': profiles.filter(is_locked=False).count(),
        })

    def post(self, request):
        plan_type = request.data.get('plan_type')
        try:
            subscription = subscribe_user(request.user, plan_type)
        except ValueError as exc:
            return Response({'detail': str(exc)}, status=status.HTTP_400_BAD_REQUEST)
        return Response(SubscriptionSerializer(subscription).data, status=status.HTTP_201_CREATED)


class MemberProfileListCreateView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    def post(self, request):
        serializer = ProfileCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            profile = add_profile(request.user, **serializer.validated_data)
        except ValueError as exc:
            return Response({'detail': str(exc)}, status=status.HTTP_409_CONFLICT)
        return Response(ProfileSerializer(profile).data, status=status.HTTP_201_CREATED)


class FlutterwaveInitializeView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    def post(self, request):
        plan_type = request.data.get('plan_type')
        locale = request.data.get('locale', 'fr')
        try:
            payment = initialize_flutterwave_payment(
                user=request.user, plan_type=plan_type, locale=locale,
            )
        except ValueError as exc:
            return Response({'detail': str(exc)}, status=status.HTTP_400_BAD_REQUEST)
        except PaymentConfigurationError as exc:
            return Response({'detail': str(exc)}, status=status.HTTP_503_SERVICE_UNAVAILABLE)
        except PaymentProviderError as exc:
            return Response({'detail': str(exc)}, status=status.HTTP_502_BAD_GATEWAY)
        return Response({'checkout_url': payment.checkout_url, 'tx_ref': payment.tx_ref})


class FlutterwaveVerifyView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    def post(self, request):
        try:
            payment = confirm_flutterwave_payment(
                user=request.user,
                tx_ref=request.data.get('tx_ref', ''),
                transaction_id=request.data.get('transaction_id', ''),
            )
        except ValueError as exc:
            return Response({'detail': str(exc)}, status=status.HTTP_400_BAD_REQUEST)
        except PaymentConfigurationError as exc:
            return Response({'detail': str(exc)}, status=status.HTTP_503_SERVICE_UNAVAILABLE)
        except PaymentProviderError as exc:
            return Response({'detail': str(exc)}, status=status.HTTP_502_BAD_GATEWAY)
        return Response({
            'paid': True,
            'plan_type': payment.plan_type,
            'subscription_id': payment.subscription_id,
        })


class ContactMessageView(APIView):
    permission_classes = [permissions.AllowAny]

    def post(self, request):
        serializer = ContactMessageSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        email_subject = f"Centlewood - Contact : {data['subject']}"
        body = f"Nom : {data['name']}\nAdresse e-mail : {data['email']}\n\n{data['message']}"
        try:
            sent_count = EmailMessage(
                subject=email_subject,
                body=body,
                from_email=settings.DEFAULT_FROM_EMAIL,
                to=[settings.CONTACT_EMAIL],
                reply_to=[data['email']],
            ).send(fail_silently=False)
        except (OSError, smtplib.SMTPException):
            logger.exception('Could not send a contact form message.')
            return Response(
                {'detail': 'L’envoi du message est momentanément indisponible.'},
                status=status.HTTP_503_SERVICE_UNAVAILABLE,
            )
        if not sent_count:
            logger.error('Contact form email backend sent no messages.')
            return Response(
                {'detail': 'L’envoi du message est momentanément indisponible.'},
                status=status.HTTP_503_SERVICE_UNAVAILABLE,
            )
        return Response({'sent': True}, status=status.HTTP_201_CREATED)


@method_decorator(cache_page(60), name='dispatch')
@method_decorator(vary_on_headers('Authorization'), name='dispatch')
class TrailerListView(ListAPIView):
    serializer_class = TrailerSerializer
    pagination_class = CatalogPagination
    permission_classes = [permissions.AllowAny]

    def get_queryset(self):
        return (
            Trailer.objects.select_related('film')
            .filter(video_file__gt='')
            .filter(Q(film__isnull=True) | Q(film__est_publie=True))
            .order_by('-date_ajout')
        )


@method_decorator(cache_page(60), name='dispatch')
@method_decorator(vary_on_headers('Authorization'), name='dispatch')
class FilmListView(ListAPIView):
    serializer_class = FilmSerializer
    pagination_class = CatalogPagination
    permission_classes = [permissions.AllowAny]

    def get_queryset(self):
        queryset = Film.objects.filter(est_publie=True)
        query = self.request.query_params.get('q', '').strip()
        if query:
            queryset = queryset.filter(
                Q(titre__icontains=query)
                | Q(description__icontains=query)
                | Q(synopsis__icontains=query)
                | Q(realisateur__icontains=query)
                | Q(acteurs__icontains=query)
            )

        category = self.request.query_params.get('category', '').strip().casefold()
        if category == 'tendance':
            queryset = queryset.filter(est_tendance=True)
        elif category == 'nouveau':
            queryset = queryset.filter(est_nouveau=True)
        elif category and category != 'tous':
            queryset = queryset.filter(categorie=category)

        return queryset.order_by('-date_ajout')


class FilmDetailView(RetrieveAPIView):
    serializer_class = FilmSerializer
    permission_classes = [permissions.AllowAny]
    lookup_field = 'slug'
    lookup_url_kwarg = 'slug'

    def get_queryset(self):
        return Film.objects.filter(est_publie=True)


class CurrentUserProfileView(RetrieveUpdateAPIView):
    serializer_class = UserProfileSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_object(self):
        return self.request.user


class ContinueWatchingView(ListAPIView):
    serializer_class = ContinueWatchingSerializer
    permission_classes = [permissions.IsAuthenticated]
    pagination_class = None

    def get_queryset(self):
        return (
            PlaybackPosition.objects.filter(
                utilisateur=self.request.user,
                position__gt=0,
            )
            .filter(Q(duree_totale=0) | Q(position__lt=F('duree_totale')))
            .filter(Q(film__isnull=False) | Q(episode__isnull=False))
            .select_related(
                'film',
                'episode',
                'episode__saison',
                'episode__saison__serie',
                'serie',
            )
            .order_by('-date_mise_a_jour')[:20]
        )


class MyListView(ListAPIView):
    serializer_class = UserListItemSerializer
    permission_classes = [permissions.IsAuthenticated]
    pagination_class = None

    def get_queryset(self):
        now = timezone.now()
        return (
            UserList.objects.filter(utilisateur=self.request.user)
            .filter(
                Q(film__isnull=False, film__est_publie=True)
                | Q(
                    serie__isnull=False,
                    serie__statut='publie',
                )
                | Q(
                    serie__isnull=False,
                    serie__statut='programme',
                    serie__date_programmation__lte=now,
                )
                | Q(tendance__isnull=False, tendance__statut='publie')
                | Q(
                    tendance__isnull=False,
                    tendance__statut='programme',
                    tendance__date_programmation__lte=now,
                )
            )
            .filter(
                Q(film__isnull=False)
                | Q(serie__isnull=False)
                | Q(tendance__isnull=False)
            )
            .select_related('film', 'serie', 'tendance')
        )


class MyListItemView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    def delete(self, request, pk):
        item = get_object_or_404(
            UserList.objects.filter(utilisateur=request.user),
            pk=pk,
        )
        item.delete()
        return Response(status=status.HTTP_204_NO_CONTENT)


class PasswordChangeView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    def post(self, request):
        serializer = PasswordChangeSerializer(
            data=request.data,
            context={'request': request},
        )
        serializer.is_valid(raise_exception=True)
        request.user.set_password(serializer.validated_data['new_password'])
        request.user.save(update_fields=['password'])
        return Response(status=204)


@method_decorator(cache_page(60), name='dispatch')
class SerieListView(ListAPIView):
    serializer_class = SerieSerializer
    pagination_class = CatalogPagination
    permission_classes = [permissions.AllowAny]
    filter_backends = [DjangoFilterBackend]
    filterset_class = SerieFilter

    def get_queryset(self):
        return Serie.objects.filter(
            Q(statut='publie')
            | Q(statut='programme', date_programmation__lte=timezone.now())
        ).prefetch_related('genres').order_by('-date_creation')


class SerieDetailView(RetrieveAPIView):
    serializer_class = SerieDetailSerializer
    permission_classes = [permissions.AllowAny]

    def get_queryset(self):
        return Serie.objects.filter(
            Q(statut='publie')
            | Q(statut='programme', date_programmation__lte=timezone.now())
        ).prefetch_related('genres', 'saisons__episodes')


class SeriesListMembershipView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    def get_serie(self, pk):
        now = timezone.now()
        series = Serie.objects.filter(
            Q(statut='publie')
            | Q(statut='programme', date_programmation__lte=now)
        )
        return get_object_or_404(series, pk=pk)

    def get(self, request, pk):
        serie = self.get_serie(pk)
        in_list = UserList.objects.filter(
            utilisateur=request.user,
            serie=serie,
        ).exists()
        return Response({'in_list': in_list})

    def post(self, request, pk):
        serie = self.get_serie(pk)
        with transaction.atomic():
            saved_item = UserList.objects.filter(
                utilisateur=request.user,
                serie=serie,
            ).first()
            if saved_item:
                saved_item.delete()
                in_list = False
            else:
                UserList.objects.create(utilisateur=request.user, serie=serie)
                in_list = True
        return Response({'in_list': in_list})


class FilmListMembershipView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    def get_film(self, slug):
        films = Film.objects.filter(est_publie=True)
        return get_object_or_404(films, slug=slug)

    def get(self, request, slug):
        film = self.get_film(slug)
        in_list = UserList.objects.filter(
            utilisateur=request.user,
            film=film,
        ).exists()
        return Response({'in_list': in_list})

    def post(self, request, slug):
        film = self.get_film(slug)
        with transaction.atomic():
            saved_item = UserList.objects.filter(
                utilisateur=request.user,
                film=film,
            ).first()
            if saved_item:
                saved_item.delete()
                in_list = False
            else:
                UserList.objects.create(utilisateur=request.user, film=film)
                in_list = True
        return Response({'in_list': in_list})


class SeriesPlaybackIdentityView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    def post(self, request, episode_id):
        now = timezone.now()
        visible_episodes = Episode.objects.filter(
            Q(statut='publie')
            | Q(statut='programme', date_programmation__lte=now),
            Q(saison__statut='publie')
            | Q(
                saison__statut='programme',
                saison__date_programmation__lte=now,
            ),
            Q(saison__serie__statut='publie')
            | Q(
                saison__serie__statut='programme',
                saison__serie__date_programmation__lte=now,
            ),
        )
        episode = get_object_or_404(visible_episodes, pk=episode_id)
        subscription = current_subscription(request.user)
        if not subscription:
            return Response({'detail': 'Un abonnement actif est requis pour regarder ce contenu.'}, status=403)
        with transaction.atomic():
            type(request.user)._default_manager.select_for_update().get(pk=request.user.pk)
            active_since = timezone.now() - timedelta(seconds=90)
            active_count = PlaybackSession.objects.filter(
                user=request.user, last_heartbeat_at__gte=active_since,
            ).count()
            if active_count >= subscription.max_screens:
                return Response({'detail': 'Le nombre maximal d’écrans simultanés de votre abonnement est atteint.'}, status=409)
            identity = create_playback_token(request, 'series', episode.pk)
            PlaybackSession.objects.create(
                session_id=identity['session_id'], user=request.user,
                content_type='series', content_id=episode.pk,
                content_title=f'{episode.saison.serie.titre} — S{episode.saison.numero:02d}E{episode.numero:02d}',
            )
        return Response({**identity, 'max_quality': subscription.max_quality})


class PlaybackHeartbeatView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    def post(self, request):
        if not isinstance(request.data, dict):
            return Response(
                {'ok': False, 'error': 'Le corps de la requête doit être un objet JSON'},
                status=400,
            )
        try:
            session = record_playback_heartbeat(request=request, payload=request.data)
        except InvalidPlayback as exc:
            return Response({'ok': False, 'error': str(exc)}, status=400)
        return Response({'ok': True, 'watched_seconds': session.watched_seconds})


def published_tendances():
    now = timezone.now()
    return Tendance.objects.filter(
        Q(est_publie=True)
        | Q(statut='publie')
        | Q(statut='programme', date_programmation__lte=now)
    )


class TendanceListView(ListAPIView):
    serializer_class = TendanceSerializer
    pagination_class = CatalogPagination
    permission_classes = [permissions.AllowAny]

    def get_queryset(self):
        queryset = published_tendances().order_by('-date_creation')
        query = self.request.query_params.get('q', '').strip()[:100]
        category = self.request.query_params.get('category', '').strip()
        if query:
            queryset = queryset.filter(
                Q(titre__icontains=query) | Q(description__icontains=query)
            )
        if category:
            queryset = queryset.filter(categorie=category)
        return queryset.prefetch_related('saisons__episodes')


class TendanceDetailView(RetrieveAPIView):
    serializer_class = TendanceDetailSerializer
    permission_classes = [permissions.AllowAny]
    lookup_field = 'slug'

    def get_queryset(self):
        return published_tendances().prefetch_related('saisons__episodes')


class TendanceListMembershipView(APIView):
    permission_classes = [permissions.IsAuthenticated]
    lookup_field = 'slug'

    def get_trend(self, slug):
        return get_object_or_404(published_tendances(), slug=slug)

    def get(self, request, slug):
        trend = self.get_trend(slug)
        in_list = UserList.objects.filter(
            utilisateur=request.user,
            tendance=trend,
        ).exists()
        return Response({'in_list': in_list})

    def post(self, request, slug):
        trend = self.get_trend(slug)
        with transaction.atomic():
            saved_item = UserList.objects.filter(
                utilisateur=request.user,
                tendance=trend,
            ).first()
            if saved_item:
                saved_item.delete()
                in_list = False
            else:
                UserList.objects.create(utilisateur=request.user, tendance=trend)
                in_list = True
        return Response({'in_list': in_list})


class TendanceLikeView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    def post(self, request, slug):
        tendance = get_object_or_404(published_tendances(), slug=slug)
        return Response(toggle_tendance_like(request.user, tendance=tendance))


class TendanceEpisodeLikeView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    def post(self, request, episode_id):
        episode = get_object_or_404(
            TendanceEpisode.objects.select_related('saison__tendance'),
            pk=episode_id,
            statut='publie',
        )
        return Response(toggle_tendance_like(request.user, episode=episode))


class TendanceEpisodeViewCountView(APIView):
    permission_classes = [permissions.AllowAny]

    def post(self, request, episode_id):
        episode = get_object_or_404(
            TendanceEpisode.objects.select_related('saison__tendance'),
            pk=episode_id,
            statut='publie',
        )
        TendanceEpisode.objects.filter(pk=episode.pk).update(vues=F('vues') + 1)
        TendanceVue.objects.create(
            utilisateur=request.user if request.user.is_authenticated else None,
            tendance=episode.saison.tendance,
            episode=episode,
            ip_address=request.META.get('REMOTE_ADDR') or None,
        )
        episode.refresh_from_db(fields=['vues'])
        return Response({'views': episode.vues})


def toggle_tendance_like(user, *, tendance=None, episode=None):
    filters = {'utilisateur': user, 'tendance': tendance, 'episode': episode}
    existing = TendanceLike.objects.filter(**filters).first()
    target = episode or tendance
    target_model = TendanceEpisode if episode else Tendance
    if existing:
        existing.delete()
        target_model.objects.filter(pk=target.pk).update(likes=F('likes') - 1)
        liked = False
    else:
        TendanceLike.objects.create(**filters)
        target_model.objects.filter(pk=target.pk).update(likes=F('likes') + 1)
        liked = True
    target.refresh_from_db(fields=['likes'])
    return {'liked': liked, 'likes': target.likes}


class EpisodeCommentListCreateView(ListCreateAPIView):
    serializer_class = CommentaireSerializer

    def get_permissions(self):
        if self.request.method == 'POST':
            return [permissions.IsAuthenticated()]
        return [permissions.AllowAny()]

    def get_episode(self):
        if not hasattr(self, '_episode'):
            now = timezone.now()
            episodes = Episode.objects.select_related('saison__serie').filter(
                Q(statut='publie')
                | Q(statut='programme', date_programmation__lte=now),
                Q(saison__statut='publie')
                | Q(saison__statut='programme', saison__date_programmation__lte=now),
                Q(saison__serie__statut='publie')
                | Q(
                    saison__serie__statut='programme',
                    saison__serie__date_programmation__lte=now,
                ),
            )
            self._episode = get_object_or_404(episodes, pk=self.kwargs['episode_id'])
        return self._episode

    def get_queryset(self):
        return self.get_episode().commentaires.select_related('auteur').all()

    def perform_create(self, serializer):
        serializer.save(episode=self.get_episode(), auteur=self.request.user)


class PostListView(ListAPIView):
    serializer_class = PostSerializer
    pagination_class = CatalogPagination
    permission_classes = [permissions.AllowAny]
    queryset = Post.objects.prefetch_related('comments', 'likes').order_by('-created_at')

class NewsReactionView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    def post(self, request, post_id):
        serializer = NewsReactionSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        emoji = serializer.validated_data['emoji']

        with transaction.atomic():
            post = get_object_or_404(Post.objects.select_for_update(), pk=post_id)
            reaction, created = NewsLike.objects.get_or_create(
                post=post,
                user=request.user,
                defaults={'emoji': emoji},
            )
            if not created:
                if reaction.emoji == emoji:
                    reaction.delete()
                    selected_emoji = None
                else:
                    reaction.emoji = emoji
                    reaction.save(update_fields=['emoji'])
                    selected_emoji = emoji
            else:
                selected_emoji = emoji

            reaction_counts = {
                row['emoji']: row['count']
                for row in NewsLike.objects.filter(post=post)
                .values('emoji')
                .annotate(count=Count('id'))
            }

        return Response({
            'liked': selected_emoji is not None,
            'emoji': selected_emoji,
            'likes_count': sum(reaction_counts.values()),
            'reaction_counts': reaction_counts,
        })


class NewsCommentListView(ListAPIView):
    serializer_class = NewsCommentSerializer
    permission_classes = [permissions.AllowAny]

    def get_queryset(self):
        return NewsComment.objects.filter(
            post_id=self.kwargs['post_id'],
        ).select_related('author').order_by('created_at')

    def list(self, request, *args, **kwargs):
        get_object_or_404(Post, pk=self.kwargs['post_id'])
        return super().list(request, *args, **kwargs)


class NewsCommentCreateView(CreateAPIView):
    serializer_class = NewsCommentSerializer
    permission_classes = [permissions.IsAuthenticated]

    def perform_create(self, serializer):
        post = get_object_or_404(Post, pk=self.kwargs['post_id'])
        serializer.save(post=post, author=self.request.user)


class AdminDashboardView(APIView):
    permission_classes = [permissions.IsAuthenticated, IsSuperUser]

    def get(self, request):
        apps = []
        for app in django_admin.site.get_app_list(request):
            app_models = []
            for model in app['models']:
                app_models.append({
                    'name': model['name'],
                    'app_label': model['model']._meta.app_label,
                    'model_name': model['model']._meta.model_name,
                })
            apps.append({
                'name': app['name'],
                'app_label': app['app_label'],
                'model_count': len(app_models),
                'models': app_models,
            })

        recent_actions = []
        for entry in LogEntry.objects.filter(user=request.user).select_related(
            'content_type',
        )[:6]:
            if entry.is_addition():
                action = 'added'
            elif entry.is_deletion():
                action = 'deleted'
            else:
                action = 'changed'
            recent_actions.append({
                'action': action,
                'object_repr': entry.object_repr,
                'action_time': entry.action_time,
                'app_label': entry.content_type.app_label if entry.content_type_id else None,
                'model_name': entry.content_type.model if entry.content_type_id else None,
                'object_id': entry.object_id,
            })

        return Response({
            'films_count': Film.objects.count(),
            'series_count': Serie.objects.count(),
            'posts_count': Post.objects.count(),
            'apps': apps,
            'recent_actions': recent_actions,
        })


_ADMIN_SECRET_FIELD_NAMES = {'password', 'secret', 'token', 'key'}
_ADMIN_PAGE_SIZE = 25
_ADMIN_CHOICE_LIMIT = 500


def _admin_model(app_label, model_name):
    try:
        model = apps.get_model(app_label, model_name)
    except LookupError as exc:
        raise Http404 from exc
    model_admin = django_admin.site._registry.get(model)
    if model_admin is None:
        raise Http404
    return model, model_admin


def _admin_sensitive_field(name):
    normalized_name = name.casefold()
    return any(secret in normalized_name for secret in _ADMIN_SECRET_FIELD_NAMES)


def _admin_json_value(value):
    if value is None or isinstance(value, (str, int, float, bool)):
        return value
    if isinstance(value, (date, datetime, time)):
        return value.isoformat()
    if isinstance(value, Decimal):
        return str(value)
    if hasattr(value, 'pk'):
        return str(value)
    if hasattr(value, 'name') and hasattr(value, 'url'):
        return value.name
    if isinstance(value, dict):
        return {str(key): _admin_json_value(item) for key, item in value.items()}
    if isinstance(value, (list, tuple, set)):
        return [_admin_json_value(item) for item in value]
    return str(value)


def _admin_form_field_type(field):
    if isinstance(field, forms.ModelMultipleChoiceField):
        return 'multiselect'
    if isinstance(field, forms.ModelChoiceField):
        return 'select'
    if isinstance(field, forms.BooleanField):
        return 'checkbox'
    if isinstance(field, forms.SplitDateTimeField):
        return 'split-datetime'
    if isinstance(field, forms.DateTimeField):
        return 'datetime-local'
    if isinstance(field, forms.DateField):
        return 'date'
    if isinstance(field, forms.TimeField):
        return 'time'
    if isinstance(field, forms.EmailField):
        return 'email'
    if isinstance(field, forms.URLField):
        return 'url'
    if isinstance(field, forms.IntegerField):
        return 'number'
    if isinstance(field, (forms.DecimalField, forms.FloatField)):
        return 'number'
    if isinstance(field, forms.FileField):
        return 'file'
    if isinstance(field.widget, forms.Textarea):
        return 'textarea'
    if isinstance(field, forms.ChoiceField):
        return 'select'
    if isinstance(field.widget, forms.PasswordInput):
        return 'password'
    return 'text'


def _admin_choice_options(field):
    if isinstance(field, (forms.ModelChoiceField, forms.ModelMultipleChoiceField)):
        return [
            {'value': str(item.pk), 'label': str(item)}
            for item in field.queryset[:_ADMIN_CHOICE_LIMIT]
        ]
    if isinstance(field, forms.ChoiceField):
        options = []
        for value, label in field.choices:
            if isinstance(label, (list, tuple)):
                options.extend(
                    {'value': str(option_value), 'label': str(option_label)}
                    for option_value, option_label in label
                )
            else:
                options.append({'value': str(value), 'label': str(label)})
        return options[:_ADMIN_CHOICE_LIMIT]
    return []


def _admin_form_initial(bound_field, field_name, instance, form_field):
    value = bound_field.value()
    if instance is not None:
        try:
            model_field = instance._meta.get_field(field_name)
        except FieldDoesNotExist:
            pass
        else:
            if isinstance(model_field, FileField):
                try:
                    return str(value.name) if value and getattr(value, 'name', '') else ''
                except (AttributeError, ValueError):
                    return ''
            if model_field.many_to_many:
                value = list(getattr(instance, field_name).values_list('pk', flat=True))
            elif model_field.many_to_one or model_field.one_to_one:
                value = getattr(instance, f'{field_name}_id')

    if isinstance(value, (list, tuple, set)):
        if isinstance(form_field, forms.SplitDateTimeField) and len(value) == 2:
            if not all(value):
                return ''
            date_value = _admin_json_value(value[0])
            time_value = _admin_json_value(value[1])
            if date_value and time_value:
                return f'{date_value}T{str(time_value)[:5]}'
        return [str(item.pk if hasattr(item, 'pk') else item) for item in value]
    if hasattr(value, 'pk'):
        return str(value.pk)
    if isinstance(value, datetime) and value.tzinfo is not None:
        return timezone.localtime(value).strftime('%Y-%m-%dT%H:%M')
    if isinstance(value, (date, time)):
        return value.isoformat()
    return _admin_json_value(value)


def _admin_field_schema(form, field_name, field, request, instance=None):
    bound_field = form[field_name]
    sensitive = _admin_sensitive_field(field_name)
    related_model = getattr(getattr(field, 'queryset', None), 'model', None)
    related_admin = (
        django_admin.site._registry.get(related_model)
        if related_model is not None
        else None
    )
    return {
        'name': field_name,
        'input_name': bound_field.html_name,
        'label': str(bound_field.label or field_name.replace('_', ' ').capitalize()),
        'type': 'password' if sensitive else _admin_form_field_type(field),
        'required': field.required and not (instance is not None and sensitive),
        'help_text': str(field.help_text or ''),
        'initial': '' if sensitive else _admin_form_initial(
            bound_field,
            field_name,
            instance,
            field,
        ),
        'choices': _admin_choice_options(field),
        'sensitive': sensitive,
        'hidden': field.widget.is_hidden,
        'disabled': field.disabled,
        'related_model': (
            {
                'app_label': related_model._meta.app_label,
                'model_name': related_model._meta.model_name,
                'can_add': related_admin.has_add_permission(request),
                'can_change': related_admin.has_change_permission(request),
                'can_view': related_admin.has_view_or_change_permission(request),
            }
            if related_admin is not None
            else None
        ),
    }


def _admin_fieldset_names(fieldsets):
    def flatten(names):
        if isinstance(names, str):
            yield names
            return
        for item in names:
            if isinstance(item, (list, tuple)):
                yield from flatten(item)
            else:
                yield str(item)

    return [
        {
            'name': str(title) if title is not None else '',
            'description': str(options.get('description') or ''),
            'fields': list(flatten(options.get('fields', ()))),
        }
        for title, options in fieldsets
    ]


def _admin_inline_schema(model_admin, request, instance):
    inline_schemas = []
    for inline in model_admin.get_inline_instances(request, instance):
        can_add = inline.has_add_permission(request, instance)
        can_change = inline.has_change_permission(request, instance)
        can_view = inline.has_view_permission(request, instance)
        if not (can_add or can_change or can_view):
            continue

        formset_class = inline.get_formset(request, instance)
        formset = formset_class(instance=instance)
        fieldsets = _admin_fieldset_names(inline.get_fieldsets(request, instance))
        visible_names = {
            name for fieldset in fieldsets for name in fieldset['fields']
        }

        def schema_for_form(form):
            names = [
                name for name in form.fields
                if (
                    name in visible_names
                    or form.fields[name].widget.is_hidden
                    or name == 'DELETE'
                )
            ]
            return [
                _admin_field_schema(
                    form,
                    name,
                    form.fields[name],
                    request,
                    form.instance,
                )
                for name in names
            ]

        forms_data = [
            {'index': index, 'fields': schema_for_form(form)}
            for index, form in enumerate(formset.forms)
        ]
        inline_schemas.append({
            'prefix': formset.prefix,
            'label': str(inline.model._meta.verbose_name_plural),
            'can_add': can_add,
            'can_change': can_change,
            'can_delete': inline.has_delete_permission(request, instance),
            'initial_forms': formset.initial_form_count(),
            'total_forms': formset.total_form_count(),
            'min_num': formset.min_num,
            'max_num': formset.max_num,
            'fieldsets': fieldsets,
            'forms': forms_data,
            'prototype': schema_for_form(formset.empty_form),
        })
    return inline_schemas


def _admin_formset_errors(formset):
    return {
        'forms': [
            {name: [str(message) for message in messages] for name, messages in errors.items()}
            for errors in formset.errors
        ],
        'non_form_errors': [str(message) for message in formset.non_form_errors()],
    }


def _admin_bind_formsets(model_admin, request, instance, data):
    formsets = []
    errors = {}
    for inline in model_admin.get_inline_instances(request, instance):
        if not (
            inline.has_add_permission(request, instance)
            or inline.has_change_permission(request, instance)
            or inline.has_view_permission(request, instance)
        ):
            continue
        formset_class = inline.get_formset(request, instance)
        formset = formset_class(
            data=data,
            files=request.FILES,
            instance=instance,
        )
        formsets.append(formset)
        if not formset.is_valid():
            errors[formset.prefix] = _admin_formset_errors(formset)
    return formsets, errors


def _admin_normalize_form_data(form_class, data):
    normalized_data = data.copy()
    for name, field in form_class.base_fields.items():
        if isinstance(field, forms.SplitDateTimeField):
            value = normalized_data.get(name)
            if value and not normalized_data.get(f'{name}_0'):
                date_value, separator, time_value = str(value).partition('T')
                if separator:
                    normalized_data[f'{name}_0'] = date_value
                    normalized_data[f'{name}_1'] = time_value
                    del normalized_data[name]
    return normalized_data


def _admin_form_schema(model, model_admin, request, instance=None):
    form_class = model_admin.get_form(request, instance, change=instance is not None)
    initial = (
        model_admin.get_changeform_initial_data(request)
        if instance is None
        else None
    )
    form = form_class(instance=instance, initial=initial)
    fieldsets = _admin_fieldset_names(model_admin.get_fieldsets(request, instance))
    fields = []
    for name, field in form.fields.items():
        fields.append(_admin_field_schema(
                form,
                name,
                field,
                request,
                instance,
            ))

    readonly_fields = []
    if instance is not None:
        for name in model_admin.get_readonly_fields(request, instance):
            try:
                _, _, value = lookup_field(name, instance, model_admin)
                label = label_for_field(name, model, model_admin)
            except (AttributeError, TypeError, ValueError):
                continue
            readonly_fields.append({
                'name': str(name),
                'label': str(label),
                'value': (
                    '••••••' if _admin_sensitive_field(str(name))
                    else _admin_json_value(value)
                ),
            })

    return {
        'app_label': model._meta.app_label,
        'model_name': model._meta.model_name,
        'label': str(model._meta.verbose_name),
        'label_plural': str(model._meta.verbose_name_plural),
        'id': str(instance.pk) if instance is not None else None,
        'representation': str(instance) if instance is not None else '',
        'can_add': model_admin.has_add_permission(request),
        'can_change': (
            model_admin.has_change_permission(request, instance)
            if instance is not None
            else model_admin.has_change_permission(request)
        ),
        'can_delete': (
            model_admin.has_delete_permission(request, instance)
            if instance is not None
            else False
        ),
        'fieldsets': fieldsets,
        'fields': fields,
        'readonly_fields': readonly_fields,
        'inlines': _admin_inline_schema(model_admin, request, instance),
    }


def _admin_custom_redirect(model_admin, request, instance, change):
    method_name = 'response_change' if change else 'response_add'
    response_method = getattr(type(model_admin), method_name)
    default_method = getattr(django_admin.ModelAdmin, method_name)
    if response_method is default_method:
        return None

    response = response_method(model_admin, request, instance)
    if response.status_code in {301, 302, 303, 307, 308}:
        return response.url
    return None


def _admin_column_value(model_admin, obj, column):
    try:
        _, _, value = lookup_field(column, obj, model_admin)
    except (AttributeError, TypeError, ValueError):
        return ''
    return _admin_json_value(value)


class AdminModelCollectionView(APIView):
    permission_classes = [permissions.IsAuthenticated, IsSuperUser]
    parser_classes = [JSONParser, FormParser, MultiPartParser]

    def get(self, request, app_label, model_name):
        model, model_admin = _admin_model(app_label, model_name)
        django_request = request._request
        if request.query_params.get('form') == 'add':
            if not model_admin.has_add_permission(django_request):
                return Response(
                    {'detail': 'Vous ne pouvez pas ajouter cet élément.'},
                    status=status.HTTP_403_FORBIDDEN,
                )
            return Response(_admin_form_schema(model, model_admin, django_request))
        if not model_admin.has_view_or_change_permission(django_request):
            return Response(
                {'detail': 'Vous ne pouvez pas consulter ce modèle.'},
                status=status.HTTP_403_FORBIDDEN,
            )

        queryset = model_admin.get_queryset(django_request)
        query = request.query_params.get('q', '').strip()[:100]
        if query:
            queryset, _ = model_admin.get_search_results(django_request, queryset, query)
        paginator = Paginator(queryset, _ADMIN_PAGE_SIZE)
        page = paginator.get_page(request.query_params.get('page', 1))
        columns = [
            {
                'name': str(column),
                'label': str(label_for_field(column, model, model_admin)),
            }
            for column in model_admin.get_list_display(django_request)
            if column != 'action_checkbox'
        ]
        rows = []
        for obj in page.object_list:
            values = {}
            for column in columns:
                name = column['name']
                values[name] = (
                    '••••••' if _admin_sensitive_field(name)
                    else _admin_column_value(model_admin, obj, name)
                )
            rows.append({
                'id': str(obj.pk),
                'representation': str(obj),
                'values': values,
            })

        return Response({
            'app_label': model._meta.app_label,
            'model_name': model._meta.model_name,
            'label': str(model._meta.verbose_name),
            'label_plural': str(model._meta.verbose_name_plural),
            'can_add': model_admin.has_add_permission(django_request),
            'can_change': model_admin.has_change_permission(django_request),
            'columns': columns,
            'rows': rows,
            'count': paginator.count,
            'page': page.number,
            'pages': paginator.num_pages,
        })

    def post(self, request, app_label, model_name):
        _, model_admin = _admin_model(app_label, model_name)
        django_request = request._request
        if not model_admin.has_add_permission(django_request):
            return Response(
                {'detail': 'Vous ne pouvez pas ajouter cet élément.'},
                status=status.HTTP_403_FORBIDDEN,
            )

        request_data = (
            request.data.dict()
            if hasattr(request.data, 'dict')
            else dict(request.data)
        )
        form_class = model_admin.get_form(django_request, change=False)
        form_data = _admin_normalize_form_data(form_class, request_data)
        form = form_class(data=form_data, files=request.FILES)
        if not form.is_valid():
            return Response(
                {'detail': 'Certains champs sont invalides.', 'fields': form.errors},
                status=status.HTTP_400_BAD_REQUEST,
            )
        with transaction.atomic():
            obj = form.save(commit=False)
            formsets, formset_errors = _admin_bind_formsets(
                model_admin,
                django_request,
                obj,
                request_data,
            )
            if formset_errors:
                return Response(
                    {
                        'detail': 'Certains champs associés sont invalides.',
                        'inlines': formset_errors,
                    },
                    status=status.HTTP_400_BAD_REQUEST,
                )
            model_admin.save_model(django_request, obj, form, change=False)
            model_admin.save_related(django_request, form, formsets, change=False)
            model_admin.log_addition(
                django_request,
                obj,
                'Created through the Next.js admin.',
            )
            redirect_url = _admin_custom_redirect(
                model_admin,
                django_request,
                obj,
                change=False,
            )
        return Response(
            {
                'id': str(obj.pk),
                'representation': str(obj),
                'redirect_url': redirect_url,
            },
            status=status.HTTP_201_CREATED,
        )


class AdminModelDetailView(APIView):
    permission_classes = [permissions.IsAuthenticated, IsSuperUser]
    parser_classes = [JSONParser, FormParser, MultiPartParser]

    def get_instance(self, request, app_label, model_name, pk):
        model, model_admin = _admin_model(app_label, model_name)
        try:
            pk_value = model._meta.pk.to_python(pk)
        except (ValidationError, TypeError, ValueError) as exc:
            raise Http404 from exc
        instance = get_object_or_404(model_admin.get_queryset(request), pk=pk_value)
        return model, model_admin, instance

    def get(self, request, app_label, model_name, pk):
        model, model_admin, instance = self.get_instance(
            request._request, app_label, model_name, pk,
        )
        if not model_admin.has_view_or_change_permission(request._request, instance):
            return Response(
                {'detail': 'Vous ne pouvez pas consulter cet élément.'},
                status=status.HTTP_403_FORBIDDEN,
            )
        return Response(_admin_form_schema(model, model_admin, request._request, instance))

    def patch(self, request, app_label, model_name, pk):
        model, model_admin, instance = self.get_instance(
            request._request, app_label, model_name, pk,
        )
        django_request = request._request
        if not model_admin.has_change_permission(django_request, instance):
            return Response(
                {'detail': 'Vous ne pouvez pas modifier cet élément.'},
                status=status.HTTP_403_FORBIDDEN,
            )

        data = (
            request.data.dict()
            if hasattr(request.data, 'dict')
            else dict(request.data)
        )
        form_class = model_admin.get_form(django_request, instance, change=True)
        for name in form_class.base_fields:
            if _admin_sensitive_field(name) and not data.get(name):
                data[name] = getattr(instance, name, '')
        form_data = _admin_normalize_form_data(form_class, data)
        form = form_class(data=form_data, files=request.FILES, instance=instance)
        if not form.is_valid():
            return Response(
                {'detail': 'Certains champs sont invalides.', 'fields': form.errors},
                status=status.HTTP_400_BAD_REQUEST,
            )
        with transaction.atomic():
            obj = form.save(commit=False)
            formsets, formset_errors = _admin_bind_formsets(
                model_admin,
                django_request,
                obj,
                form_data,
            )
            if formset_errors:
                return Response(
                    {
                        'detail': 'Certains champs associés sont invalides.',
                        'inlines': formset_errors,
                    },
                    status=status.HTTP_400_BAD_REQUEST,
                )
            model_admin.save_model(django_request, obj, form, change=True)
            model_admin.save_related(django_request, form, formsets, change=True)
            model_admin.log_change(
                django_request,
                obj,
                'Updated through the Next.js admin.',
            )
            redirect_url = _admin_custom_redirect(
                model_admin,
                django_request,
                obj,
                change=True,
            )
        return Response({
            'id': str(obj.pk),
            'representation': str(obj),
            'redirect_url': redirect_url,
        })

    def delete(self, request, app_label, model_name, pk):
        _, model_admin, instance = self.get_instance(
            request._request, app_label, model_name, pk,
        )
        django_request = request._request
        if not model_admin.has_delete_permission(django_request, instance):
            return Response(
                {'detail': 'Vous ne pouvez pas supprimer cet élément.'},
                status=status.HTTP_403_FORBIDDEN,
            )
        with transaction.atomic():
            model_admin.log_deletion(django_request, instance, str(instance))
            model_admin.delete_model(django_request, instance)
        return Response(status=status.HTTP_204_NO_CONTENT)


class AdminTrendsDashboardView(APIView):
    permission_classes = [permissions.IsAuthenticated, IsSuperUser]

    def get(self, request):
        totals = Tendance.objects.aggregate(
            trends_count=Count('pk'),
            total_views=Sum('vues'),
            total_likes=Sum('likes'),
        )
        return Response({
            'trends_count': totals['trends_count'],
            'total_views': totals['total_views'] or 0,
            'total_likes': totals['total_likes'] or 0,
            'active_viewers': TendanceVue.objects.filter(
                utilisateur__isnull=False,
            ).values('utilisateur_id').distinct().count(),
        })


class AdminUserListView(ListAPIView):
    serializer_class = UserManagementSerializer
    permission_classes = [permissions.IsAuthenticated, IsSuperUser]
    pagination_class = CatalogPagination

    def get_queryset(self):
        User = get_user_model()
        queryset = User.objects.order_by('username')
        query = self.request.query_params.get('q', '').strip()[:100]
        if query:
            queryset = queryset.filter(
                Q(username__icontains=query)
                | Q(email__icontains=query)
                | Q(first_name__icontains=query)
                | Q(last_name__icontains=query)
            )
        return queryset


class AdminUserDetailView(RetrieveUpdateAPIView):
    serializer_class = UserManagementSerializer
    permission_classes = [permissions.IsAuthenticated, IsSuperUser]
    queryset = get_user_model().objects.all()
