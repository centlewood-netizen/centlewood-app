from django.db import models
from django.contrib.auth import get_user_model
from django.utils import timezone
from django.utils.text import slugify
from django.utils.translation import gettext_lazy as _

User = get_user_model()

class Film(models.Model):
    TYPE_FILM_CHOICES = [
        ('film', _('Film')),
        ('documentaire', _('Documentaire')),
        ('court_metrage', _('Court-métrage')),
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
    
    # Informations de base
    titre = models.CharField(max_length=200, verbose_name="Titre")
    slug = models.SlugField(max_length=200, unique=True, blank=True, verbose_name="Slug")
    description = models.TextField(verbose_name="Description")
    synopsis = models.TextField(blank=True, verbose_name="Synopsis détaillé")
    
    # Images
    poster = models.ImageField(upload_to='films/posters/', verbose_name="Poster")
    
    # Fichiers vidéo
    video_file = models.FileField(upload_to='films/videos/', verbose_name="Fichier vidéo principal")
    
    # Informations techniques
    date_sortie = models.DateField(verbose_name="Date de sortie")
    realisateur = models.CharField(max_length=100, verbose_name="Réalisateur")
    acteurs = models.TextField(help_text="Liste des acteurs principaux (séparés par des virgules)", verbose_name="Acteurs")
    type_film = models.CharField(max_length=20, choices=TYPE_FILM_CHOICES, default='film', verbose_name="Type de film")
    
    # Classification améliorée
    categorie = models.CharField(
        max_length=20, 
        choices=CATEGORY_CHOICES, 
        default='tous',
        verbose_name="Catégorie"
    )
    
    # Métadonnées
    est_tendance = models.BooleanField(default=False, verbose_name="Est tendance")
    est_nouveau = models.BooleanField(default=True, verbose_name="Nouveauté")
    est_publie = models.BooleanField(default=True, verbose_name="Est publié")  # CHAMP AJOUTÉ
    rating = models.FloatField(default=0.0, verbose_name="Note")
    date_ajout = models.DateTimeField(auto_now_add=True, verbose_name="Date d'ajout")
    
    class Meta:
        verbose_name = "Film"
        verbose_name_plural = "Films"
        ordering = ['-date_ajout']
    
    def __str__(self):
        return self.titre
    
    def save(self, *args, **kwargs):
        if not self.slug:
            slug_field = self._meta.get_field('slug')
            max_length = slug_field.max_length
            base_slug = slugify(self.titre)[:max_length].rstrip('-') or 'film'
            candidate = base_slug
            suffix = 2
            while Film.objects.filter(slug=candidate).exclude(pk=self.pk).exists():
                suffix_text = f'-{suffix}'
                candidate = (
                    f'{base_slug[:max_length - len(suffix_text)].rstrip("-")}'
                    f'{suffix_text}'
                )
                suffix += 1
            self.slug = candidate
        super().save(*args, **kwargs)
    
    def get_acteurs_list(self):
        return [acteur.strip() for acteur in self.acteurs.split(',') if acteur.strip()]
    
    def est_recent(self):
        return (timezone.now() - self.date_ajout).days <= 30
    
    def get_categorie_display_with_emoji(self):
        """Retourne la catégorie avec l'emoji pour l'interface"""
        return dict(self.CATEGORY_CHOICES).get(self.categorie, self.categorie)


class Trailer(models.Model):
    film = models.ForeignKey(Film, on_delete=models.CASCADE, related_name='trailers', verbose_name="Film", null=True, blank=True)
    titre = models.CharField(max_length=200, verbose_name="Titre du trailer")
    video_file = models.FileField(upload_to='films/trailers/', verbose_name="Fichier trailer")
    duree = models.PositiveIntegerField(
        default=0,
        help_text="Durée en secondes",
        verbose_name="Durée",
    )
    est_officiel = models.BooleanField(default=True, verbose_name="Trailer officiel")
    date_ajout = models.DateTimeField(auto_now_add=True, verbose_name="Date d'ajout")
    
    class Meta:
        verbose_name = "Trailer"
        verbose_name_plural = "Trailers"
        ordering = ['-date_ajout']
    
    def __str__(self):
        if self.film:
            return f"Trailer: {self.film.titre} - {self.titre}"
        return f"Trailer indépendant: {self.titre}"


class FilmPart(models.Model):
    """Parties ou segments d'un film, ordonnés en croissant."""
    film = models.ForeignKey(Film, on_delete=models.CASCADE, related_name='parties', verbose_name="Film")
    titre = models.CharField(max_length=200, blank=True, verbose_name="Titre de la partie")
    description = models.TextField(blank=True, verbose_name="Description")
    video_file = models.FileField(upload_to='films/parties/', verbose_name="Fichier vidéo de la partie")
    ordre = models.PositiveIntegerField(default=1, verbose_name="Ordre de la partie")
    est_publie = models.BooleanField(default=True, verbose_name="Partie publiée")
    date_ajout = models.DateTimeField(auto_now_add=True, verbose_name="Date d'ajout")
    
    class Meta:
        verbose_name = "Partie de film"
        verbose_name_plural = "Parties de film"
        ordering = ['ordre']
        unique_together = [['film', 'ordre']]
    
    def __str__(self):
        label = f": {self.titre}" if self.titre else ""
        return f"{self.film.titre} - Partie {self.ordre}{label}"


# ======= MODULE SERIES =======
class Serie(models.Model):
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
    
    titre = models.CharField(max_length=200, verbose_name="Titre de la série")
    slug = models.SlugField(max_length=200, unique=True, blank=True, verbose_name="Slug")
    description = models.TextField(verbose_name="Description")
    poster = models.ImageField(upload_to='series/posters/', verbose_name="Affiche de la série")
    createur = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True, verbose_name="Créateur")
    date_sortie = models.DateField(verbose_name="Date de sortie")
    
    # Classification améliorée
    categorie = models.CharField(
        max_length=20, 
        choices=CATEGORY_CHOICES, 
        default='tous',
        verbose_name="Catégorie"
    )
    
    est_tendance = models.BooleanField(default=False, verbose_name="Est tendance")
    est_nouvelle = models.BooleanField(default=True, verbose_name="Nouvelle série")
    rating = models.FloatField(default=0.0, verbose_name="Note")
    date_ajout = models.DateTimeField(auto_now_add=True, verbose_name="Date d'ajout")

    class Meta:
        verbose_name = "Série"
        verbose_name_plural = "Séries"
        ordering = ['-date_ajout']

    def __str__(self):
        return self.titre

    def save(self, *args, **kwargs):
        if not self.slug:
            self.slug = slugify(self.titre)
        super().save(*args, **kwargs)

    def est_recente(self):
        return (timezone.now() - self.date_ajout).days <= 30
    
    def get_categorie_display_with_emoji(self):
        """Retourne la catégorie avec l'emoji pour l'interface"""
        return dict(self.CATEGORY_CHOICES).get(self.categorie, self.categorie)


