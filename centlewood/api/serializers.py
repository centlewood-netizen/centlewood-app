from urllib.parse import urlsplit

from django.contrib.auth import authenticate, get_user_model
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
from centlewood.films.models import Film, Trailer
from centlewood.Maliste.models import PlaybackPosition
from centlewood.Maliste.models import UserList
from centlewood.series.models import Commentaire, Episode, Genre, Saison, Serie
from centlewood.tendances.models import Tendance, TendanceEpisode
from abonnement.models import Profile, Subscription


class UsernameOrEmailTokenObtainPairSerializer(TokenObtainPairSerializer):
    def validate(self, attrs):
        identifier = attrs[self.username_field]
        password = attrs['password']
        request = self.context.get('request')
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

        if not api_settings.USER_AUTHENTICATION_RULE(user):
            raise AuthenticationFailed(
                self.error_messages['no_active_account'],
                'no_active_account',
            )

        self.user = user
        refresh = self.get_token(user)
        return {
            'refresh': str(refresh),
            'access': str(refresh.access_token),
        }


class SubscriptionSerializer(serializers.ModelSerializer):
    is_current = serializers.BooleanField(read_only=True)

    class Meta:
        model = Subscription
        fields = ('id', 'plan_type', 'status', 'start_date', 'end_date', 'max_quality', 'max_screens', 'max_profiles', 'is_current')
        read_only_fields = fields


class ProfileSerializer(serializers.ModelSerializer):
    class Meta:
        model = Profile
        fields = ('id', 'name', 'avatar', 'is_main_profile', 'is_locked', 'created_at')
        read_only_fields = fields


class ProfileCreateSerializer(serializers.Serializer):
    name = serializers.CharField(max_length=60, trim_whitespace=True)
    avatar = serializers.CharField(max_length=255, required=False, allow_blank=True)
    pin_code = serializers.RegexField(r'^\d{4}$', required=False, allow_blank=True, write_only=True)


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
    from abonnement.services import current_subscription
    if not current_subscription(request.user):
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
            return file_url(obj.film.video_file)
        if obj.episode_id:
            return obj.episode.video_url or file_url(obj.episode.video_file)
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
        return 'unknown'

    def get_content_id(self, obj):
        return obj.film_id or obj.serie_id or obj.tendance_id

    def get_title(self, obj):
        item = obj.film or obj.serie or obj.tendance
        return item.titre if item else ''

    def get_description(self, obj):
        item = obj.film or obj.serie or obj.tendance
        return item.description if item else ''

    def get_thumbnail(self, obj):
        item = obj.film or obj.serie or obj.tendance
        return file_url(item.poster) if item else None

    def get_slug(self, obj):
        if obj.film_id:
            return obj.film.slug
        if obj.tendance_id:
            return obj.tendance.slug
        return None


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
    title = serializers.CharField(source='titre', read_only=True)
    video_url = serializers.SerializerMethodField()
    has_video = serializers.SerializerMethodField()
    thumbnail = serializers.SerializerMethodField()
    duration_seconds = serializers.IntegerField(source='duree', read_only=True)

    class Meta:
        model = TendanceEpisode
        fields = (
            'id', 'season_number', 'number', 'title', 'description',
            'video_url', 'has_video', 'thumbnail', 'duration_seconds', 'vues', 'likes',
        )

    def get_video_url(self, obj):
        return authenticated_media_url(self, obj.video_file)

    def get_has_video(self, obj):
        return bool(file_url(obj.video_file))

    def get_thumbnail(self, obj):
        return file_url(obj.thumbnail)


