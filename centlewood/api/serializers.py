from urllib.parse import urlsplit

from django.contrib.auth import authenticate, get_user_model
from django.contrib.auth.hashers import check_password
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError as DjangoValidationError
from django.db.models import Count, Q
from django.utils import timezone
from rest_framework import serializers
from rest_framework.exceptions import AuthenticationFailed
from rest_framework_simplejwt.serializers import TokenObtainPairSerializer
from rest_framework_simplejwt.settings import api_settings

from centlewood.actualite.models import Post
from centlewood.actualite.models import Comment as NewsComment
from centlewood.actualite.models import Like as NewsLike
from centlewood.films.models import Film, FilmPart, Trailer
from centlewood.Maliste.models import PlaybackPosition
from centlewood.Maliste.models import UserList
from centlewood.series.models import Commentaire, Episode, Genre, Saison, Serie
from centlewood.tendances.models import Tendance, TendanceEpisode, TendanceLike
from abonnement.models import Profile, ProfileMediaState, Subscription
from abonnement.services import (
    active_member_profile,
    current_subscription,
    profile_media_state_queryset,
)
from .permissions import is_superuser_account


class UsernameOrEmailTokenObtainPairSerializer(TokenObtainPairSerializer):
    def validate(self, attrs):
        identifier = attrs[self.username_field]
        password = attrs['password']
        request = self.context.get('request')
        member_profile = None
        user = authenticate(
            request=request,
            **{self.username_field: identifier, 'password': password},
        )

        if user is None:
            User = get_user_model()
            candidate = User.objects.filter(email__iexact=identifier).first()
            if candidate is None:
                candidate = User.objects.filter(username__iexact=identifier).first()
            if candidate is not None:
                user = authenticate(
                    request=request,
                    username=candidate.get_username(),
                    password=password,
                )
                if user is None and identifier.strip().casefold() == candidate.email.casefold():
                    profiles = Profile.objects.filter(
                        user=candidate, is_suspended=False, is_locked=False,
                    ).exclude(account_password_hash='')
                    member_profile = next(
                        (profile for profile in profiles if check_password(password, profile.account_password_hash)),
                        None,
                    )
                    if member_profile:
                        user = candidate

        if not api_settings.USER_AUTHENTICATION_RULE(user):
            raise AuthenticationFailed(
                self.error_messages['no_active_account'],
                'no_active_account',
            )

        if member_profile:
            subscription = current_subscription(user)
            if not subscription or subscription.selection_required:
                raise AuthenticationFailed('Ce sous-compte n’a pas accès sans abonnement actif et sélection valide.', code='subscription_unavailable')

        self.user = user
        refresh = self.get_token(user)
        if member_profile:
            refresh['account_type'] = 'member'
            refresh['member_profile_id'] = member_profile.pk
        return {
            'refresh': str(refresh),
            'access': str(refresh.access_token),
        }


class SubscriptionSerializer(serializers.ModelSerializer):
    is_current = serializers.BooleanField(read_only=True)

    class Meta:
        model = Subscription
        fields = ('id', 'plan_type', 'status', 'start_date', 'end_date', 'max_quality', 'max_screens', 'max_profiles', 'selection_required', 'is_current')
        read_only_fields = fields


class ProfileSerializer(serializers.ModelSerializer):
    has_pin = serializers.SerializerMethodField()
    has_account_password = serializers.SerializerMethodField()
    avatar_url = serializers.SerializerMethodField()

    class Meta:
        model = Profile
        fields = ('id', 'name', 'avatar', 'avatar_url', 'is_main_profile', 'is_locked', 'is_suspended', 'has_pin', 'has_account_password', 'created_at')
        read_only_fields = fields

    def get_has_pin(self, obj):
        return bool(obj.pin_code)

    def get_avatar_url(self, obj):
        return file_url(obj.avatar_image) or (obj.avatar if obj.avatar.startswith(('http://', 'https://')) else None)

    def get_has_account_password(self, obj):
        return bool(obj.account_password_hash)


class ProfileCreateSerializer(serializers.Serializer):
    name = serializers.CharField(max_length=60, trim_whitespace=True)
    avatar = serializers.CharField(max_length=255, required=False, allow_blank=True)
    pin_code = serializers.RegexField(r'^\d{4}$', required=False, allow_blank=True, write_only=True)
    account_password = serializers.CharField(min_length=8, max_length=128, trim_whitespace=False, write_only=True)

    def validate_account_password(self, value):
        self._validate_password(value)
        return value

    def _validate_password(self, value):
        try:
            validate_password(value, user=self.context['request'].user)
        except DjangoValidationError as error:
            raise serializers.ValidationError(list(error.messages)) from error


