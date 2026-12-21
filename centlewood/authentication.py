from rest_framework.exceptions import AuthenticationFailed
from rest_framework_simplejwt.authentication import JWTAuthentication

from abonnement.models import Profile
from abonnement.services import current_subscription


class MemberAwareJWTAuthentication(JWTAuthentication):
    """Reject member tokens as soon as their owner suspends or locks the profile."""

    def get_user(self, validated_token):
        user = super().get_user(validated_token)
        account_type = validated_token.get('account_type')
        profile_id = validated_token.get('member_profile_id')
        if account_type == 'member' and profile_id:
            is_available = Profile.objects.filter(
                pk=profile_id, user_id=user.pk, is_locked=False, is_suspended=False,
            ).exclude(account_password_hash='').exists()
            if not is_available:
                raise AuthenticationFailed('Ce sous-compte est suspendu ou indisponible.', code='member_unavailable')
            subscription = current_subscription(user)
            if not subscription or subscription.selection_required:
                raise AuthenticationFailed('Un abonnement actif et le choix des sous-comptes sont requis.', code='subscription_unavailable')
        elif account_type == 'member' or profile_id:
            raise AuthenticationFailed('Jeton de sous-compte invalide.', code='invalid_member_token')
        return user
