from datetime import timedelta

from django.contrib.auth.hashers import check_password, make_password
from django.contrib.contenttypes.models import ContentType
from django.core.exceptions import PermissionDenied
from django.db import transaction
from django.utils import timezone

from .models import PaymentAttempt, Profile, ProfileMediaState, Subscription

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


def active_member_profile(request):
    token = getattr(request, 'auth', None)
    if not token or token.get('account_type') != 'member':
        return None
    profile_id = token.get('member_profile_id')
    if not profile_id or not getattr(request.user, 'is_authenticated', False):
        raise PermissionDenied('Jeton de sous-compte invalide.')
    profile = Profile.objects.filter(
        pk=profile_id,
        user=request.user,
        is_main_profile=False,
        is_locked=False,
        is_suspended=False,
    ).exclude(account_password_hash='').first()
    if profile is None:
        raise PermissionDenied('Ce sous-compte est indisponible.')
    return profile


def profile_media_state_queryset(profile, state, target):
    content_type = ContentType.objects.get_for_model(target, for_concrete_model=False)
    return ProfileMediaState.objects.filter(
        profile=profile,
        state=state,
        content_type=content_type,
        object_id=target.pk,
    )


def update_profile_media_state(profile, state, target, **defaults):
    content_type = ContentType.objects.get_for_model(target, for_concrete_model=False)
    return ProfileMediaState.objects.update_or_create(
        profile=profile,
        state=state,
        content_type=content_type,
        object_id=target.pk,
        defaults=defaults,
    )


def toggle_profile_media_state(profile, state, target, **defaults):
    with transaction.atomic():
        Profile.objects.select_for_update().get(pk=profile.pk)
        content_type = ContentType.objects.get_for_model(
            target,
            for_concrete_model=False,
        )
        states = ProfileMediaState.objects.filter(
            profile=profile,
            state=state,
            content_type=content_type,
            object_id=target.pk,
        )
        existing = states.first()
        if existing:
            existing.delete()
            return False
        ProfileMediaState.objects.create(
            profile=profile,
            state=state,
            content_type=content_type,
            object_id=target.pk,
            **defaults,
        )
        return True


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
    extras = list(Profile.objects.select_for_update().filter(user=user, is_main_profile=False).order_by('created_at'))
    available_members = [profile for profile in extras if not profile.is_suspended]
    member_slots = max(0, plan['profiles'] - 1)
    selection_required = len(available_members) > member_slots
    subscription = Subscription.objects.create(
        user=user, plan_type=plan_type, start_date=now,
        end_date=now + timedelta(days=plan['days']), max_quality=plan['quality'],
        max_screens=plan['screens'], max_profiles=plan['profiles'],
        selection_required=selection_required,
    )
    main, _ = Profile.objects.get_or_create(user=user, is_main_profile=True, defaults={'name': user.first_name or user.username})
    main.is_locked = False
    main.save(update_fields=['is_locked'])
    active_index = 0
    for profile in extras:
        locked = profile.is_suspended or selection_required or active_index >= member_slots
        if not profile.is_suspended:
            active_index += 1
        if profile.is_locked != locked:
            profile.is_locked = locked
            profile.save(update_fields=['is_locked'])
    return subscription


@transaction.atomic
def select_subscription_members(user, profile_ids):
    type(user)._default_manager.select_for_update().get(pk=user.pk)
    subscription = current_subscription(user)
    if not subscription:
        raise ValueError('Un abonnement actif est requis pour choisir les sous-comptes.')
    if not subscription.selection_required:
        raise ValueError('Aucun choix de sous-comptes n’est en attente.')
    if len(set(profile_ids)) != len(profile_ids):
        raise ValueError('La sélection contient des profils en double.')
    member_slots = max(0, subscription.max_profiles - 1)
    if len(profile_ids) > member_slots:
        raise ValueError(f'Cette formule autorise {member_slots} sous-compte(s) au maximum.')
    profiles = list(Profile.objects.select_for_update().filter(
        user=user, is_main_profile=False, is_suspended=False,
    ))
    selected = set(profile_ids)
    available_ids = {profile.pk for profile in profiles if profile.account_password_hash}
    if not selected.issubset(available_ids):
        raise ValueError('Chaque sous-compte choisi doit avoir un mot de passe défini et ne pas être suspendu.')
    for profile in profiles:
        locked = profile.pk not in selected
        if profile.is_locked != locked:
            profile.is_locked = locked
            profile.save(update_fields=['is_locked'])
    subscription.selection_required = False
    subscription.save(update_fields=['selection_required'])
    return subscription