class ProfileMemberUpdateSerializer(serializers.Serializer):
    name = serializers.CharField(max_length=60, trim_whitespace=True, required=False)
    avatar = serializers.CharField(max_length=255, required=False, allow_blank=True)
    avatar_image = serializers.ImageField(required=False, allow_null=True, write_only=True)
    pin_code = serializers.RegexField(r'^\d{4}$', required=False, allow_blank=True, write_only=True)
    account_password = serializers.CharField(min_length=8, max_length=128, trim_whitespace=False, required=False, write_only=True)
    is_suspended = serializers.BooleanField(required=False)

    def validate_account_password(self, value):
        try:
            validate_password(value, user=self.context['request'].user)
        except DjangoValidationError as error:
            raise serializers.ValidationError(list(error.messages)) from error
        return value


def file_url(field):
    if not field:
        return None
    try:
        return field.url
    except (ValueError, AttributeError):
        return None


def hls_url(url):
    if url and urlsplit(url).path.lower().endswith('.m3u8'):
        return url
    return None


def authenticated_media_url(serializer, field):
    request = serializer.context.get('request')
    if not getattr(getattr(request, 'user', None), 'is_authenticated', False):
        return None
    if not is_superuser_account(request) and not current_subscription(request.user):
        return None
    return field if isinstance(field, str) else file_url(field)


class ContinueWatchingSerializer(serializers.ModelSerializer):
    content_type = serializers.SerializerMethodField()
    content_id = serializers.SerializerMethodField()
    title = serializers.SerializerMethodField()
    description = serializers.SerializerMethodField()
    poster = serializers.SerializerMethodField()
    source_url = serializers.SerializerMethodField()
    hls_url = serializers.SerializerMethodField()
    film_slug = serializers.SerializerMethodField()
    series_id = serializers.SerializerMethodField()
    position_seconds = serializers.IntegerField(source='position', read_only=True)
    duration_seconds = serializers.IntegerField(source='duree_totale', read_only=True)
    progress_percent = serializers.SerializerMethodField()

    class Meta:
        model = PlaybackPosition
        fields = (
            'id', 'content_type', 'content_id', 'title', 'description',
            'poster', 'source_url', 'hls_url', 'film_slug', 'series_id',
            'position_seconds', 'duration_seconds', 'progress_percent',
            'date_mise_a_jour',
        )

    def get_content_type(self, obj):
        return 'film' if obj.film_id else 'episode'

    def get_content_id(self, obj):
        return obj.film_id if obj.film_id else obj.episode_id

    def get_title(self, obj):
        if obj.film_id:
            return obj.film.titre
        if obj.episode_id:
            return f'{obj.episode.saison.serie.titre} — {obj.episode.titre}'
        return ''

    def get_description(self, obj):
        if obj.film_id:
            return obj.film.description
        return obj.episode.description if obj.episode_id else ''

    def get_poster(self, obj):
        if obj.film_id:
            return file_url(obj.film.poster)
        if obj.episode_id:
            return file_url(obj.episode.saison.serie.poster)
        return None

    def get_source_url(self, obj):
        if obj.film_id:
            return authenticated_media_url(self, obj.film.video_file)
        if obj.episode_id:
            return authenticated_media_url(self, obj.episode.video_url or obj.episode.video_file)
        return None

    def get_hls_url(self, obj):
        return hls_url(self.get_source_url(obj))

    def get_film_slug(self, obj):
        return obj.film.slug if obj.film_id else None

    def get_series_id(self, obj):
        if obj.episode_id:
            return obj.episode.saison.serie_id
        return obj.serie_id

    def get_progress_percent(self, obj):
        if obj.duree_totale <= 0:
            return 0
        return min(100, round(obj.position * 100 / obj.duree_totale))


