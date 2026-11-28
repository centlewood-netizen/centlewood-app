from django.conf import settings
from django.shortcuts import redirect
from django.contrib import messages
from django.utils.translation import gettext as _


def _redirect_to_frontend(request, path):
    query = request.GET.urlencode()
    if query:
        path = f'{path}?{query}'
    return redirect(f'{settings.FRONTEND_BASE_URL}{path}')


def series_list_redirect(request):
    """Keep legacy catalog links working while the catalog is served by Next.js."""
    return _redirect_to_frontend(request, request.path.rsplit('list/', 1)[0])


def serie_detail_redirect(request, pk):
    """Redirect legacy detail links to the Next.js series page."""
    return _redirect_to_frontend(request, request.path)


def watch_serie_redirect(request, pk):
    """Redirect legacy episode-player links to the Next.js player route."""
    return _redirect_to_frontend(request, request.path)


def admin_series(request):
    """Redirige vers la gestion Django des séries pour les superutilisateurs."""
    if not request.user.is_authenticated or not request.user.is_superuser:
        messages.error(request, _('Accès interdit. Cet espace est réservé au superutilisateur.'))
        return redirect('users:login')

    return redirect('admin:series_serie_changelist')