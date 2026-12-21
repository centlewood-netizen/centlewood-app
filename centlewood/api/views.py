import logging
import smtplib
from datetime import date, datetime, time, timedelta
from decimal import Decimal
from urllib.parse import quote, urlencode, urlsplit

from django import forms
from django.apps import apps
from django.conf import settings
from django.contrib import admin as django_admin
from django.contrib.admin.models import ADDITION, LogEntry
from django.contrib.admin.utils import label_for_field, lookup_field
from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group, Permission
from django.contrib.contenttypes.models import ContentType
from django.core.exceptions import FieldDoesNotExist, ValidationError
from django.core.mail import EmailMessage
from django.core.paginator import Paginator
from django.db import transaction
from django.db.models import Count, F, FileField, Prefetch, Q, Sum
from django.http import Http404
from django.shortcuts import get_object_or_404
from django.utils import timezone
from django.utils.decorators import method_decorator
from django.views.decorators.cache import cache_page
from django.views.decorators.csrf import csrf_protect
from django.views.decorators.vary import vary_on_headers
from django.middleware.csrf import get_token
from rest_framework import permissions, status
from rest_framework.authentication import SessionAuthentication
from rest_framework.parsers import FormParser, JSONParser, MultiPartParser
from rest_framework.exceptions import AuthenticationFailed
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
from rest_framework_simplejwt.serializers import TokenRefreshSerializer
from rest_framework_simplejwt.settings import api_settings as jwt_api_settings
from rest_framework_simplejwt.tokens import RefreshToken
from rest_framework_simplejwt.views import TokenObtainPairView, TokenRefreshView

from centlewood.actualite.models import Comment as NewsComment
from centlewood.actualite.models import CommentLike as NewsCommentLike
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
from abonnement.services import (
    active_member_profile,
    add_profile,
    change_member_account_password,
    current_subscription,
    profile_media_state_queryset,
    select_subscription_members,
    toggle_profile_media_state,
    update_member_profile,
)
from abonnement.models import PaymentAttempt, Profile, ProfileMediaState
from abonnement.card_payment_service import process_test_card
from abonnement.lumicash_mock import pay_with_lumicash_mock
from abonnement.paypal_service import capture_paypal_order, create_paypal_order
from abonnement.flutterwave_service import (
    PaymentConfigurationError,
    PaymentProviderError,
    confirm_flutterwave_payment,
    initialize_flutterwave_payment,
)
from centlewood.analytics.models import PlaybackSession
from centlewood.team_management.constants import DEFAULT_CONTENT_GROUP_NAME
from centlewood.team_management.models import ContentOwnership, GroupManagementGrant