class ProfileContinueWatchingSerializer(serializers.ModelSerializer):
    content_type = serializers.SerializerMethodField()
    content_id = serializers.IntegerField(source='object_id', read_only=True)
    title = serializers.SerializerMethodField()
    description = serializers.SerializerMethodField()
    poster = serializers.SerializerMethodField()
    source_url = serializers.SerializerMethodField()
    hls_url = serializers.SerializerMethodField()
    film_slug = serializers.SerializerMethodField()
    series_id = serializers.SerializerMethodField()
    progress_percent = serializers.SerializerMethodField()
    date_mise_a_jour = serializers.DateTimeField(source='updated_at', read_only=True)

    class Meta:
        model = ProfileMediaState
        fields = (
            'id', 'content_type', 'content_id', 'title', 'description',
            'poster', 'source_url', 'hls_url', 'film_slug', 'series_id',
            'position_seconds', 'duration_seconds', 'progress_percent',
            'date_mise_a_jour',
        )

    def get_target(self, obj):
        return obj.content_object

    def get_content_type(self, obj):
        return 'film' if obj.content_type.model == 'film' else 'episode'

    def get_title(self, obj):
        target = self.get_target(obj)
        if obj.content_type.model == 'film':
            return target.titre
        return f'{target.saison.serie.titre} — {target.titre}'

    def get_description(self, obj):
        return self.get_target(obj).description

    def get_poster(self, obj):
        target = self.get_target(obj)
        poster = target.poster if obj.content_type.model == 'film' else target.saison.serie.poster
        return file_url(poster)

    def get_source_url(self, obj):
        target = self.get_target(obj)
        source = target.video_file if obj.content_type.model == 'film' else (
            target.video_url or target.video_file
        )
        return authenticated_media_url(self, source)

    def get_hls_url(self, obj):
        return hls_url(self.get_source_url(obj))

    def get_film_slug(self, obj):
        target = self.get_target(obj)
        return target.slug if obj.content_type.model == 'film' else None

    def get_series_id(self, obj):
        target = self.get_target(obj)
        return target.saison.serie_id if obj.content_type.model != 'film' else None

    def get_progress_percent(self, obj):
        if obj.duration_seconds <= 0:
            return 0
        return min(100, round(obj.position_seconds * 100 / obj.duration_seconds))


class UserListItemSerializer(serializers.ModelSerializer):
    content_type = serializers.SerializerMethodField()
    content_id = serializers.SerializerMethodField()
    title = serializers.SerializerMethodField()
    description = serializers.SerializerMethodField()
    thumbnail = serializers.SerializerMethodField()
    slug = serializers.SerializerMethodField()

    class Meta:
        model = UserList
        fields = (
            'id', 'content_type', 'content_id', 'title',
            'description', 'thumbnail', 'slug',
        )

    def get_content_type(self, obj):
        if obj.film_id:
            return 'film'
        if obj.serie_id:
            return 'series'
        if obj.tendance_id:
            return 'trend'
        if obj.trailer_id:
            return 'trailer'
        return 'unknown'

    def get_content_id(self, obj):
        return obj.film_id or obj.serie_id or obj.tendance_id or obj.trailer_id

    def get_title(self, obj):
        item = obj.film or obj.serie or obj.tendance or obj.trailer
        return item.titre if item else ''

    def get_description(self, obj):
        item = obj.film or obj.serie or obj.tendance
        if item:
            return item.description
        if obj.trailer_id and obj.trailer.film_id:
            return obj.trailer.film.description
        return ''

    def get_thumbnail(self, obj):
        item = obj.film or obj.serie or obj.tendance
        if obj.trailer_id:
            item = obj.trailer.film
        return file_url(item.poster) if item else None

    def get_slug(self, obj):
        if obj.film_id:
            return obj.film.slug
        if obj.tendance_id:
            return obj.tendance.slug
        return None


class ProfileMediaListSerializer(serializers.ModelSerializer):
    content_type = serializers.SerializerMethodField()
    content_id = serializers.IntegerField(source='object_id', read_only=True)
    title = serializers.SerializerMethodField()
    description = serializers.SerializerMethodField()
    thumbnail = serializers.SerializerMethodField()
    slug = serializers.SerializerMethodField()

    class Meta:
        model = ProfileMediaState
        fields = (
            'id', 'content_type', 'content_id', 'title',
            'description', 'thumbnail', 'slug',
        )

    def get_target(self, obj):
        return obj.content_object

    def get_content_type(self, obj):
        return {
            ('films', 'film'): 'film',
            ('series', 'serie'): 'series',
            ('tendances', 'tendance'): 'trend',
            ('films', 'trailer'): 'trailer',
        }.get((obj.content_type.app_label, obj.content_type.model), 'unknown')

    def get_title(self, obj):
        target = self.get_target(obj)
        return target.titre

    def get_description(self, obj):
        target = self.get_target(obj)
        if obj.content_type.model == 'trailer':
            return target.film.description if target.film_id else ''
        return target.description

    def get_thumbnail(self, obj):
        target = self.get_target(obj)
        if obj.content_type.model == 'trailer':
            target = target.film
        return file_url(target.poster) if target else None

    def get_slug(self, obj):
        target = self.get_target(obj)
        return target.slug if obj.content_type.model in ('film', 'tendance') else None


