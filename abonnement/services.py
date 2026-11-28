from datetime import timedelta

from django.contrib.auth.hashers import make_password
from django.db import transaction
from django.utils import timezone

from .models import Profile, Subscription

PLANS = {
    'daily': {'days': 1, 'quality': 'HD', 'screens': 1, 'profiles': 1},
    'weekly': {'days': 7, 'quality': 'HD', 'screens': 1, 'profiles': 1},
    'monthly': {'days': 30, 'quality': 'FULL_HD', 'screens': 2, 'profiles': 2},
    'yearly': {'days': 365, 'quality': 'ULTRA_HD', 'screens': 4, 'profiles': 4},
}


def current_subscription(user):
    now = timezone.now()
    Subscription.objects.filter(user=user, status='active', end_date__lte=now).update(status='expired')
    return Subscription.objects.filter(user=user, status='active', end_date__gt=now).first()


@transaction.atomic
def subscribe_user(user, plan_type):
    if plan_type not in PLANS:
        raise ValueError('Formule inconnue. Choisissez daily, weekly, monthly ou yearly.')
    # Serialize plan changes for one account, including the first subscription
    # where there is not yet a subscription row to lock.
    type(user)._default_manager.select_for_update().get(pk=user.pk)
    now = timezone.now()
    Subscription.objects.select_for_update().filter(user=user, status='active').update(status='canceled')
    plan = PLANS[plan_type]
    subscription = Subscription.objects.create(
        user=user, plan_type=plan_type, start_date=now,
        end_date=now + timedelta(days=plan['days']), max_quality=plan['quality'],
        max_screens=plan['screens'], max_profiles=plan['profiles'],
    )
    main, _ = Profile.objects.get_or_create(user=user, is_main_profile=True, defaults={'name': user.first_name or user.username})
    main.is_locked = False
    main.save(update_fields=['is_locked'])
    extras = Profile.objects.filter(user=user, is_main_profile=False).order_by('created_at')
    for index, profile in enumerate(extras):
        locked = index >= plan['profiles'] - 1
        if profile.is_locked != locked:
            profile.is_locked = locked
            profile.save(update_fields=['is_locked'])
    return subscription


@transaction.atomic
def add_profile(user, *, name, avatar='', pin_code=''):
    subscription = current_subscription(user)
    if not subscription:
        raise ValueError('Un abonnement actif est requis pour ajouter un profil.')
    # Lock the account row so simultaneous requests cannot exceed the plan limit.
    type(user)._default_manager.select_for_update().get(pk=user.pk)
    available = Profile.objects.filter(user=user, is_locked=False).count()
    if available >= subscription.max_profiles:
        raise ValueError('La limite de profils de votre formule est atteinte. Passez à une formule supérieure pour en ajouter.')
    return Profile.objects.create(
        user=user, name=name, avatar=avatar,
        pin_code=make_password(pin_code) if pin_code else '',
    )