class Saison(models.Model):
    serie = models.ForeignKey(Serie, on_delete=models.CASCADE, related_name="saisons", verbose_name="Série")
    numero = models.PositiveIntegerField(verbose_name="Numéro de saison")
    description = models.TextField(blank=True, verbose_name="Description")
    date_sortie = models.DateField(blank=True, null=True, verbose_name="Date de sortie")

    class Meta:
        verbose_name = "Saison"
        verbose_name_plural = "Saisons"
        ordering = ['numero']

    def __str__(self):
        return f"{self.serie.titre} - Saison {self.numero}"


class Episode(models.Model):
    saison = models.ForeignKey(Saison, on_delete=models.CASCADE, related_name="episodes", verbose_name="Saison")
    titre = models.CharField(max_length=200, verbose_name="Titre de l'épisode")
    numero = models.PositiveIntegerField(verbose_name="Numéro d'épisode")
    video_file = models.FileField(upload_to='series/episodes/', verbose_name="Fichier vidéo")
    date_sortie = models.DateField(blank=True, null=True, verbose_name="Date de sortie")

    class Meta:
        verbose_name = "Épisode"
        verbose_name_plural = "Épisodes"
        ordering = ['numero']

    def __str__(self):
        return f"{self.saison.serie.titre} - S{self.saison.numero:02d}E{self.numero:02d} - {self.titre}"


class WatchHistory(models.Model):
    """Enregistre la position de lecture d'un utilisateur pour chaque film/série."""
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='watch_history', verbose_name="Utilisateur")
    film = models.ForeignKey(Film, on_delete=models.CASCADE, null=True, blank=True, verbose_name="Film")
    serie = models.ForeignKey(Serie, on_delete=models.CASCADE, null=True, blank=True, verbose_name="Série")
    episode = models.ForeignKey(Episode, on_delete=models.CASCADE, null=True, blank=True, verbose_name="Épisode")
    
    # Position de lecture en secondes
    position_secondes = models.PositiveIntegerField(default=0, verbose_name="Position en secondes")
    duree_totale = models.PositiveIntegerField(default=0, verbose_name="Durée totale en secondes")
    
    # Métadonnées
    date_derniere_lecture = models.DateTimeField(auto_now=True, verbose_name="Dernière lecture")
    date_ajout = models.DateTimeField(auto_now_add=True, verbose_name="Date d'ajout")
    
    class Meta:
        verbose_name = "Historique de lecture"
        verbose_name_plural = "Historiques de lecture"
        ordering = ['-date_derniere_lecture']
        unique_together = ('user', 'film', 'serie', 'episode')
    
    def __str__(self):
        content = self.film or self.serie or self.episode
        return f"{self.user.username} - {content} ({self.position_secondes}s)"
    
    def pourcentage_regarde(self):
        """Retourne le pourcentage de contenu regardé."""
        if self.duree_totale == 0:
            return 0
        return int((self.position_secondes / self.duree_totale) * 100)
    
    @classmethod
    def get_continue_watching(cls, user, limit=8):
        """Récupère les éléments à continuer à regarder pour un utilisateur."""
        return cls.objects.filter(user=user, position_secondes__gt=0).select_related('film', 'serie', 'episode')[:limit]


class FilmPartWatchHistory(models.Model):
    """Enregistre la position de lecture d'un utilisateur pour chaque partie de film."""
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='film_part_watch_history', verbose_name="Utilisateur")
    film_part = models.ForeignKey(FilmPart, on_delete=models.CASCADE, related_name='watch_history', verbose_name="Partie de film")

    # Position de lecture en secondes
    position_secondes = models.PositiveIntegerField(default=0, verbose_name="Position en secondes")
    duree_totale = models.PositiveIntegerField(default=0, verbose_name="Durée totale en secondes")

    # Métadonnées
    date_derniere_lecture = models.DateTimeField(auto_now=True, verbose_name="Dernière lecture")
    date_ajout = models.DateTimeField(auto_now_add=True, verbose_name="Date d'ajout")

    class Meta:
        verbose_name = "Historique de lecture partie film"
        verbose_name_plural = "Historiques de lecture parties film"
        ordering = ['-date_derniere_lecture']
        unique_together = ('user', 'film_part')

    def __str__(self):
        return f"{self.user.username} - {self.film_part} ({self.position_secondes}s)"

    def pourcentage_regarde(self):
        """Retourne le pourcentage de contenu regardé."""
        if self.duree_totale == 0:
            return 0
        return int((self.position_secondes / self.duree_totale) * 100)