from .filters import SerieFilter
from .permissions import IsAccountOwner, IsAdminStaff, IsSuperUser, is_superuser_account
from .serializers import (
    CommentaireSerializer,
    ContinueWatchingSerializer,
    ProfileContinueWatchingSerializer,
    ContactMessageSerializer,
    FilmDetailSerializer,
    FilmSerializer,
    NewsCommentSerializer,
    NewsReactionSerializer,
    PasswordChangeSerializer,
    ProfileCreateSerializer,
    ProfileMemberUpdateSerializer,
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
    ProfileMediaListSerializer,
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


class MemberAwareTokenRefreshSerializer(TokenRefreshSerializer):
    def validate(self, attrs):
        refresh = RefreshToken(attrs['refresh'])
        if refresh.get('account_type') == 'member':
            available = Profile.objects.filter(
                pk=refresh.get('member_profile_id'),
                user_id=refresh.get(jwt_api_settings.USER_ID_CLAIM),
                is_locked=False,
                is_suspended=False,
            ).exclude(account_password_hash='').exists()
            if not available:
                raise AuthenticationFailed('Ce sous-compte est suspendu ou indisponible.')
            user = get_user_model().objects.filter(pk=refresh.get(jwt_api_settings.USER_ID_CLAIM)).first()
            subscription = current_subscription(user) if user else None
            if not subscription or subscription.selection_required:
                raise AuthenticationFailed('Un abonnement actif et le choix des sous-comptes sont requis.')
        return super().validate(attrs)


class MemberAwareTokenRefreshView(TokenRefreshView):
    serializer_class = MemberAwareTokenRefreshSerializer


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


@method_decorator(csrf_protect, name='dispatch')
class GoogleSignupStartView(APIView):
    authentication_classes = []
    permission_classes = [permissions.AllowAny]

    def get(self, request):
        return Response({'csrf_token': get_token(request._request)})

    def post(self, request):
        if not settings.GOOGLE_CLIENT_ID or not settings.GOOGLE_CLIENT_SECRET:
            return Response(
                {'detail': 'La connexion Google n’est pas configurée.'},
                status=status.HTTP_503_SERVICE_UNAVAILABLE,
            )
        if request.data.get('accept_terms') is not True:
            return Response(
                {'detail': 'Vous devez accepter les conditions d’utilisation.'},
                status=status.HTTP_400_BAD_REQUEST,
            )

        locale = request.data.get('locale')
        if locale not in {'fr', 'en', 'sw', 'rn'}:
            return Response(
                {'detail': 'La langue demandée n’est pas prise en charge.'},
                status=status.HTTP_400_BAD_REQUEST,
            )

        return_to = request.data.get('return_to', '')
        if return_to:
            parsed_return_to = urlsplit(return_to) if isinstance(return_to, str) else None
            if (
                parsed_return_to is None
                or parsed_return_to.scheme
                or parsed_return_to.netloc
                or not return_to.startswith(f'/{locale}/')
                or return_to.startswith('//')
                or '\\' in return_to
            ):
                return Response(
                    {'detail': 'La destination demandée n’est pas valide.'},
                    status=status.HTTP_400_BAD_REQUEST,
                )

        callback_path = f'/{locale}/auth/google/callback/'
        if return_to:
            callback_path += f'?next={quote(return_to, safe="")}'
        request.session['google_signup_terms_accepted'] = True
        query = urlencode({'process': 'login', 'next': callback_path})
        return Response({'url': f'/{locale}/accounts/google/login/?{query}'})


class GoogleSessionTokenView(APIView):
    authentication_classes = [SessionAuthentication]
    permission_classes = [permissions.IsAuthenticated]

    def get(self, request):
        refresh = UsernameOrEmailTokenObtainPairSerializer.get_token(request.user)
        return Response({'access': str(refresh.access_token), 'refresh': str(refresh)})


class SubscriptionView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    def get(self, request):
        subscription = current_subscription(request.user)
        profiles = Profile.objects.filter(user=request.user)
        if request.auth and request.auth.get('account_type') == 'member':
            profiles = profiles.filter(pk=request.auth.get('member_profile_id'))
        return Response({
            'subscription': SubscriptionSerializer(subscription).data if subscription else None,
            'profiles': ProfileSerializer(profiles, many=True).data,
            'profile_count': profiles.count(),
            'usable_profile_count': profiles.filter(is_locked=False, is_suspended=False).count(),
        })

    def post(self, request):
        return Response(
            {'detail': 'Choisissez un moyen de paiement et confirmez la transaction pour activer un abonnement.'},
            status=status.HTTP_405_METHOD_NOT_ALLOWED,
        )


class MemberProfileListCreateView(APIView):
    permission_classes = [permissions.IsAuthenticated, IsAccountOwner]

    def post(self, request):
        serializer = ProfileCreateSerializer(data=request.data, context={'request': request})
        serializer.is_valid(raise_exception=True)
        try:
            profile = add_profile(request.user, **serializer.validated_data)
        except ValueError as exc:
            return Response({'detail': str(exc)}, status=status.HTTP_409_CONFLICT)
        return Response(ProfileSerializer(profile).data, status=status.HTTP_201_CREATED)


class MemberProfileDetailView(APIView):
    permission_classes = [permissions.IsAuthenticated, IsAccountOwner]
    parser_classes = [MultiPartParser, FormParser, JSONParser]

    def patch(self, request, pk):
        profile = get_object_or_404(Profile, pk=pk, user=request.user, is_main_profile=False)
        serializer = ProfileMemberUpdateSerializer(data=request.data, partial=True, context={'request': request})
        serializer.is_valid(raise_exception=True)
        try:
            profile = update_member_profile(request.user, profile, **serializer.validated_data)
        except ValueError as exc:
            return Response({'detail': str(exc)}, status=status.HTTP_409_CONFLICT)
        return Response(ProfileSerializer(profile).data)


class MemberProfilePhotoView(APIView):
    permission_classes = [permissions.IsAuthenticated]
    parser_classes = [MultiPartParser, FormParser]

    def patch(self, request, pk):
        is_member = bool(request.auth and request.auth.get('account_type') == 'member')
        if is_member and request.auth.get('member_profile_id') != pk:
            return Response({'detail': 'Vous pouvez uniquement modifier votre propre photo.'}, status=status.HTTP_403_FORBIDDEN)
        if not request.FILES.get('avatar_image'):
            return Response({'detail': 'Sélectionnez une image de profil.'}, status=status.HTTP_400_BAD_REQUEST)
        profile = get_object_or_404(Profile, pk=pk, user=request.user, is_main_profile=False)
        serializer = ProfileMemberUpdateSerializer(data={'avatar_image': request.FILES.get('avatar_image')}, partial=True, context={'request': request})
        serializer.is_valid(raise_exception=True)
        updated = update_member_profile(request.user, profile, **serializer.validated_data)
        return Response(ProfileSerializer(updated).data)


class SubscriptionMemberSelectionView(APIView):
    permission_classes = [permissions.IsAuthenticated, IsAccountOwner]

    def post(self, request):
        profile_ids = request.data.get('profile_ids')
        if not isinstance(profile_ids, list) or any(not isinstance(pk, int) or isinstance(pk, bool) for pk in profile_ids):
            return Response({'detail': 'profile_ids doit être une liste d’identifiants de profils.'}, status=status.HTTP_400_BAD_REQUEST)
        try:
            subscription = select_subscription_members(request.user, profile_ids)
        except ValueError as exc:
            return Response({'detail': str(exc)}, status=status.HTTP_409_CONFLICT)
        return Response({'subscription': SubscriptionSerializer(subscription).data})


class FlutterwaveInitializeView(APIView):
    permission_classes = [permissions.IsAuthenticated, IsAccountOwner]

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
        return Response({
            'payment_id': payment.pk,
            'public_key': settings.FLUTTERWAVE_PUBLIC_KEY,
            'tx_ref': payment.tx_ref,
            'amount': str(payment.amount),
            'currency': payment.currency,
            'email': request.user.email,
            'name': request.user.get_full_name().strip() or request.user.get_username(),
        })


class FlutterwaveVerifyView(APIView):
    permission_classes = [permissions.IsAuthenticated, IsAccountOwner]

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
            'transaction_id': payment.provider_transaction_id,
            'provider': payment.provider,
        })


class CardPaymentView(APIView):
    permission_classes = [permissions.IsAuthenticated, IsAccountOwner]

    def post(self, request):
        expiry = str(request.data.get('expiry', ''))
        month, _, year = expiry.partition('/')
        try:
            result = process_test_card(
                user=request.user,
                plan_type=request.data.get('plan_type'),
                card_number=request.data.get('card_number', ''),
                expiry_month=month, expiry_year=f'20{year}' if len(year) == 2 else year,
                cvc=request.data.get('cvc', ''), cardholder=request.data.get('cardholder', ''),
            )
        except ValueError as exc:
            return Response({'detail': str(exc)}, status=status.HTTP_400_BAD_REQUEST)
        return Response(result)


class PaypalCreateOrderView(APIView):
    permission_classes = [permissions.IsAuthenticated, IsAccountOwner]

    def post(self, request):
        try:
            payment = create_paypal_order(user=request.user, plan_type=request.data.get('plan_type'))
        except ValueError as exc:
            return Response({'detail': str(exc)}, status=status.HTTP_400_BAD_REQUEST)
        except PaymentConfigurationError as exc:
            return Response({'detail': str(exc)}, status=status.HTTP_503_SERVICE_UNAVAILABLE)
        except PaymentProviderError as exc:
            return Response({'detail': str(exc)}, status=status.HTTP_502_BAD_GATEWAY)
        return Response({'id': payment.checkout_url})


class PaypalConfigView(APIView):
    permission_classes = [permissions.IsAuthenticated, IsAccountOwner]

    def get(self, request):
        client_id = getattr(settings, 'PAYPAL_SANDBOX_CLIENT_ID', '')
        if not client_id or client_id == 'sb':
            return Response({
                'detail': 'Ajoutez PAYPAL_SANDBOX_CLIENT_ID dans .env, puis redémarrez Django.',
            }, status=status.HTTP_503_SERVICE_UNAVAILABLE)
        return Response({'client_id': client_id})