class GenreSerializer(serializers.ModelSerializer):
    name = serializers.CharField(source='nom')
    label = serializers.CharField(source='get_nom_display', read_only=True)
    icon = serializers.CharField(source='icone')

    class Meta:
        model = Genre
        fields = ('name', 'label', 'icon')


class FilmSerializer(serializers.ModelSerializer):
    title = serializers.CharField(source='titre')
    slug = serializers.SlugField(read_only=True)
    synopsis = serializers.CharField(read_only=True)
    category = serializers.SerializerMethodField()
    director = serializers.CharField(source='realisateur', read_only=True)
    cast = serializers.CharField(source='acteurs', read_only=True)
    released_at = serializers.DateField(source='date_sortie', read_only=True)
    rating = serializers.FloatField(read_only=True)
    is_trending = serializers.BooleanField(source='est_tendance', read_only=True)
    is_new = serializers.BooleanField(source='est_nouveau', read_only=True)
    video_url = serializers.SerializerMethodField()
    hls_url = serializers.SerializerMethodField()
    has_video = serializers.SerializerMethodField()
    thumbnail = serializers.SerializerMethodField()
    published_at = serializers.DateTimeField(source='date_ajout')
    is_active = serializers.BooleanField(source='est_publie')

    class Meta:
        model = Film
        fields = (
            'id', 'slug', 'title', 'description', 'synopsis', 'category',
            'director', 'cast', 'released_at', 'rating', 'is_trending',
            'is_new', 'video_url', 'hls_url', 'has_video', 'thumbnail', 'published_at',
            'is_active',
        )

    def get_category(self, obj):
        return obj.get_categorie_display_with_emoji()

    def get_video_url(self, obj):
        return authenticated_media_url(self, obj.video_file)

    def get_hls_url(self, obj):
        return hls_url(self.get_video_url(obj))

    def get_has_video(self, obj):
        return bool(file_url(obj.video_file))

    def get_thumbnail(self, obj):
        return file_url(obj.poster)


class FilmPartSerializer(serializers.ModelSerializer):
    order = serializers.IntegerField(source='ordre', read_only=True)
    title = serializers.CharField(source='titre', read_only=True)
    video_url = serializers.SerializerMethodField()
    has_video = serializers.SerializerMethodField()

    class Meta:
        model = FilmPart
        fields = ('id', 'order', 'title', 'description', 'video_url', 'has_video')

    def get_video_url(self, obj):
        return authenticated_media_url(self, obj.video_file)

    def get_has_video(self, obj):
        return bool(file_url(obj.video_file))


class FilmDetailSerializer(FilmSerializer):
    parts = serializers.SerializerMethodField()

    class Meta(FilmSerializer.Meta):
        fields = FilmSerializer.Meta.fields + ('parts',)

    def get_parts(self, obj):
        parts = obj.parties.filter(est_publie=True).order_by('ordre')
        return FilmPartSerializer(parts, many=True, context=self.context).data


class SerieSerializer(serializers.ModelSerializer):
    title = serializers.CharField(source='titre')
    genres = GenreSerializer(many=True, read_only=True)
    video_url = serializers.SerializerMethodField()
    hls_url = serializers.SerializerMethodField()
    has_video = serializers.SerializerMethodField()
    thumbnail = serializers.SerializerMethodField()
    banner_url = serializers.SerializerMethodField()
    published_at = serializers.DateTimeField(source='date_creation')
    is_trending = serializers.BooleanField(source='est_tendance', read_only=True)
    is_active = serializers.SerializerMethodField()

    class Meta:
        model = Serie
        fields = (
            'id', 'title', 'description', 'genres', 'type_serie',
            'video_url', 'hls_url', 'has_video', 'thumbnail', 'banner_url',
            'published_at', 'is_trending', 'is_active',
        )

    def get_video_url(self, obj):
        request = self.context.get('request')
        if not getattr(getattr(request, 'user', None), 'is_authenticated', False):
            return None
        return obj.trailer_url or file_url(obj.trailer_video)

    def get_hls_url(self, obj):
        return hls_url(self.get_video_url(obj))

    def get_thumbnail(self, obj):
        return file_url(obj.poster)

    def get_has_video(self, obj):
        return bool(obj.trailer_url or file_url(obj.trailer_video))

    def get_banner_url(self, obj):
        return file_url(obj.banniere)

    def get_is_active(self, obj):
        return bool(obj.est_publie())


