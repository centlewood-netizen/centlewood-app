from django.contrib import messages
from django.shortcuts import redirect
from django.utils.translation import gettext_lazy as _


class SuperuserAdminMiddleware:
    message = _("Accès refusé. Vous n'avez pas les autorisations nécessaires pour accéder à cet espace.")

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        is_admin_path = request.path_info == '/admin' or request.path_info.startswith('/admin/')
        if (
            is_admin_path
            and request.user.is_authenticated
            and not request.user.is_superuser
        ):
            messages.error(request, self.message)
            return redirect('users:login')

        return self.get_response(request)