class PaypalCaptureOrderView(APIView):
    permission_classes = [permissions.IsAuthenticated, IsAccountOwner]

    def post(self, request):
        try:
            payment = capture_paypal_order(user=request.user, order_id=request.data.get('order_id'))
        except ValueError as exc:
            return Response({'detail': str(exc)}, status=status.HTTP_400_BAD_REQUEST)
        except PaymentConfigurationError as exc:
            return Response({'detail': str(exc)}, status=status.HTTP_503_SERVICE_UNAVAILABLE)
        except PaymentProviderError as exc:
            return Response({'detail': str(exc)}, status=status.HTTP_502_BAD_GATEWAY)
        return Response({
            'status': 'COMPLETED', 'paid': True, 'plan_type': payment.plan_type,
            'subscription_id': payment.subscription_id,
            'transaction_id': payment.provider_transaction_id,
            'provider': payment.provider,
        })


class FlutterwaveWebhookView(APIView):
    permission_classes = [permissions.AllowAny]

    def post(self, request):
        import hmac

        secret_hash = getattr(settings, 'FLUTTERWAVE_SECRET_HASH', '')
        supplied_hash = request.headers.get('verif-hash', '')
        if not secret_hash or not hmac.compare_digest(secret_hash, supplied_hash):
            return Response({'detail': 'Signature webhook invalide.'}, status=status.HTTP_401_UNAUTHORIZED)
        data = request.data.get('data') or {}
        payment = PaymentAttempt.objects.filter(provider='flutterwave', tx_ref=data.get('tx_ref')).select_related('user').first()
        if payment is None:
            return Response({'detail': 'Paiement introuvable.'}, status=status.HTTP_404_NOT_FOUND)
        try:
            confirm_flutterwave_payment(user=payment.user, tx_ref=payment.tx_ref, transaction_id=data.get('id'))
        except (ValueError, PaymentConfigurationError, PaymentProviderError) as exc:
            return Response({'detail': str(exc)}, status=status.HTTP_400_BAD_REQUEST)
        return Response({'received': True})


class LumicashMockPayView(APIView):
    permission_classes = [permissions.IsAuthenticated, IsAccountOwner]

    def post(self, request):
        try:
            result = pay_with_lumicash_mock(
                user=request.user,
                plan_type=request.data.get('plan_type'),
                phone=request.data.get('phone'),
                pin=request.data.get('pin'),
            )
        except ValueError as exc:
            return Response({'detail': str(exc)}, status=status.HTTP_400_BAD_REQUEST)
        return Response(result)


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
    serializer_class = FilmDetailSerializer
    permission_classes = [permissions.AllowAny]
    lookup_field = 'slug'
    lookup_url_kwarg = 'slug'

    def get_queryset(self):
        return Film.objects.filter(est_publie=True)


class CurrentUserProfileView(RetrieveUpdateAPIView):
    serializer_class = UserProfileSerializer
    permission_classes = [permissions.IsAuthenticated]
    parser_classes = [MultiPartParser, FormParser, JSONParser]

    def get_object(self):
        return self.request.user

    def get_permissions(self):
        permission_classes = [permissions.IsAuthenticated]
        if self.request.method not in permissions.SAFE_METHODS:
            permission_classes.append(IsAccountOwner)
        return [permission() for permission in permission_classes]


class ContinueWatchingView(ListAPIView):
    serializer_class = ContinueWatchingSerializer
    permission_classes = [permissions.IsAuthenticated]
    pagination_class = None

    def get_serializer_class(self):
        if active_member_profile(self.request):
            return ProfileContinueWatchingSerializer
        return self.serializer_class

    def get_queryset(self):
        profile = active_member_profile(self.request)
        if profile:
            return (
                ProfileMediaState.objects.filter(
                    profile=profile,
                    state='progress',
                    position_seconds__gt=0,
                )
                .filter(
                    Q(duration_seconds=0)
                    | Q(position_seconds__lt=F('duration_seconds'))
                )
                .filter(
                    Q(
                        content_type__app_label='films',
                        content_type__model='film',
                        object_id__in=Film.objects.values('pk'),
                    )
                    | Q(
                        content_type__app_label='series',
                        content_type__model='episode',
                        object_id__in=Episode.objects.values('pk'),
                    )
                )
                .select_related('content_type')
                .order_by('-updated_at')[:20]
            )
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

    def get_serializer_class(self):
        if active_member_profile(self.request):
            return ProfileMediaListSerializer
        return self.serializer_class

    def get_queryset(self):
        profile = active_member_profile(self.request)
        if profile:
            now = timezone.now()
            return (
                ProfileMediaState.objects.filter(profile=profile, state='saved')
                .filter(
                    Q(
                        content_type__app_label='films',
                        content_type__model='film',
                        object_id__in=Film.objects.filter(
                            est_publie=True,
                        ).values('pk'),
                    )
                    | Q(
                        content_type__app_label='films',
                        content_type__model='trailer',
                        object_id__in=Trailer.objects.values('pk'),
                    )
                    | Q(
                        content_type__app_label='series',
                        content_type__model='serie',
                        object_id__in=Serie.objects.filter(
                            Q(statut='publie')
                            | Q(
                                statut='programme',
                                date_programmation__lte=now,
                            )
                        ).values('pk'),
                    )
                    | Q(
                        content_type__app_label='tendances',
                        content_type__model='tendance',
                        object_id__in=published_tendances().values('pk'),
                    )
                )
                .select_related('content_type')
                .order_by('-updated_at')
            )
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
                | Q(trailer__isnull=False)
            )
            .filter(
                Q(film__isnull=False)
                | Q(serie__isnull=False)
                | Q(tendance__isnull=False)
                | Q(trailer__isnull=False)
            )
            .select_related('film', 'serie', 'tendance', 'trailer', 'trailer__film')
        )


