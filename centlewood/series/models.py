from django.db import models
from django.contrib.auth import get_user_model
from django.utils import timezone
from django.utils.translation import gettext_lazy as _

User = get_user_model()

class Genre(models.Model):
    NOM_CHOICES = [
        ('Action', '💥 Action'),
        ('Comedy', '😂 Comédie'),
        ('Drama', '🎭 Drame'),
        ('Science fiction', '🚀 Science-fiction'),
        ('Horreur', '👻 Horreur'),
        ('Romance', '💖 Romance'),
        ('Thriller', '🕵️ Thriller'),
    ]

    nom = models.CharField(max_length=100, unique=True, choices=NOM_CHOICES)
    icone = models.CharField(max_length=10, default='🎬')
    
    class Meta:
        verbose_name = "Genre"
        verbose_name_plural = "Genres"
    
    def __str__(self):
        return self.get_nom_display()

    def save(self, *args, **kwargs):
        self.icone = {
            'Action': '💥',
            'Comedy': '😂',
            'Drama': '🎭',
            'Science fiction': '🚀',
            'Horreur': '👻',
            'Romance': '💖',
            'Thriller': '🕵️',
        }.get(self.nom, self.icone)
        super().save(*args, **kwargs)


class Serie(models.Model):
    STATUT_CHOICES = [
        ('brouillon', _('Brouillon')),
        ('publie', _('Publié')),
        ('programme', _('Programmé')),
        ('archive', _('Archivé')),
    ]
    
    TYPE_SERIE_CHOICES = [
        ('serie', _('Série')),
        ('mini_serie', _('Mini-série')),
        ('anime', _('Anime')),
    ]

    # Informations de base
    titre = models.CharField(max_length=200, verbose_name="Titre de la série")
    description = models.TextField(verbose_name="Description")
    
    # Trailers
    trailer_url = models.URLField(blank=True, null=True, verbose_name="URL du trailer")
    trailer_video = models.FileField(upload_to='trailers/', blank=True, null=True, verbose_name="Fichier trailer")
    
    # Images
    poster = models.ImageField(upload_to='series/posters/', verbose_name="Poster")
    banniere = models.ImageField(upload_to='series/bannieres/', blank=True, null=True, verbose_name="Bannière")
    
    # Catégorisation
    genres = models.ManyToManyField(Genre, verbose_name="Genres")
    type_serie = models.CharField(max_length=20, choices=TYPE_SERIE_CHOICES, default='serie', verbose_name="Type de série")
    
    # Gestion de publication
    statut = models.CharField(max_length=20, choices=STATUT_CHOICES, default='brouillon', verbose_name="Statut")
    date_programmation = models.DateTimeField(blank=True, null=True, verbose_name="Date de programmation")
    date_publication = models.DateTimeField(
        blank=True,
        null=True,
        verbose_name="Date de publication",
    )
    est_tendance = models.BooleanField(default=False, verbose_name="Est tendance")
    
    # Métadonnées
    createur = models.ForeignKey(User, on_delete=models.CASCADE, related_name='series_crees', verbose_name="Créateur")
    date_creation = models.DateTimeField(auto_now_add=True, verbose_name="Date de création")
    date_modification = models.DateTimeField(auto_now=True, verbose_name="Date de modification")
    
    class Meta:
        verbose_name = "Série"
        verbose_name_plural = "Séries"
        ordering = ['-date_creation']
    
    def __str__(self):
        return self.titre
    
    def save(self, *args, **kwargs):
        if self.statut == 'publie' and self.date_publication is None:
            self.date_publication = timezone.now()
            update_fields = kwargs.get('update_fields')
            if update_fields is not None:
                kwargs['update_fields'] = set(update_fields) | {'date_publication'}
        super().save(*args, **kwargs)
    
    def est_publie(self):
        """Vérifie si la série est publiée"""
        if self.statut == 'programme':
            return self.date_programmation and self.date_programmation <= timezone.now()
        return self.statut == 'publie'
    
    def get_genres_display(self):
        """Retourne les genres formatés"""
        return ", ".join([str(genre) for genre in self.genres.all()])