class EpisodeSerializer(serializers.ModelSerializer):
    number = serializers.IntegerField(source='numero')
    season_number = serializers.IntegerField(source='saison.numero', read_only=True)
    title = serializers.CharField(source='titre')
    added_at = serializers.DateTimeField(source='date_ajout', read_only=True)
    video_url = serializers.SerializerMethodField()
    hls_url = serializers.SerializerMethodField()
    has_video = serializers.SerializerMethodField()

    class Meta:
        model = Episode
        fields = (
            'id', 'season_number', 'number', 'title', 'description',
            'video_url', 'hls_url', 'has_video', 'duree', 'added_at',
        )

    def get_video_url(self, obj):
        return authenticated_media_url(self, obj.video_url or obj.video_file)

    def get_hls_url(self, obj):
        return hls_url(self.get_video_url(obj))

    def get_has_video(self, obj):
        return bool(obj.video_url or file_url(obj.video_file))


class CommentaireSerializer(serializers.ModelSerializer):
    content = serializers.CharField(source='contenu', max_length=2000)
    author = serializers.CharField(source='auteur.get_username', read_only=True)
    created_at = serializers.DateTimeField(source='date_creation', read_only=True)

    class Meta:
        model = Commentaire
        fields = ('id', 'content', 'author', 'created_at')
        read_only_fields = ('id', 'author', 'created_at')


class SeasonSerializer(serializers.ModelSerializer):
    number = serializers.IntegerField(source='numero')
    release_date = serializers.DateTimeField(
        source='date_sortie',
        read_only=True,
        allow_null=True,
    )
    episodes = serializers.SerializerMethodField()

    class Meta:
        model = Saison
        fields = ('id', 'number', 'titre', 'description', 'release_date', 'episodes')

    def get_episodes(self, obj):
        now = timezone.now()
        episodes = obj.episodes.filter(
            Q(statut='publie')
            | Q(statut='programme', date_programmation__lte=now)
        ).order_by('numero')
        return EpisodeSerializer(episodes, many=True, context=self.context).data


class SerieDetailSerializer(SerieSerializer):
    seasons = serializers.SerializerMethodField()
    similar_series = serializers.SerializerMethodField()

    class Meta(SerieSerializer.Meta):
        fields = SerieSerializer.Meta.fields + ('seasons', 'similar_series')

    def get_seasons(self, obj):
        now = timezone.now()
        seasons = obj.saisons.filter(
            Q(statut='publie')
            | Q(statut='programme', date_programmation__lte=now)
        ).order_by('numero')
        return SeasonSerializer(seasons, many=True, context=self.context).data

    def get_similar_series(self, obj):
        now = timezone.now()
        series = Serie.objects.filter(
            Q(statut='publie')
            | Q(statut='programme', date_programmation__lte=now)
        ).exclude(pk=obj.pk)
        if obj.genres.exists():
            series = series.filter(genres__in=obj.genres.all()).distinct()
        series = series.prefetch_related('genres').order_by('-date_creation')[:6]
        return SerieSerializer(series, many=True, context=self.context).data


class TendanceEpisodeSerializer(serializers.ModelSerializer):
    season_number = serializers.IntegerField(source='saison.numero', read_only=True)
    number = serializers.IntegerField(source='numero', read_only=True)
    title = serializers.SerializerMethodField()
    video_url = serializers.SerializerMethodField()
    has_video = serializers.SerializerMethodField()
    thumbnail = serializers.SerializerMethodField()
    user_liked = serializers.SerializerMethodField()
    duration_seconds = serializers.IntegerField(source='duree', read_only=True)

    class Meta:
        model = TendanceEpisode
        fields = (
            'id', 'season_number', 'number', 'title', 'description',
            'video_url', 'has_video', 'thumbnail', 'duration_seconds', 'vues', 'likes',
            'user_liked',
        )

    def get_video_url(self, obj):
        return authenticated_media_url(self, obj.video_file)

    def get_title(self, obj):
        return obj.titre or f'Épisode {obj.numero}'

    def get_has_video(self, obj):
        return bool(file_url(obj.video_file))

    def get_thumbnail(self, obj):
        return file_url(obj.thumbnail)

    def get_user_liked(self, obj):
        request = self.context.get('request')
        if not request or not getattr(request.user, 'is_authenticated', False):
            return False
        profile = active_member_profile(request)
        if profile:
            return profile_media_state_queryset(profile, 'liked', obj).exists()
        return TendanceLike.objects.filter(utilisateur=request.user, episode=obj).exists()