class MyListItemView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    def delete(self, request, pk):
        profile = active_member_profile(request)
        if profile:
            item = get_object_or_404(
                ProfileMediaState.objects.filter(
                    profile=profile,
                    state='saved',
                ),
                pk=pk,
            )
            item.delete()
            return Response(status=status.HTTP_204_NO_CONTENT)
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
        if request.auth and request.auth.get('account_type') == 'member':
            try:
                change_member_account_password(
                    request.user,
                    request.auth.get('member_profile_id'),
                    serializer.validated_data['current_password'],
                    serializer.validated_data['new_password'],
                )
            except ValueError as exc:
                return Response({'detail': str(exc)}, status=status.HTTP_400_BAD_REQUEST)
            return Response(status=204)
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
        profile = active_member_profile(request)
        in_list = (
            profile_media_state_queryset(profile, 'saved', serie).exists()
            if profile
            else UserList.objects.filter(
                utilisateur=request.user,
                serie=serie,
            ).exists()
        )
        return Response({'in_list': in_list})

    def post(self, request, pk):
        serie = self.get_serie(pk)
        profile = active_member_profile(request)
        if profile:
            in_list = toggle_profile_media_state(profile, 'saved', serie)
            return Response({'in_list': in_list})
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
        profile = active_member_profile(request)
        in_list = (
            profile_media_state_queryset(profile, 'saved', film).exists()
            if profile
            else UserList.objects.filter(
                utilisateur=request.user,
                film=film,
            ).exists()
        )
        return Response({'in_list': in_list})

    def post(self, request, slug):
        film = self.get_film(slug)
        profile = active_member_profile(request)
        if profile:
            in_list = toggle_profile_media_state(profile, 'saved', film)
            return Response({'in_list': in_list})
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


class FilmPlaybackIdentityView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    def post(self, request, slug):
        film = get_object_or_404(Film.objects.filter(est_publie=True), slug=slug)
        subscription = current_subscription(request.user)
        is_subscription_exempt = is_superuser_account(request)
        if not subscription and not is_subscription_exempt:
            return Response(
                {'detail': 'Un abonnement actif est requis pour regarder ce contenu.'},
                status=403,
            )
        with transaction.atomic():
            type(request.user)._default_manager.select_for_update().get(
                pk=request.user.pk,
            )
            if subscription:
                active_since = timezone.now() - timedelta(seconds=90)
                active_count = PlaybackSession.objects.filter(
                    user=request.user,
                    last_heartbeat_at__gte=active_since,
                ).count()
                if active_count >= subscription.max_screens:
                    return Response(
                        {'detail': 'Le nombre maximal d’écrans simultanés de votre abonnement est atteint.'},
                        status=409,
                    )
            identity = create_playback_token(request, 'film', film.pk)
            PlaybackSession.objects.create(
                session_id=identity['session_id'],
                user=request.user,
                content_type='film',
                content_id=film.pk,
                content_title=film.titre,
            )
        max_quality = subscription.max_quality if subscription else 'ULTRA_HD'
        return Response({**identity, 'max_quality': max_quality})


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
        is_subscription_exempt = is_superuser_account(request)
        if not subscription and not is_subscription_exempt:
            return Response({'detail': 'Un abonnement actif est requis pour regarder ce contenu.'}, status=403)
        with transaction.atomic():
            type(request.user)._default_manager.select_for_update().get(pk=request.user.pk)
            if subscription:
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
        max_quality = subscription.max_quality if subscription else 'ULTRA_HD'
        return Response({**identity, 'max_quality': max_quality})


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
        profile = active_member_profile(request)
        in_list = (
            profile_media_state_queryset(profile, 'saved', trend).exists()
            if profile
            else UserList.objects.filter(
                utilisateur=request.user,
                tendance=trend,
            ).exists()
        )
        return Response({'in_list': in_list})

    def post(self, request, slug):
        trend = self.get_trend(slug)
        profile = active_member_profile(request)
        if profile:
            in_list = toggle_profile_media_state(profile, 'saved', trend)
            return Response({'in_list': in_list})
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
        profile = active_member_profile(request)
        return Response(
            toggle_tendance_like(
                request.user,
                profile=profile,
                tendance=tendance,
            )
        )


class TendanceEpisodeLikeView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    def post(self, request, episode_id):
        episode = get_object_or_404(
            TendanceEpisode.objects.select_related('saison__tendance'),
            pk=episode_id,
            statut='publie',
        )
        profile = active_member_profile(request)
        return Response(
            toggle_tendance_like(
                request.user,
                profile=profile,
                episode=episode,
            )
        )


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


def toggle_tendance_like(user, *, profile=None, tendance=None, episode=None):
    target = episode or tendance
    target_model = TendanceEpisode if episode else Tendance
    if profile:
        with transaction.atomic():
            liked = toggle_profile_media_state(profile, 'liked', target)
            target_model.objects.filter(pk=target.pk).update(
                likes=F('likes') + (1 if liked else -1),
            )
        target.refresh_from_db(fields=['likes'])
        return {'liked': liked, 'likes': target.likes}

    filters = {'utilisateur': user, 'tendance': tendance, 'episode': episode}
    existing = TendanceLike.objects.filter(**filters).first()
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


def active_news_profile(request):
    token = getattr(request, 'auth', None)
    if not token or token.get('account_type') != 'member':
        return None
    return get_object_or_404(
        Profile.objects.filter(
            user=request.user,
            is_main_profile=False,
            is_locked=False,
            is_suspended=False,
        ).exclude(account_password_hash=''),
        pk=token.get('member_profile_id'),
    )


def news_comment_queryset(request):
    user = request.user
    user_likes = (
        NewsCommentLike.objects.filter(user=user, profile=active_news_profile(request))
        if user.is_authenticated
        else NewsCommentLike.objects.none()
    )
    return (
        NewsComment.objects.select_related('author', 'author_profile')
        .annotate(likes_count=Count('likes'))
        .prefetch_related(Prefetch('likes', queryset=user_likes, to_attr='user_likes'))
    )


class PostListView(ListAPIView):
    serializer_class = PostSerializer
    pagination_class = CatalogPagination
    permission_classes = [permissions.AllowAny]

    def get_queryset(self):
        comment_queryset = news_comment_queryset(self.request)
        recent_comments = (
            comment_queryset.filter(parent__isnull=True)
            .prefetch_related(Prefetch(
                'replies',
                queryset=news_comment_queryset(self.request).order_by('-created_at', '-pk'),
            ))
            .order_by('-created_at', '-pk')[:3]
        )
        return (
            Post.objects.annotate(comments_count=Count('comments'))
            .prefetch_related(
                Prefetch('comments', queryset=recent_comments, to_attr='recent_comments'),
                'likes',
            )
            .order_by('-created_at')
        )

