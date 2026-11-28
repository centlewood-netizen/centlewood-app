from django.conf import settings
from django.db import models

from centlewood.films.models import Film, Trailer
from centlewood.series.models import Episode, Saison, Serie
from centlewood.tendances.models import Tendance


class UserList(models.Model):
    utilisateur = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        related_name='liste_personnelle',
        on_delete=models.CASCADE,
    )
    film = models.ForeignKey(Film, blank=True, null=True, on_delete=models.CASCADE)
    serie = models.ForeignKey(Serie, blank=True, null=True, on_delete=models.CASCADE)
    tendance = models.ForeignKey(Tendance, blank=True, null=True, on_delete=models.CASCADE)
    trailer = models.ForeignKey(Trailer, blank=True, null=True, on_delete=models.CASCADE)
    date_ajout = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = 'Élément de liste utilisateur'
        verbose_name_plural = 'Éléments de liste utilisateur'
        ordering = ['-date_ajout']

    def __str__(self):
        item = self.film or self.serie or self.tendance or self.trailer
        return f'{self.utilisateur} — {item or "Élément"}'


class PlaybackPosition(models.Model):
    utilisateur = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        related_name='positions_lecture',
        on_delete=models.CASCADE,
    )
    film = models.ForeignKey(Film, blank=True, null=True, on_delete=models.CASCADE)
    serie = models.ForeignKey(Serie, blank=True, null=True, on_delete=models.CASCADE)
    saison = models.ForeignKey(Saison, blank=True, null=True, on_delete=models.CASCADE)
    episode = models.ForeignKey(Episode, blank=True, null=True, on_delete=models.CASCADE)
    position = models.PositiveIntegerField(default=0, help_text='Position en secondes')
    duree_totale = models.PositiveIntegerField(default=0, help_text='Durée totale en secondes')
    date_mise_a_jour = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = 'Position de lecture'
        verbose_name_plural = 'Positions de lecture'
        unique_together = [('utilisateur', 'film', 'serie', 'saison', 'episode')]
        ordering = ['-date_mise_a_jour']

    def __str__(self):
        return f'Position de lecture de {self.utilisateur}'