@transaction.atomic
def activate_user_subscription(*, user_id, plan_id, transaction_id, provider, payment_attempt_id):
    """Single idempotent activation point for every verified/simulated provider."""
    payment = PaymentAttempt.objects.select_for_update().select_related('user').get(
        pk=payment_attempt_id, user_id=user_id, provider=provider, plan_type=plan_id,
    )
    if payment.status == 'successful':
        return payment
    if payment.status != 'pending' or not transaction_id:
        raise ValueError('Ce paiement ne peut pas activer un abonnement.')
    subscription = subscribe_user(payment.user, plan_id)
    payment.status = 'successful'
    payment.provider_transaction_id = str(transaction_id)[:80]
    payment.subscription = subscription
    payment.paid_at = timezone.now()
    payment.save(update_fields=['status', 'provider_transaction_id', 'subscription', 'paid_at'])
    return payment


@transaction.atomic
def add_profile(user, *, name, avatar='', pin_code='', account_password=''):
    subscription = current_subscription(user)
    if not subscription:
        raise ValueError('Un abonnement actif est requis pour ajouter un profil.')
    # Lock the account row so simultaneous requests cannot exceed the plan limit.
    type(user)._default_manager.select_for_update().get(pk=user.pk)
    available = Profile.objects.filter(user=user, is_locked=False, is_suspended=False).count()
    if available >= subscription.max_profiles:
        raise ValueError('La limite de profils de votre formule est atteinte. Passez à une formule supérieure pour en ajouter.')
    _validate_subaccount_password(user, account_password)
    return Profile.objects.create(
        user=user, name=name, avatar=avatar,
        pin_code=make_password(pin_code) if pin_code else '',
        account_password_hash=make_password(account_password) if account_password else '',
    )


@transaction.atomic
def update_member_profile(user, profile, **values):
    type(user)._default_manager.select_for_update().get(pk=user.pk)
    profile = Profile.objects.select_for_update().get(pk=profile.pk, user=user, is_main_profile=False)
    if values.get('is_suspended') is False and profile.is_suspended and not profile.is_locked:
        subscription = current_subscription(user)
        if subscription and Profile.objects.filter(
            user=user, is_locked=False, is_suspended=False,
        ).exclude(pk=profile.pk).count() >= subscription.max_profiles:
            raise ValueError('La limite de profils actifs est atteinte. Suspendez un autre profil ou changez de formule.')
    for field in ('name', 'avatar', 'avatar_image', 'is_suspended'):
        if field in values:
            setattr(profile, field, values[field])
    if 'pin_code' in values:
        profile.pin_code = make_password(values['pin_code']) if values['pin_code'] else ''
    if values.get('account_password'):
        _validate_subaccount_password(user, values['account_password'], exclude_profile_id=profile.pk)
        profile.account_password_hash = make_password(values['account_password'])
    profile.save()
    return profile


@transaction.atomic
def change_member_account_password(user, profile_id, current_password, new_password):
    type(user)._default_manager.select_for_update().get(pk=user.pk)
    profile = Profile.objects.select_for_update().get(
        pk=profile_id, user=user, is_main_profile=False, is_locked=False, is_suspended=False,
    )
    if not profile.account_password_hash or not check_password(current_password, profile.account_password_hash):
        raise ValueError('Le mot de passe actuel est incorrect.')
    _validate_subaccount_password(user, new_password, exclude_profile_id=profile.pk)
    profile.account_password_hash = make_password(new_password)
    profile.save(update_fields=['account_password_hash'])
    return profile


def _validate_subaccount_password(user, password, *, exclude_profile_id=None):
    if not password:
        return
    if user.check_password(password):
        raise ValueError('Le mot de passe du sous-compte doit être différent de celui du titulaire.')
    siblings = Profile.objects.filter(user=user)
    if exclude_profile_id:
        siblings = siblings.exclude(pk=exclude_profile_id)
    if any(profile.account_password_hash and check_password(password, profile.account_password_hash) for profile in siblings.only('account_password_hash')):
        raise ValueError('Chaque sous-compte doit avoir un mot de passe différent.')