class NewsReactionView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    def post(self, request, post_id):
        serializer = NewsReactionSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        emoji = serializer.validated_data['emoji']

        with transaction.atomic():
            post = get_object_or_404(Post.objects.select_for_update(), pk=post_id)
            profile = active_news_profile(request)
            existing_reactions = list(
                NewsLike.objects.select_for_update()
                .filter(post=post, user=request.user, profile=profile)
                .order_by('-created_at', '-pk')
            )
            current_reaction = existing_reactions[0] if existing_reactions else None
            duplicate_ids = [reaction.pk for reaction in existing_reactions[1:]]
            if duplicate_ids:
                NewsLike.objects.filter(pk__in=duplicate_ids).delete()

            if current_reaction is None:
                NewsLike.objects.create(
                    post=post,
                    user=request.user,
                    profile=profile,
                    emoji=emoji,
                )
                liked = True
            elif current_reaction.emoji == emoji:
                current_reaction.delete()
                liked = False
            else:
                current_reaction.emoji = emoji
                current_reaction.save(update_fields=['emoji'])
                liked = True

            reaction_counts = {
                row['emoji']: row['count']
                for row in NewsLike.objects.filter(post=post)
                .values('emoji')
                .annotate(count=Count('id'))
            }
            user_reactions = sorted(
                NewsLike.objects.filter(
                    post=post,
                    user=request.user,
                    profile=profile,
                )
                .values_list('emoji', flat=True)
                .distinct()
            )

        return Response({
            'liked': liked,
            'emoji': emoji if liked else None,
            'likes_count': sum(reaction_counts.values()),
            'reaction_counts': reaction_counts,
            'user_reactions': user_reactions,
        })


class NewsCommentListView(ListAPIView):
    serializer_class = NewsCommentSerializer
    pagination_class = CatalogPagination
    permission_classes = [permissions.AllowAny]

    def get_queryset(self):
        return news_comment_queryset(self.request).filter(
            post_id=self.kwargs['post_id'],
            parent__isnull=True,
        ).prefetch_related(Prefetch(
            'replies',
            queryset=news_comment_queryset(self.request).order_by('-created_at', '-pk'),
        )).order_by('-created_at', '-pk')

    def list(self, request, *args, **kwargs):
        get_object_or_404(Post, pk=self.kwargs['post_id'])
        return super().list(request, *args, **kwargs)


class NewsCommentCreateView(CreateAPIView):
    serializer_class = NewsCommentSerializer
    permission_classes = [permissions.IsAuthenticated]

    def perform_create(self, serializer):
        post = get_object_or_404(Post, pk=self.kwargs['post_id'])
        serializer.save(
            post=post,
            author=self.request.user,
            author_profile=active_news_profile(self.request),
        )


class NewsCommentLikeView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    def post(self, request, comment_id):
        with transaction.atomic():
            comment = get_object_or_404(
                NewsComment.objects.select_for_update(),
                pk=comment_id,
            )
            profile = active_news_profile(request)
            identity = {'profile': profile}
            if profile is None:
                identity['user'] = request.user
            like, created = NewsCommentLike.objects.get_or_create(
                comment=comment,
                defaults={'user': request.user},
                **identity,
            )
            if not created:
                like.delete()
            likes_count = NewsCommentLike.objects.filter(comment=comment).count()

        return Response({
            'liked': created,
            'likes_count': likes_count,
        })


class AdminDashboardView(APIView):
    permission_classes = [permissions.IsAuthenticated, IsAdminStaff]

    def get(self, request):
        apps = []
        for app in django_admin.site.get_app_list(request):
            app_models = []
            for model in app['models']:
                model_permissions = model.get('perms', {})
                app_models.append({
                    'name': model['name'],
                    'app_label': model['model']._meta.app_label,
                    'model_name': model['model']._meta.model_name,
                    'can_add': bool(model_permissions.get('add')),
                    'can_change': bool(model_permissions.get('change')),
                    'can_view': bool(model_permissions.get('view')),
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
            'is_superuser': request.user.is_superuser,
            'films_count': Film.objects.count() if request.user.is_superuser else None,
            'series_count': Serie.objects.count() if request.user.is_superuser else None,
            'posts_count': Post.objects.count() if request.user.is_superuser else None,
            'apps': apps,
            'recent_actions': recent_actions,
            'team_management': (
                request.user.is_superuser
                or GroupManagementGrant.objects.filter(
                    user=request.user,
                    group__in=request.user.groups.all(),
                ).exists()
            ),
            'can_create_group': (
                request.user.is_superuser
                or request.user.has_perm('auth.add_group')
            ),
        })


def _manageable_admin_groups(user):
    groups = Group.objects.all()
    if not user.is_superuser:
        groups = groups.filter(
            pk__in=user.groups.values('pk'),
            management_grants__user=user,
        )
    return groups.order_by('name')


def _manageable_group_permissions():
    permission_scope = Q(pk__in=[])
    for app_label, model_name in _ADMIN_OWNED_CONTENT_MODELS:
        permission_scope |= Q(
            content_type__app_label=app_label,
            content_type__model=model_name,
        )
    return Permission.objects.filter(permission_scope).select_related('content_type')


def _group_permission_data(permission):
    return {
        'id': str(permission.pk),
        'label': f'{permission.content_type.app_label} — {permission.name}',
    }


def _group_permissions_data(group):
    return [
        _group_permission_data(permission)
        for permission in group.permissions.select_related(
            'content_type',
        ).order_by('content_type__app_label', 'codename')
    ]


def _positive_identifier(value):
    if (
        isinstance(value, bool)
        or not isinstance(value, (int, str))
        or (isinstance(value, str) and not value.isdecimal())
    ):
        raise ValueError
    identifier = int(value)
    if identifier < 1:
        raise ValueError
    return identifier


def _team_member_data(user, actor, managers, can_delegate):
    is_manager = user.pk in managers
    return {
        'id': str(user.pk),
        'name': user.get_full_name() or user.get_username(),
        'username': user.get_username(),
        'email': user.email,
        'is_manager': is_manager,
        'can_remove': (
            can_delegate
            or (user.pk != actor.pk and not is_manager and not user.is_superuser)
        ),
    }