class TendanceSerializer(serializers.ModelSerializer):
    title = serializers.SerializerMethodField()
    category = serializers.CharField(source='categorie', read_only=True)
    type = serializers.CharField(source='type_tendance', read_only=True)
    thumbnail = serializers.SerializerMethodField()
    banner_url = serializers.SerializerMethodField()
    trailer_url = serializers.SerializerMethodField()
    episode_count = serializers.SerializerMethodField()

    class Meta:
        model = Tendance
        fields = (
            'id', 'slug', 'title', 'description', 'synopsis',
            'category', 'type', 'thumbnail', 'banner_url', 'trailer_url',
            'vues', 'likes', 'episode_count',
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
        return obj.saisons.aggregate(total=Count('episodes'))['total'] or 0


class TendanceDetailSerializer(TendanceSerializer):
    seasons = serializers.SerializerMethodField()

    class Meta(TendanceSerializer.Meta):
        fields = TendanceSerializer.Meta.fields + ('seasons',)

    def get_seasons(self, obj):
        seasons = obj.saisons.prefetch_related('episodes').order_by('numero')
        return [
            {
                'id': season.pk,
                'number': season.numero,
                'title': season.titre,
                'description': season.description,
                'episodes': TendanceEpisodeSerializer(
                    season.episodes.filter(statut='publie').order_by('numero'),
                    many=True,
                    context=self.context,
                ).data,
            }
            for season in seasons
        ]


class PostSerializer(serializers.ModelSerializer):
    image_url = serializers.SerializerMethodField()
    comments_count = serializers.IntegerField(source='comments.count', read_only=True)
    likes_count = serializers.IntegerField(source='likes.count', read_only=True)
    reaction_counts = serializers.SerializerMethodField()
    user_reaction = serializers.SerializerMethodField()

    class Meta:
        model = Post
        fields = (
            'id', 'title', 'content', 'image_url', 'created_at',
            'comments_count', 'likes_count', 'reaction_counts', 'user_reaction',
        )

    def get_image_url(self, obj):
        return file_url(obj.image)

    def get_reaction_counts(self, obj):
        counts = {}
        for like in obj.likes.all():
            counts[like.emoji] = counts.get(like.emoji, 0) + 1
        return counts

    def get_user_reaction(self, obj):
        user = self.context['request'].user
        if not user.is_authenticated:
            return None
        return next(
            (like.emoji for like in obj.likes.all() if like.user_id == user.pk),
            None,
        )


class NewsReactionSerializer(serializers.Serializer):
    emoji = serializers.ChoiceField(choices=('👍', '❤️', '🔥', '😂', '😮', '😢', '😡'))


class NewsCommentSerializer(serializers.ModelSerializer):
    author = serializers.CharField(source='author.get_username', read_only=True)

    class Meta:
        model = NewsComment
        fields = ('id', 'content', 'author', 'created_at')
        read_only_fields = ('id', 'author', 'created_at')
        extra_kwargs = {'content': {'max_length': 2000}}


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

    class Meta:
        model = get_user_model()
        fields = (
            'username', 'email', 'first_name', 'last_name',
            'date_joined', 'profile_picture_url', 'is_superuser',
        )
        read_only_fields = (
            'username', 'date_joined', 'profile_picture_url', 'is_superuser',
        )

    def get_profile_picture_url(self, obj):
        return file_url(obj.profile_picture)


class UserManagementSerializer(serializers.ModelSerializer):
    class Meta:
        model = get_user_model()
        fields = ('id', 'username', 'email', 'first_name', 'last_name', 'is_active')


class PasswordChangeSerializer(serializers.Serializer):
    current_password = serializers.CharField(write_only=True)
    new_password = serializers.CharField(write_only=True)

    def validate(self, attrs):
        user = self.context['request'].user
        if not user.check_password(attrs['current_password']):
            raise serializers.ValidationError({
                'current_password': 'Le mot de passe actuel est incorrect.'
            })
        try:
            validate_password(attrs['new_password'], user=user)
        except DjangoValidationError as error:
            raise serializers.ValidationError({
                'new_password': list(error.messages)
            }) from error
        return attrs


class UserRegistrationSerializer(serializers.Serializer):
    username = serializers.CharField(max_length=150)
    email = serializers.EmailField()
    password = serializers.CharField(write_only=True, trim_whitespace=False)
    password_confirm = serializers.CharField(write_only=True, trim_whitespace=False)
    accept_terms = serializers.BooleanField()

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