class TendanceSerializer(serializers.ModelSerializer):
    title = serializers.SerializerMethodField()
    category = serializers.CharField(source='categorie', read_only=True)
    type = serializers.CharField(source='type_tendance', read_only=True)
    thumbnail = serializers.SerializerMethodField()
    banner_url = serializers.SerializerMethodField()
    trailer_url = serializers.SerializerMethodField()
    episode_count = serializers.SerializerMethodField()
    user_liked = serializers.SerializerMethodField()

    class Meta:
        model = Tendance
        fields = (
            'id', 'slug', 'title', 'description', 'synopsis',
            'category', 'type', 'thumbnail', 'banner_url', 'trailer_url',
            'vues', 'likes', 'episode_count', 'user_liked',
        )

    def get_thumbnail(self, obj):
        return file_url(obj.poster)

    def get_title(self, obj):
        return (
            getattr(obj, 'titre', '')
            or getattr(obj, 'titre_fr', '')
            or getattr(obj, 'titre_en', '')
            or getattr(obj, 'titre_sw', '')
            or getattr(obj, 'titre_rn', '')
        )

    def get_banner_url(self, obj):
        return file_url(obj.banniere)

    def get_trailer_url(self, obj):
        return file_url(obj.trailer_video) or obj.trailer_url

    def get_episode_count(self, obj):
        now = timezone.now()
        return TendanceEpisode.objects.filter(
            saison__tendance=obj,
        ).filter(
            Q(statut='publie')
            | Q(statut='programme', date_programmation__lte=now)
        ).count()

    def get_user_liked(self, obj):
        request = self.context.get('request')
        if not request or not getattr(request.user, 'is_authenticated', False):
            return False
        profile = active_member_profile(request)
        if profile:
            return profile_media_state_queryset(profile, 'liked', obj).exists()
        return TendanceLike.objects.filter(utilisateur=request.user, tendance=obj).exists()


class TendanceDetailSerializer(TendanceSerializer):
    seasons = serializers.SerializerMethodField()

    class Meta(TendanceSerializer.Meta):
        fields = TendanceSerializer.Meta.fields + ('seasons',)

    def get_seasons(self, obj):
        now = timezone.now()
        seasons = obj.saisons.prefetch_related('episodes').order_by('numero')
        return [
            {
                'id': season.pk,
                'number': season.numero,
                'title': season.titre,
                'description': season.description,
                'episodes': TendanceEpisodeSerializer(
                    season.episodes.filter(
                        Q(statut='publie')
                        | Q(statut='programme', date_programmation__lte=now)
                    ).order_by('numero'),
                    many=True,
                    context=self.context,
                ).data,
            }
            for season in seasons
        ]


class PostSerializer(serializers.ModelSerializer):
    image_url = serializers.SerializerMethodField()
    comments_count = serializers.IntegerField(read_only=True)
    recent_comments = serializers.SerializerMethodField()
    likes_count = serializers.IntegerField(source='likes.count', read_only=True)
    reaction_counts = serializers.SerializerMethodField()
    user_reaction = serializers.SerializerMethodField()
    user_reactions = serializers.SerializerMethodField()

    class Meta:
        model = Post
        fields = (
            'id', 'title', 'content', 'image_url', 'created_at',
            'comments_count', 'recent_comments', 'likes_count',
            'reaction_counts', 'user_reaction', 'user_reactions',
        )

    def get_image_url(self, obj):
        return file_url(obj.image)

    def get_recent_comments(self, obj):
        return NewsCommentSerializer(
            getattr(obj, 'recent_comments', []),
            many=True,
            context=self.context,
        ).data

    def get_reaction_counts(self, obj):
        counts = {}
        for like in obj.likes.all():
            counts[like.emoji] = counts.get(like.emoji, 0) + 1
        return counts

    def get_user_reaction(self, obj):
        return next(iter(self.get_user_reactions(obj)), None)

    def get_user_reactions(self, obj):
        request = self.context['request']
        user = request.user
        if not user.is_authenticated:
            return []
        token = request.auth
        profile_id = (
            token.get('member_profile_id')
            if token and token.get('account_type') == 'member'
            else None
        )
        return sorted({
            like.emoji
            for like in obj.likes.all()
            if like.user_id == user.pk and like.profile_id == profile_id
        })


class NewsReactionSerializer(serializers.Serializer):
    emoji = serializers.ChoiceField(choices=('👍', '❤️', '🔥', '😂', '😮', '😢', '😡'))