class AdminGroupManagementView(APIView):
    permission_classes = [permissions.IsAuthenticated, IsAdminStaff]
    parser_classes = [JSONParser, FormParser, MultiPartParser]

    def get(self, request):
        if not request.user.is_superuser and not GroupManagementGrant.objects.filter(
            user=request.user,
            group__in=request.user.groups.all(),
        ).exists():
            return Response(
                {'detail': 'Vous ne gérez aucune équipe.'},
                status=status.HTTP_403_FORBIDDEN,
            )

        groups = _manageable_admin_groups(request.user)
        requested_group_id = request.query_params.get('group_id')
        if requested_group_id:
            try:
                requested_group_id = int(requested_group_id)
            except (TypeError, ValueError):
                return Response(
                    {'detail': 'Identifiant de groupe invalide.'},
                    status=status.HTTP_400_BAD_REQUEST,
                )
            selected_group = groups.filter(pk=requested_group_id).first()
        else:
            selected_group = (
                groups.filter(name=DEFAULT_CONTENT_GROUP_NAME).first()
                or groups.first()
            )
        if requested_group_id and selected_group is None:
            return Response(
                {'detail': 'Cette équipe ne fait pas partie de votre périmètre.'},
                status=status.HTTP_403_FORBIDDEN,
            )

        can_delegate = request.user.is_superuser
        editable_permissions = (
            _manageable_group_permissions().order_by(
                'content_type__app_label',
                'codename',
            )
            if can_delegate
            else ()
        )
        members = []
        users = []
        group_permissions = []
        if selected_group:
            group_permissions = _group_permissions_data(selected_group)
            member_queryset = selected_group.user_set.order_by('username', 'email')
            manager_ids = set(
                GroupManagementGrant.objects.filter(
                    group=selected_group,
                    user__in=member_queryset,
                ).values_list('user_id', flat=True)
            )
            members = [
                _team_member_data(user, request.user, manager_ids, can_delegate)
                for user in member_queryset
            ]

            query = request.query_params.get('q', '').strip()[:100]
            if query:
                User = get_user_model()
                users = [
                    {
                        'id': str(user.pk),
                        'name': user.get_full_name() or user.get_username(),
                        'username': user.get_username(),
                        'email': user.email,
                    }
                    for user in User._default_manager.filter(is_active=True)
                    .exclude(pk__in=member_queryset.values('pk'))
                    .filter(
                        Q(username__istartswith=query)
                        | Q(email__istartswith=query)
                        | Q(first_name__istartswith=query)
                        | Q(last_name__istartswith=query)
                    )
                    .order_by('username', 'email')[:20]
                ]

        return Response({
            'groups': [{'id': str(group.pk), 'name': group.name} for group in groups],
            'group_id': str(selected_group.pk) if selected_group else '',
            'permissions': group_permissions,
            'permission_options': [
                _group_permission_data(permission)
                for permission in editable_permissions
            ],
            'can_edit_permissions': can_delegate,
            'members': members,
            'users': users,
            'can_delegate': can_delegate,
        })

    def post(self, request):
        group_id = request.data.get('group_id')
        user_id = request.data.get('user_id')
        manage_members = request.data.get('manage_members', False)
        if not group_id or not user_id or not isinstance(manage_members, bool):
            return Response(
                {'detail': 'Sélectionnez un compte et un groupe valides.'},
                status=status.HTTP_400_BAD_REQUEST,
            )
        try:
            group_id = int(group_id)
            user_id = int(user_id)
        except (TypeError, ValueError):
            return Response(
                {'detail': 'Identifiant de compte ou de groupe invalide.'},
                status=status.HTTP_400_BAD_REQUEST,
            )
        if manage_members and not request.user.is_superuser:
            return Response(
                {'detail': 'Seul un superutilisateur peut déléguer la gestion d’une équipe.'},
                status=status.HTTP_403_FORBIDDEN,
            )

        group = _manageable_admin_groups(request.user).filter(pk=group_id).first()
        if group is None:
            return Response(
                {'detail': 'Cette équipe ne fait pas partie de votre périmètre.'},
                status=status.HTTP_403_FORBIDDEN,
            )
        User = get_user_model()
        member = User._default_manager.filter(pk=user_id, is_active=True).first()
        if member is None:
            return Response(
                {'detail': 'Ce compte est introuvable ou désactivé.'},
                status=status.HTTP_404_NOT_FOUND,
            )

        with transaction.atomic():
            if not member.is_staff:
                member.is_staff = True
                member.save(update_fields=['is_staff'])
            group.user_set.add(member)
            if request.user.is_superuser:
                if manage_members:
                    GroupManagementGrant.objects.update_or_create(
                        group=group,
                        user=member,
                        defaults={'granted_by': request.user},
                    )
                else:
                    GroupManagementGrant.objects.filter(
                        group=group,
                        user=member,
                    ).delete()

        return Response({'detail': 'Le compte a été ajouté à l’équipe.'})

    def patch(self, request):
        if not request.user.is_superuser:
            return Response(
                {'detail': 'Seul un superutilisateur peut modifier les fonctionnalités d’une équipe.'},
                status=status.HTTP_403_FORBIDDEN,
            )

        remove_permission_ids = request.data.get('remove_permission_ids')
        if remove_permission_ids is not None:
            if not isinstance(remove_permission_ids, list) or not remove_permission_ids:
                return Response(
                    {'detail': 'Sélectionnez une ou plusieurs fonctionnalités à retirer.'},
                    status=status.HTTP_400_BAD_REQUEST,
                )
            try:
                group_id = _positive_identifier(request.data.get('group_id'))
                remove_permission_ids = [
                    _positive_identifier(permission_id)
                    for permission_id in remove_permission_ids
                ]
            except ValueError:
                return Response(
                    {'detail': 'Identifiant de groupe ou de permission invalide.'},
                    status=status.HTTP_400_BAD_REQUEST,
                )
            if len(set(remove_permission_ids)) != len(remove_permission_ids):
                return Response(
                    {'detail': 'La liste de permissions contient des doublons.'},
                    status=status.HTTP_400_BAD_REQUEST,
                )
            group = Group.objects.filter(pk=group_id).first()
            if group is None:
                return Response(
                    {'detail': 'Cette équipe est introuvable.'},
                    status=status.HTTP_404_NOT_FOUND,
                )
            permissions_to_remove = list(
                _manageable_group_permissions().filter(
                    pk__in=remove_permission_ids,
                )
            )
            if len(permissions_to_remove) != len(remove_permission_ids):
                return Response(
                    {'detail': 'Une ou plusieurs fonctionnalités ne peuvent pas être retirées ici.'},
                    status=status.HTTP_400_BAD_REQUEST,
                )
            with transaction.atomic():
                group.permissions.remove(*permissions_to_remove)
            return Response({'permissions': _group_permissions_data(group)})

        group_id = request.data.get('group_id')
        permission_ids = request.data.get('permission_ids')
        if not group_id or not isinstance(permission_ids, list):
            return Response(
                {'detail': 'Sélectionnez un groupe et une liste de permissions valides.'},
                status=status.HTTP_400_BAD_REQUEST,
            )
        try:
            group_id = _positive_identifier(group_id)
            permission_ids = [
                _positive_identifier(permission_id)
                for permission_id in permission_ids
            ]
        except ValueError:
            return Response(
                {'detail': 'Identifiant de groupe ou de permission invalide.'},
                status=status.HTTP_400_BAD_REQUEST,
            )
        if len(set(permission_ids)) != len(permission_ids):
            return Response(
                {'detail': 'La liste de permissions contient des doublons.'},
                status=status.HTTP_400_BAD_REQUEST,
            )

        group = Group.objects.filter(pk=group_id).first()
        if group is None:
            return Response(
                {'detail': 'Cette équipe est introuvable.'},
                status=status.HTTP_404_NOT_FOUND,
            )

        manageable_permissions = _manageable_group_permissions()
        selected_permissions = list(
            manageable_permissions.filter(pk__in=permission_ids)
        )
        if len(selected_permissions) != len(permission_ids):
            return Response(
                {'detail': 'Une ou plusieurs permissions ne sont pas modifiables.'},
                status=status.HTTP_400_BAD_REQUEST,
            )

        current_managed_permissions = list(
            group.permissions.filter(pk__in=manageable_permissions.values('pk'))
        )
        with transaction.atomic():
            if current_managed_permissions:
                group.permissions.remove(*current_managed_permissions)
            if selected_permissions:
                group.permissions.add(*selected_permissions)

        return Response({'permissions': _group_permissions_data(group)})

    def delete(self, request):
        group_id = request.query_params.get('group_id')
        user_id = request.query_params.get('user_id')
        if not group_id or not user_id:
            return Response(
                {'detail': 'Le groupe et le compte sont obligatoires.'},
                status=status.HTTP_400_BAD_REQUEST,
            )
        try:
            group_id = int(group_id)
            user_id = int(user_id)
        except (TypeError, ValueError):
            return Response(
                {'detail': 'Identifiant de compte ou de groupe invalide.'},
                status=status.HTTP_400_BAD_REQUEST,
            )

        group = _manageable_admin_groups(request.user).filter(pk=group_id).first()
        if group is None:
            return Response(
                {'detail': 'Cette équipe ne fait pas partie de votre périmètre.'},
                status=status.HTTP_403_FORBIDDEN,
            )
        User = get_user_model()
        member = group.user_set.filter(pk=user_id).first()
        if member is None:
            return Response(
                {'detail': 'Ce compte ne fait pas partie de cette équipe.'},
                status=status.HTTP_404_NOT_FOUND,
            )
        if not request.user.is_superuser and (
            member.pk == request.user.pk
            or member.is_superuser
            or GroupManagementGrant.objects.filter(group=group, user=member).exists()
        ):
            return Response(
                {'detail': 'Vous ne pouvez pas retirer ce gestionnaire.'},
                status=status.HTTP_403_FORBIDDEN,
            )

        with transaction.atomic():
            if request.user.is_superuser:
                GroupManagementGrant.objects.filter(group=group, user=member).delete()
            group.user_set.remove(member)

        return Response(status=status.HTTP_204_NO_CONTENT)


