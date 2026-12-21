from rest_framework.permissions import BasePermission


def is_superuser_account(request):
    token = getattr(request, 'auth', None)
    user = getattr(request, 'user', None)
    return bool(
        user
        and getattr(user, 'is_authenticated', False)
        and getattr(user, 'is_superuser', False)
        and not (token and token.get('account_type') == 'member')
    )


class IsSuperUser(BasePermission):
    message = "Cette ressource est réservée au superutilisateur."

    def has_permission(self, request, view):
        return is_superuser_account(request)


class IsAdminStaff(BasePermission):
    message = "Cette ressource est réservée aux membres de l’équipe d’administration."

    def has_permission(self, request, view):
        user = getattr(request, 'user', None)
        token = getattr(request, 'auth', None)
        return bool(
            user
            and getattr(user, 'is_authenticated', False)
            and getattr(user, 'is_active', True)
            and not (token and token.get('account_type') == 'member')
            and (
                getattr(user, 'is_superuser', False)
                or getattr(user, 'is_staff', False)
            )
        )


class IsAccountOwner(BasePermission):
    message = 'Cette action est réservée au titulaire du compte.'

    def has_permission(self, request, view):
        token = request.auth
        return not (token and token.get('account_type') == 'member')
