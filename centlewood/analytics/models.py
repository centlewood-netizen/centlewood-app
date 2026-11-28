import uuid

from django.conf import settings
from django.db import models
from django.utils import timezone


class SubscriberProfileData(models.Model):
    GENDER_CHOICES = [
        ('woman', 'Femme'),
        ('man', 'Homme'),
        ('non_binary', 'Non binaire'),
        ('undisclosed', 'Non renseigné'),
    ]

    user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='analytics_profile',
    )
    gender = models.CharField(max_length=16, choices=GENDER_CHOICES, blank=True)
    country = models.CharField(max_length=100, blank=True)
    city = models.CharField(max_length=100, blank=True)
    analytics_consent = models.BooleanField(default=False)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        indexes = [models.Index(fields=['country', 'gender'])]
        verbose_name = 'Données démographiques'
        verbose_name_plural = 'Données démographiques'

    def __str__(self):
        return f'Données analytics de {self.user}'


class PlaybackSession(models.Model):
    CONTENT_TYPES = [
        ('film', 'Film'),
        ('series', 'Série'),
        ('trailer', 'Trailer'),
    ]

    session_id = models.UUIDField(default=uuid.uuid4, unique=True, editable=False)
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='playback_sessions',
    )
    content_type = models.CharField(max_length=12, choices=CONTENT_TYPES)
    content_id = models.PositiveBigIntegerField(null=True, blank=True)
    content_title = models.CharField(max_length=240)
    started_at = models.DateTimeField(default=timezone.now, db_index=True)
    last_heartbeat_at = models.DateTimeField(default=timezone.now)
    last_position_seconds = models.PositiveIntegerField(default=0)
    last_heartbeat_sequence = models.PositiveIntegerField(default=0)
    duration_seconds = models.PositiveIntegerField(default=0)
    watched_seconds = models.PositiveIntegerField(default=0)
    completed = models.BooleanField(default=False)

    class Meta:
        ordering = ['-started_at']
        indexes = [
            models.Index(fields=['content_type', 'started_at']),
            models.Index(fields=['user', 'started_at']),
        ]
        verbose_name = 'Session de visionnage'
        verbose_name_plural = 'Sessions de visionnage'

    def __str__(self):
        return f'{self.user or "Visiteur"} — {self.content_title}'


class PlatformActivity(models.Model):
    ACTION_CHOICES = [
        ('login_success', 'Connexion réussie'),
        ('login_failed', 'Échec de connexion'),
        ('logout', 'Déconnexion'),
        ('profile_updated', 'Profil modifié'),
    ]

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='platform_activities',
    )
    action = models.CharField(max_length=32, choices=ACTION_CHOICES, db_index=True)
    target = models.CharField(max_length=240, blank=True)
    detail = models.CharField(max_length=500, blank=True)
    ip_address = models.GenericIPAddressField(null=True, blank=True)
    user_agent = models.CharField(max_length=300, blank=True)
    created_at = models.DateTimeField(default=timezone.now, db_index=True)

    class Meta:
        ordering = ['-created_at']
        indexes = [models.Index(fields=['action', 'created_at'])]
        verbose_name = 'Activité de plateforme'
        verbose_name_plural = 'Activités de plateforme'

    def __str__(self):
        return f'{self.get_action_display()} — {self.target or self.user or "Système"}'