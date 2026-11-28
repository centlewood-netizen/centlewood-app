from django.conf import settings
from django.db import models
from django.utils import timezone


class Subscription(models.Model):
    PLAN_CHOICES = [('daily', 'Journalier'), ('weekly', 'Hebdomadaire'), ('monthly', 'Mensuel'), ('yearly', 'Annuel')]
    STATUS_CHOICES = [('active', 'Actif'), ('canceled', 'Annulé'), ('expired', 'Expiré')]
    QUALITY_CHOICES = [('HD', '720p'), ('FULL_HD', '1080p'), ('ULTRA_HD', '4K')]
    user = models.ForeignKey(settings.AUTH_USER_MODEL, related_name='subscriptions', on_delete=models.CASCADE)
    plan_type = models.CharField(max_length=12, choices=PLAN_CHOICES)
    status = models.CharField(max_length=10, choices=STATUS_CHOICES, default='active')
    start_date = models.DateTimeField(default=timezone.now)
    end_date = models.DateTimeField()
    max_quality = models.CharField(max_length=12, choices=QUALITY_CHOICES)
    max_screens = models.PositiveSmallIntegerField()
    max_profiles = models.PositiveSmallIntegerField()
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-start_date']
        indexes = [models.Index(fields=['user', 'status', 'end_date'])]

    @property
    def is_current(self):
        return self.status == 'active' and self.end_date > timezone.now()


class Profile(models.Model):
    user = models.ForeignKey(settings.AUTH_USER_MODEL, related_name='member_profiles', on_delete=models.CASCADE)
    name = models.CharField(max_length=60)
    avatar = models.CharField(max_length=255, blank=True)
    pin_code = models.CharField(max_length=128, blank=True)
    is_main_profile = models.BooleanField(default=False)
    is_locked = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-is_main_profile', 'created_at']
        constraints = [models.UniqueConstraint(fields=['user'], condition=models.Q(is_main_profile=True), name='one_main_profile_per_user')]


class PaymentAttempt(models.Model):
    STATUS_CHOICES = [('pending', 'En attente'), ('successful', 'Payé'), ('failed', 'Échoué')]
    PROVIDER_CHOICES = [('flutterwave', 'Flutterwave')]
    user = models.ForeignKey(settings.AUTH_USER_MODEL, related_name='payment_attempts', on_delete=models.CASCADE)
    provider = models.CharField(max_length=20, choices=PROVIDER_CHOICES, default='flutterwave')
    plan_type = models.CharField(max_length=12, choices=Subscription.PLAN_CHOICES)
    tx_ref = models.CharField(max_length=80, unique=True)
    amount = models.DecimalField(max_digits=10, decimal_places=2)
    currency = models.CharField(max_length=3, default='USD')
    status = models.CharField(max_length=12, choices=STATUS_CHOICES, default='pending')
    checkout_url = models.URLField(blank=True)
    provider_transaction_id = models.CharField(max_length=80, blank=True)
    subscription = models.ForeignKey(Subscription, related_name='payments', null=True, blank=True, on_delete=models.SET_NULL)
    created_at = models.DateTimeField(auto_now_add=True)
    paid_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ['-created_at']


class Abonnement(models.Model):
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        related_name='abonnements',
        on_delete=models.CASCADE,
    )
    is_active = models.BooleanField(default=True)
    expires_at = models.DateTimeField(blank=True, null=True)

    def __str__(self):
        return f'Abonnement de {self.user}'
