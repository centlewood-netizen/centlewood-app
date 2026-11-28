from django.db import models
from django.conf import settings
from django.utils import timezone
from django.utils.text import slugify
from django.utils.translation import gettext_lazy as _


class Tendance(models.Model):
    """Modèle pour une tendance/série TikTok-style"""
    STATUT_CHOICES = [
        ('brouillon', _('Brouillon')),
        ('publie', _('Publié')),
        ('programme', _('Programmé')),
        ('archive', _('Archivé')),
    ]

    TYPE_TENDANCE_CHOICES = [
        ('serie', _('Série')),
        ('mini_série', _('Mini-série')),
        ('anime', _('Anime')),
        ('documentaire', _('Documentaire')),
    ]

    CATEGORY_CHOICES = [
        ('tous', _('🎬 Tous')),
        ('action', _('💥 Action')),
        ('comedie', _('😂 Comédie')),
        ('drame', _('🎭 Drame')),
        ('science_fiction', _('🚀 Science-fiction')),
        ('horreur', _('👻 Horreur')),
        ('romance', _('💖 Romance')),
        ('thriller', _('🕵️ Thriller')),
    ]

    titre = models.CharField(max_length=200, verbose_name="Titre de la tendance")
    slug = models.SlugField(max_length=200, unique=True, blank=True)
    description = models.TextField(verbose_name="Description")
    synopsis = models.TextField(blank=True, verbose_name="Synopsis détaillé")

    poster = models.ImageField(upload_to='tendances/posters/', verbose_name="Poster")
    banniere = models.ImageField(upload_to='tendances/bannieres/', blank=True, null=True, verbose_name="Bannière")
    trailer_video = models.FileField(upload_to='tendances/trailers/', blank=True, null=True, verbose_name="Vidéo trailer")
    trailer_url = models.URLField(blank=True, null=True, verbose_name="URL trailer externe")

    type_tendance = models.CharField(
        max_length=20,
        choices=TYPE_TENDANCE_CHOICES,
        default='serie',
        verbose_name="Type de tendance"
    )
    categorie = models.CharField(
        max_length=100,
        blank=True,
        choices=CATEGORY_CHOICES,
        default='tous',
        verbose_name="Catégorie / Genre",
    )

    date_sortie = models.DateField(verbose_name="Date de sortie", null=True, blank=True)
    duree_episode = models.PositiveIntegerField(
        help_text="Durée moyenne en minutes par épisode",
        verbose_name="Durée épisode",
        default=5
    )
    nombre_saisons = models.PositiveIntegerField(default=1, verbose_name="Nombre de saisons")

    statut = models.CharField(
        max_length=20,
        choices=STATUT_CHOICES,
        default='brouillon',
        verbose_name="Statut"
    )
    date_programmation = models.DateTimeField(blank=True, null=True, verbose_name="Date de programmation")
    est_publie = models.BooleanField(default=False, verbose_name="Est publié")

    createur = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='tendances_crees',
        verbose_name="Créateur"
    )
    date_creation = models.DateTimeField(auto_now_add=True, verbose_name="Date de création")
    date_modification = models.DateTimeField(auto_now=True, verbose_name="Date de modification")

    vues = models.PositiveIntegerField(default=0, verbose_name="Nombre de vues")
    likes = models.PositiveIntegerField(default=0, verbose_name="Nombre de likes")

    class Meta:
        verbose_name = "Tendance"
        verbose_name_plural = "Tendances"
        ordering = ['-date_creation']

    def __str__(self):
        return self.titre

    def save(self, *args, **kwargs):
        if not self.slug:
            self.slug = slugify(self.titre)
        super().save(*args, **kwargs)

    def est_disponible(self):
        if self.statut == 'programme':
            return self.date_programmation and self.date_programmation <= timezone.now()
        return self.statut == 'publie'

    def total_episodes(self):
        return sum(saison.episodes.count() for saison in self.saisons.all())

    def saison_count(self):
        return self.saisons.count()


class TendanceSaison(models.Model):
    """Modèle pour une saison d'une tendance"""
    tendance = models.ForeignKey(
        Tendance,
        on_delete=models.CASCADE,
        related_name='saisons',
        verbose_name="Tendance"
    )
    numero = models.PositiveIntegerField(verbose_name="Numéro de saison")
    titre = models.CharField(max_length=200, blank=True, verbose_name="Titre de la saison")
    description = models.TextField(blank=True, verbose_name="Description")
    date_sortie = models.DateField(blank=True, null=True, verbose_name="Date de sortie")
    poster = models.ImageField(upload_to='tendances/saisons/', blank=True, null=True, verbose_name="Poster saison")

    class Meta:
        verbose_name = "Saison de tendance"
        verbose_name_plural = "Saisons de tendances"
        ordering = ['tendance', 'numero']
        unique_together = ['tendance', 'numero']

    def __str__(self):
        if self.titre:
            return f"{self.tendance.titre} - Saison {self.numero} : {self.titre}"
        return f"{self.tendance.titre} - Saison {self.numero}"

    def nombre_episodes(self):
        return self.episodes.count()