_ADMIN_SECRET_FIELD_NAMES = {'password', 'secret', 'token', 'key'}
_ADMIN_PAGE_SIZE = 25
_ADMIN_CHOICE_LIMIT = 500
_ADMIN_OWNED_CONTENT_MODELS = {
    ('films', 'film'),
    ('films', 'trailer'),
    ('films', 'filmpart'),
    ('series', 'serie'),
    ('series', 'saison'),
    ('series', 'episode'),
    ('tendances', 'tendance'),
    ('tendances', 'tendancesaison'),
    ('tendances', 'tendanceepisode'),
    ('tendances', 'tendancetrailer'),
    ('actualite', 'post'),
}
_ADMIN_OWNED_PARENT_LOOKUPS = {
    ('films', 'trailer'): ('films', 'film', 'film'),
    ('films', 'filmpart'): ('films', 'film', 'film'),
    ('series', 'saison'): ('series', 'serie', 'serie'),
    ('series', 'episode'): ('series', 'serie', 'saison__serie'),
    ('tendances', 'tendancesaison'): ('tendances', 'tendance', 'tendance'),
    ('tendances', 'tendanceepisode'): (
        'tendances',
        'tendance',
        'saison__tendance',
    ),
    ('tendances', 'tendancetrailer'): (
        'tendances',
        'tendance',
        'tendance',
    ),
}


def _admin_owned_queryset(queryset, user):
    if user.is_superuser:
        return queryset

    model = queryset.model
    model_key = (model._meta.app_label, model._meta.model_name)
    if model_key not in _ADMIN_OWNED_CONTENT_MODELS:
        return queryset

    content_type = ContentType.objects.get_for_model(model)
    owner_ids = ContentOwnership.objects.filter(
        owner=user,
        content_type=content_type,
    ).values('object_id')
    ownership_filter = Q(pk__in=owner_ids)

    for owner_field in ('createur', 'author'):
        try:
            model._meta.get_field(owner_field)
        except FieldDoesNotExist:
            continue
        ownership_filter |= Q(**{owner_field: user})

    parent_lookup = _ADMIN_OWNED_PARENT_LOOKUPS.get(model_key)
    if parent_lookup:
        parent_app, parent_model, relation = parent_lookup
        parent = apps.get_model(parent_app, parent_model)
        owned_parents = _admin_owned_queryset(
            parent._base_manager.all(),
            user,
        ).values('pk')
        ownership_filter |= Q(**{f'{relation}__in': owned_parents})

    return queryset.filter(ownership_filter).distinct()