class NewsCommentSerializer(serializers.ModelSerializer):
    author = serializers.SerializerMethodField()
    author_profile_picture_url = serializers.SerializerMethodField()
    likes_count = serializers.SerializerMethodField()
    user_liked = serializers.SerializerMethodField()
    parent = serializers.PrimaryKeyRelatedField(
        queryset=NewsComment.objects.all(),
        required=False,
        allow_null=True,
        write_only=True,
    )
    parent_id = serializers.IntegerField(read_only=True, allow_null=True)
    replies = serializers.SerializerMethodField()

    class Meta:
        model = NewsComment
        fields = (
            'id', 'content', 'author', 'author_profile_picture_url', 'created_at',
            'parent', 'parent_id', 'replies', 'likes_count', 'user_liked',
        )
        read_only_fields = ('id', 'author', 'created_at', 'parent_id', 'replies')
        extra_kwargs = {'content': {'max_length': 2000}}

    def validate_parent(self, parent):
        if parent is not None:
            post_id = self.context['view'].kwargs['post_id']
            if parent.post_id != post_id or parent.parent_id is not None:
                raise serializers.ValidationError(
                    'Une réponse doit cibler un commentaire principal de cette actualité.'
                )
        return parent

    def get_author_profile_picture_url(self, obj):
        if obj.author_profile_id:
            profile = obj.author_profile
            return file_url(profile.avatar_image) or (
                profile.avatar
                if profile.avatar.startswith(('http://', 'https://'))
                else None
            )
        return file_url(obj.author.profile_picture)

    def get_author(self, obj):
        if obj.author_profile_id:
            return obj.author_profile.name
        return obj.author.get_username()

    def get_likes_count(self, obj):
        if hasattr(obj, 'likes_count'):
            return obj.likes_count
        return obj.likes.count()

    def get_user_liked(self, obj):
        if hasattr(obj, 'user_likes'):
            return bool(obj.user_likes)
        request = self.context.get('request')
        if not request or not request.user.is_authenticated:
            return False
        token = request.auth
        profile_id = (
            token.get('member_profile_id')
            if token and token.get('account_type') == 'member'
            else None
        )
        return obj.likes.filter(
            user=request.user,
            profile_id=profile_id,
        ).exists()

    def get_replies(self, obj):
        if obj.parent_id is not None:
            return []
        return NewsCommentSerializer(
            obj.replies.all(),
            many=True,
            context=self.context,
        ).data


class TrailerSerializer(serializers.ModelSerializer):
    title = serializers.CharField(source='titre')
    description = serializers.SerializerMethodField()
    video_url = serializers.SerializerMethodField()
    hls_url = serializers.SerializerMethodField()
    has_video = serializers.SerializerMethodField()
    thumbnail = serializers.SerializerMethodField()
    published_at = serializers.DateTimeField(source='date_ajout')
    is_active = serializers.SerializerMethodField()

    class Meta:
        model = Trailer
        fields = (
            'id', 'title', 'description', 'video_url', 'hls_url', 'has_video',
            'thumbnail', 'published_at', 'is_active',
        )

    def get_description(self, obj):
        return obj.film.description if obj.film_id else ''

    def get_video_url(self, obj):
        return authenticated_media_url(self, obj.video_file)

    def get_hls_url(self, obj):
        return hls_url(self.get_video_url(obj))

    def get_has_video(self, obj):
        return bool(file_url(obj.video_file))

    def get_thumbnail(self, obj):
        if obj.film_id:
            return file_url(obj.film.poster)
        return None

    def get_is_active(self, obj):
        return not obj.film_id or obj.film.est_publie


class UserProfileSerializer(serializers.ModelSerializer):
    profile_picture_url = serializers.SerializerMethodField()
    profile_picture = serializers.ImageField(required=False, allow_null=True, write_only=True)
    account_type = serializers.SerializerMethodField()
    country_of_origin = serializers.RegexField(
        regex=r'^[A-Z]{2}$',
        required=False,
        allow_blank=True,
    )
    date_of_birth = serializers.DateField(required=False, allow_null=True)

    class Meta:
        model = get_user_model()
        fields = (
            'username', 'email', 'first_name', 'last_name',
            'date_joined', 'profile_picture_url', 'profile_picture',
            'country_of_origin', 'date_of_birth', 'is_staff', 'is_superuser',
            'account_type',
        )
        read_only_fields = (
            'username', 'date_joined', 'profile_picture_url', 'is_staff',
            'is_superuser', 'account_type',
        )

    def get_profile_picture_url(self, obj):
        return file_url(obj.profile_picture)

    def get_account_type(self, obj):
        token = self.context.get('request').auth if self.context.get('request') else None
        return 'member' if token and token.get('account_type') == 'member' else 'owner'

    def validate_date_of_birth(self, value):
        if value and value > timezone.localdate():
            raise serializers.ValidationError('La date de naissance ne peut pas être dans le futur.')
        return value


