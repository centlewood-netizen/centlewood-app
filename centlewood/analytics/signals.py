from django.contrib.auth.signals import user_logged_in, user_logged_out, user_login_failed
from django.dispatch import receiver

from .services import record_platform_activity


@receiver(user_logged_in)
def record_login(sender, request, user, **kwargs):
    record_platform_activity(action='login_success', request=request, user=user, target=user.get_username())


@receiver(user_login_failed)
def record_failed_login(sender, credentials, request=None, **kwargs):
    record_platform_activity(action='login_failed', request=request, target='Tentative de connexion', detail='Identifiants invalides')


@receiver(user_logged_out)
def record_logout(sender, request, user, **kwargs):
    record_platform_activity(action='logout', request=request, user=user, target=user.get_username() if user else '')