def _admin_scope_form_fields(form, user):
    if user.is_superuser:
        return

    for field in form.fields.values():
        if isinstance(field, (forms.ModelChoiceField, forms.ModelMultipleChoiceField)):
            field.queryset = _admin_owned_queryset(field.queryset, user)

    for owner_field in ('createur', 'author'):
        if owner_field not in form.fields:
            continue
        field = form.fields[owner_field]
        field.initial = user.pk
        field.disabled = True
        form.initial[owner_field] = user.pk


def _admin_set_content_author(instance, user):
    if user.is_superuser:
        return
    for owner_field in ('createur', 'author'):
        try:
            instance._meta.get_field(owner_field)
        except FieldDoesNotExist:
            continue
        setattr(instance, owner_field, user)


def _admin_record_content_owner(instance, user):
    model_key = (instance._meta.app_label, instance._meta.model_name)
    if model_key not in _ADMIN_OWNED_CONTENT_MODELS:
        return
    ContentOwnership.objects.get_or_create(
        content_type=ContentType.objects.get_for_model(instance),
        object_id=instance.pk,
        defaults={'owner': user},
    )


def _admin_record_formset_owners(formsets, user):
    if user.is_superuser:
        return
    for formset in formsets:
        for instance in getattr(formset, 'new_objects', ()):
            _admin_record_content_owner(instance, user)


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
            {'value': str(item.pk), 'label': str(field.label_from_instance(item))}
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
        formset = formset_class(
            instance=instance,
            queryset=_admin_owned_queryset(
                inline.model._default_manager.all(),
                request.user,
            ),
        )
        fieldsets = _admin_fieldset_names(inline.get_fieldsets(request, instance))
        visible_names = {
            name for fieldset in fieldsets for name in fieldset['fields']
        }

        def schema_for_form(form):
            _admin_scope_form_fields(form, request.user)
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
            queryset=_admin_owned_queryset(
                inline.model._default_manager.all(),
                request.user,
            ),
        )
        for form in formset.forms:
            _admin_scope_form_fields(form, request.user)
        _admin_scope_form_fields(formset.empty_form, request.user)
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


def _admin_request_form_data(data):
    if hasattr(data, 'getlist'):
        return data.copy()
    return dict(data)


def _admin_form_schema(model, model_admin, request, instance=None):
    form_class = model_admin.get_form(request, instance, change=instance is not None)
    initial = (
        model_admin.get_changeform_initial_data(request)
        if instance is None
        else None
    )
    form = form_class(instance=instance, initial=initial)
    _admin_scope_form_fields(form, request.user)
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


class AdminFilmTitleSuggestionsView(APIView):
    permission_classes = [permissions.IsAuthenticated, IsAdminStaff]

    def get(self, request):
        if not request.user.has_perm('films.add_film'):
            return Response(
                {'detail': 'Vous ne pouvez pas ajouter de film.'},
                status=status.HTTP_403_FORBIDDEN,
            )

        content_type = ContentType.objects.get_for_model(Film)
        ownership_records = ContentOwnership.objects.filter(content_type=content_type)
        recorded_film_ids = set(ownership_records.values_list('object_id', flat=True))
        owned_film_ids = set(
            ownership_records.filter(owner=request.user).values_list('object_id', flat=True)
        )
        legacy_film_ids = set()
        for object_id in LogEntry.objects.filter(
            user=request.user,
            content_type=content_type,
            action_flag=ADDITION,
        ).values_list('object_id', flat=True):
            if object_id.isdecimal():
                film_id = int(object_id)
                if film_id not in recorded_film_ids:
                    legacy_film_ids.add(film_id)

        titles = (
            Film.objects.filter(pk__in=owned_film_ids | legacy_film_ids)
            .order_by('titre')
            .values_list('titre', flat=True)
            .distinct()[:100]
        )
        return Response({'titles': list(titles)})


class AdminModelCollectionView(APIView):
    permission_classes = [permissions.IsAuthenticated, IsAdminStaff]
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

        queryset = _admin_owned_queryset(
            model_admin.get_queryset(django_request),
            request.user,
        )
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

        request_data = _admin_request_form_data(request.data)
        form_class = model_admin.get_form(django_request, change=False)
        form = form_class(
            data=_admin_normalize_form_data(form_class, request_data),
            files=request.FILES,
        )
        _admin_scope_form_fields(form, request.user)
        if not form.is_valid():
            return Response(
                {'detail': 'Certains champs sont invalides.', 'fields': form.errors},
                status=status.HTTP_400_BAD_REQUEST,
            )
        with transaction.atomic():
            obj = form.save(commit=False)
            _admin_set_content_author(obj, request.user)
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
            _admin_record_content_owner(obj, request.user)
            _admin_record_formset_owners(formsets, request.user)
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
    permission_classes = [permissions.IsAuthenticated, IsAdminStaff]
    parser_classes = [JSONParser, FormParser, MultiPartParser]

    def get_instance(self, request, app_label, model_name, pk):
        model, model_admin = _admin_model(app_label, model_name)
        try:
            pk_value = model._meta.pk.to_python(pk)
        except (ValidationError, TypeError, ValueError) as exc:
            raise Http404 from exc
        queryset = _admin_owned_queryset(model_admin.get_queryset(request), request.user)
        instance = get_object_or_404(queryset, pk=pk_value)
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

        data = _admin_request_form_data(request.data)
        form_class = model_admin.get_form(django_request, instance, change=True)
        for name in form_class.base_fields:
            if _admin_sensitive_field(name) and not data.get(name):
                data[name] = getattr(instance, name, '')
        form_data = _admin_normalize_form_data(form_class, data)
        form = form_class(data=form_data, files=request.FILES, instance=instance)
        _admin_scope_form_fields(form, request.user)
        if not form.is_valid():
            return Response(
                {'detail': 'Certains champs sont invalides.', 'fields': form.errors},
                status=status.HTTP_400_BAD_REQUEST,
            )
        with transaction.atomic():
            obj = form.save(commit=False)
            _admin_set_content_author(obj, request.user)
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
            _admin_record_formset_owners(formsets, request.user)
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
            ContentOwnership.objects.filter(
                content_type=ContentType.objects.get_for_model(instance),
                object_id=instance.pk,
            ).delete()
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