class TendanceEpisode(models.Model):
    """Modèle pour un épisode TikTok-style (vidéo verticale/courte)"""
    STATUT_EPISODE_CHOICES = [
        ('brouillon', _('Brouillon')),
        ('publie', _('Publié')),
        ('programme', _('Programmé')),
    ]

    saison = models.ForeignKey(
        TendanceSaison,
        on_delete=models.CASCADE,
        related_name='episodes',
        verbose_name="Saison"
    )
    numero = models.PositiveIntegerField(verbose_name="Numéro d'épisode")
    titre = models.CharField(max_length=200, verbose_name="Titre de l'épisode")
    description = models.TextField(blank=True, verbose_name="Description")

    video_file = models.FileField(
        upload_to='tendances/episodes/',
        verbose_name="Fichier vidéo (format vertical recommandé)"
    )
    thumbnail = models.ImageField(
        upload_to='tendances/thumbnails/',
        blank=True,
        null=True,
        verbose_name="Miniature"
    )

    duree = models.PositiveIntegerField(help_text="Durée en secondes", verbose_name="Durée", default=60)

    statut = models.CharField(
        max_length=20,
        choices=STATUT_EPISODE_CHOICES,
        default='brouillon',
        verbose_name="Statut"
    )
    date_programmation = models.DateTimeField(blank=True, null=True, verbose_name="Date de programmation")

    date_ajout = models.DateTimeField(auto_now_add=True, verbose_name="Date d'ajout")
    vues = models.PositiveIntegerField(default=0, verbose_name="Vues")
    likes = models.PositiveIntegerField(default=0, verbose_name="Likes")

    class Meta:
        verbose_name = "Épisode de tendance"
        verbose_name_plural = "Épisodes de tendances"
        ordering = ['saison', 'numero']
        unique_together = ['saison', 'numero']

    def __str__(self):
        return f"{self.saison.tendance.titre} S{self.saison.numero}E{self.numero} - {self.titre}"

    def est_disponible(self):
        if self.statut == 'programme':
            return self.date_programmation and self.date_programmation <= timezone.now()
        return self.statut == 'publie'

    def get_tendance(self):
        return self.saison.tendance


class TendanceTrailer(models.Model):
    """Trailer indépendant pour les tendances, visible sur page trailers"""
    tendance = models.ForeignKey(
        Tendance,
        on_delete=models.CASCADE,
        related_name='trailers',
        verbose_name="Tendance"
    )
    titre = models.CharField(max_length=200, verbose_name="Titre du trailer")
    video_file = models.FileField(
        upload_to='tendances/trailers/',
        verbose_name="Fichier vidéo trailer"
    )
    poster = models.ImageField(
        upload_to='tendances/trailers/posters/',
        blank=True,
        null=True,
        verbose_name="Poster du trailer",
    )
    duree = models.PositiveIntegerField(
        help_text="Durée en secondes",
        verbose_name="Durée",
        default=120
    )
    est_principal = models.BooleanField(default=False, verbose_name="Trailer principal")
    date_ajout = models.DateTimeField(auto_now_add=True, verbose_name="Date d'ajout")

    class Meta:
        verbose_name = "Trailer tendance"
        verbose_name_plural = "Trailers tendances"
        ordering = ['-date_ajout']

    def __str__(self):
        return f"{self.tendance.titre} - {self.titre}"


class TendanceVue(models.Model):
    """Modèle pour tracker les vues sur les tendances/épisodes"""
    utilisateur = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name='tendance_vues'
    )
    tendance = models.ForeignKey(
        Tendance,
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name='vue_set'
    )
    episode = models.ForeignKey(
        TendanceEpisode,
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name='vue_set'
    )
    date_vue = models.DateTimeField(auto_now_add=True)
    duree_visionnage = models.IntegerField(default=0)
    ip_address = models.GenericIPAddressField(null=True, blank=True)

    class Meta:
        verbose_name = "Vue de tendance"
        verbose_name_plural = "Vues de tendances"
        indexes = [
            models.Index(fields=['tendance', 'date_vue']),
            models.Index(fields=['episode', 'date_vue']),
        ]

    def __str__(self):
        if self.episode:
            return f"Vue de {self.episode.titre}"
        if self.tendance:
            return f"Vue de {self.tendance.titre}"
        return "Vue anonyme"


class TendanceLike(models.Model):
    """Modèle pour tracker les likes sur les tendances/épisodes"""
    utilisateur = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='tendance_likes'
    )
    tendance = models.ForeignKey(
        Tendance,
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name='like_set'
    )
    episode = models.ForeignKey(
        TendanceEpisode,
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name='like_set'
    )
    date_like = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "Like de tendance"
        verbose_name_plural = "Likes de tendances"
        unique_together = ['utilisateur', 'tendance', 'episode']

    def __str__(self):
        if self.episode:
            return f"Like de {self.episode.titre}"
        if self.tendance:
            return f"Like de {self.tendance.titre}"
        return "Like"
