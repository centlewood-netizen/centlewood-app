from django.db.models import Q
from django.http import HttpResponse
from django.utils import timezone

from .models import Abonnement


def _is_abonne_actif(user):
    if not user.is_authenticated:
        return False
    return Abonnement.objects.filter(user=user, is_active=True).filter(
        Q(expires_at__isnull=True) | Q(expires_at__gt=timezone.now())
    ).exists()


def plans(request):
    return HttpResponse(
        'Les offres d’abonnement seront bientôt disponibles.',
        content_type='text/plain; charset=utf-8',
    )