class UserManagementSerializer(serializers.ModelSerializer):
    class Meta:
        model = get_user_model()
        fields = ('id', 'username', 'email', 'first_name', 'last_name', 'is_active')


class PasswordChangeSerializer(serializers.Serializer):
    current_password = serializers.CharField(write_only=True)
    new_password = serializers.CharField(write_only=True)

    def validate(self, attrs):
        request = self.context['request']
        user = request.user
        member_mode = request.auth and request.auth.get('account_type') == 'member'
        member_profile = None
        if member_mode:
            member_profile = Profile.objects.filter(
                pk=request.auth.get('member_profile_id'), user=user,
                is_main_profile=False, is_locked=False, is_suspended=False,
            ).first()
            current_valid = bool(member_profile and member_profile.account_password_hash and check_password(attrs['current_password'], member_profile.account_password_hash))
        else:
            current_valid = user.check_password(attrs['current_password'])
        if not current_valid:
            raise serializers.ValidationError({
                'current_password': 'Le mot de passe actuel est incorrect.'
            })
        try:
            validate_password(attrs['new_password'], user=user)
        except DjangoValidationError as error:
            raise serializers.ValidationError({
                'new_password': list(error.messages)
            }) from error
        if member_mode and user.check_password(attrs['new_password']):
            raise serializers.ValidationError({'new_password': 'Le mot de passe du sous-compte doit être différent de celui du titulaire.'})
        if any(
            profile.account_password_hash and check_password(attrs['new_password'], profile.account_password_hash)
            for profile in Profile.objects.filter(user=user).exclude(pk=member_profile.pk if member_profile else None).only('account_password_hash')
        ):
            raise serializers.ValidationError({
                'new_password': 'Le mot de passe principal doit être différent de ceux des sous-comptes.'
            })
        return attrs


class UserRegistrationSerializer(serializers.Serializer):
    username = serializers.CharField(max_length=150)
    email = serializers.EmailField()
    country_of_origin = serializers.RegexField(
        regex=r'^[A-Z]{2}$',
        required=False,
        allow_blank=True,
    )
    date_of_birth = serializers.DateField(required=False, allow_null=True)
    password = serializers.CharField(write_only=True, trim_whitespace=False)
    password_confirm = serializers.CharField(write_only=True, trim_whitespace=False)
    accept_terms = serializers.BooleanField()

    def to_internal_value(self, data):
        if data.get('date_of_birth') == '':
            data = data.copy()
            data['date_of_birth'] = None
        return super().to_internal_value(data)

    def validate_username(self, value):
        user_model = get_user_model()
        if user_model.objects.filter(username__iexact=value).exists():
            raise serializers.ValidationError('Ce nom d’utilisateur est déjà utilisé.')
        return value

    def validate_email(self, value):
        user_model = get_user_model()
        if user_model.objects.filter(email__iexact=value).exists():
            raise serializers.ValidationError('Cette adresse e-mail est déjà utilisée.')
        return value

    def validate_date_of_birth(self, value):
        if value and value > timezone.localdate():
            raise serializers.ValidationError('La date de naissance ne peut pas être dans le futur.')
        return value

    def validate(self, attrs):
        if attrs['password'] != attrs['password_confirm']:
            raise serializers.ValidationError({
                'password_confirm': 'Les mots de passe ne correspondent pas.'
            })
        if not attrs['accept_terms']:
            raise serializers.ValidationError({
                'accept_terms': 'Vous devez accepter les conditions d’utilisation.'
            })
        try:
            validate_password(attrs['password'])
        except DjangoValidationError as error:
            raise serializers.ValidationError({
                'password': list(error.messages)
            }) from error
        return attrs

    def create(self, validated_data):
        validated_data.pop('password_confirm')
        password = validated_data.pop('password')
        user = get_user_model().objects.create_user(
            **validated_data,
            password=password,
        )
        return user


class ContactMessageSerializer(serializers.Serializer):
    name = serializers.CharField(max_length=100)
    email = serializers.EmailField()
    subject = serializers.CharField(max_length=150)
    message = serializers.CharField(max_length=5000)

    def validate_subject(self, value):
        if '\r' in value or '\n' in value:
            raise serializers.ValidationError(
                'L’objet ne peut pas contenir de saut de ligne.'
            )
        return value