class Saison(models.Model):
    STATUT_CHOICES = [
        ('brouillon', _('Brouillon')),
        ('publie', _('Publié')),
        ('programme', _('Programmé')),
    ]

    serie = models.ForeignKey(Serie, on_delete=models.CASCADE, related_name='saisons', verbose_name="Série")
    numero = models.PositiveIntegerField(verbose_name="Numéro de saison")
    titre = models.CharField(max_length=200, blank=True, verbose_name="Titre de la saison")
    description = models.TextField(blank=True, verbose_name="Description")
    statut = models.CharField(
        max_length=20,
        choices=STATUT_CHOICES,
        default='brouillon',
        verbose_name="Statut",
    )
    date_programmation = models.DateTimeField(
        blank=True,
        null=True,
        verbose_name="Date de programmation",
    )
    date_sortie = models.DateTimeField(
        blank=True,
        null=True,
        verbose_name="Date de sortie",
    )
    poster = models.ImageField(upload_to='series/saisons/', blank=True, null=True, verbose_name="Poster saison")
    
    class Meta:
        verbose_name = "Saison"
        verbose_name_plural = "Saisons"
        ordering = ['serie', 'numero']
        unique_together = ['serie', 'numero']
    
    def __str__(self):
        if self.titre:
            return f"{self.serie.titre} - Saison {self.numero} : {self.titre}"
        return f"{self.serie.titre} - Saison {self.numero}"

    def save(self, *args, **kwargs):
        if self.date_sortie is None and self.serie_id:
            serie = self.serie
            if self.statut == 'programme' and self.date_programmation:
                self.date_sortie = self.date_programmation
            elif serie.statut == 'programme' and serie.date_programmation:
                self.date_sortie = serie.date_programmation
            elif serie.date_publication:
                self.date_sortie = serie.date_publication
        super().save(*args, **kwargs)
    
    def nombre_episodes(self):
        return self.episodes.count()


class Episode(models.Model):
    STATUT_EPISODE_CHOICES = [
        ('brouillon', _('Brouillon')),
        ('publie', _('Publié')),
        ('programme', _('Programmé')),
    ]
    
    saison = models.ForeignKey(Saison, on_delete=models.CASCADE, related_name='episodes', verbose_name="Saison")
    numero = models.PositiveIntegerField(verbose_name="Numéro d'épisode")
    titre = models.CharField(max_length=200, verbose_name="Titre de l'épisode")
    description = models.TextField(verbose_name="Description")
    
    # Fichiers vidéo
    video_url = models.URLField(blank=True, null=True, verbose_name="URL vidéo")
    video_file = models.FileField(upload_to='series/episodes/', verbose_name="Fichier vidéo")
    
    # Informations techniques
    duree = models.PositiveIntegerField(
        default=45,
        help_text="Durée en minutes",
        verbose_name="Durée",
    )
    
    # Gestion de publication
    statut = models.CharField(max_length=20, choices=STATUT_EPISODE_CHOICES, default='brouillon', verbose_name="Statut")
    date_programmation = models.DateTimeField(blank=True, null=True, verbose_name="Date de programmation")
    date_sortie = models.DateTimeField(
        blank=True,
        null=True,
        verbose_name="Date de sortie",
    )
    
    # Métadonnées
    date_ajout = models.DateTimeField(auto_now_add=True, verbose_name="Date d'ajout")
    
    class Meta:
        verbose_name = "Épisode"
        verbose_name_plural = "Épisodes"
        ordering = ['saison', 'numero']
        unique_together = ['saison', 'numero']
    
    def __str__(self):
        return f"{self.saison.serie.titre} S{self.saison.numero}E{self.numero} - {self.titre}"
    
    def est_disponible(self):
        """Vérifie si l'épisode est disponible"""
        if self.statut == 'programme':
            return self.date_programmation and self.date_programmation <= timezone.now()
        return self.statut == 'publie'
    
    def get_serie(self):
        """Retourne la série parente"""
        return self.saison.serie


class Commentaire(models.Model):
    auteur = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        related_name='series_commentaires',
    )
    episode = models.ForeignKey(
        Episode,
        on_delete=models.CASCADE,
        related_name='commentaires',
        blank=True,
        null=True,
    )
    film = models.ForeignKey(
        'films.Film',
        on_delete=models.CASCADE,
        related_name='commentaires',
        blank=True,
        null=True,
    )
    contenu = models.TextField(max_length=2000)
    date_creation = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['date_creation']
        constraints = [
            models.CheckConstraint(
                condition=(
                    models.Q(episode__isnull=False, film__isnull=True)
                    | models.Q(episode__isnull=True, film__isnull=False)
                ),
                name='series_commentaire_one_target',
            ),
        ]

    def __str__(self):
        return f'Commentaire de {self.auteur}'