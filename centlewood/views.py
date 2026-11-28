from django.conf import settings
from django.db import DatabaseError, connection
from django.http import JsonResponse
from django.shortcuts import redirect


def healthz_view(request):
    try:
        connection.ensure_connection()
    except DatabaseError:
        return JsonResponse({'status': 'unavailable', 'database': 'unavailable'}, status=503)
    return JsonResponse({'status': 'ok'})


def _redirect_to_frontend(request, path=None):
    target_path = path or request.path
    query = request.GET.urlencode()
    if query:
        target_path = f'{target_path}?{query}'
    return redirect(f'{settings.FRONTEND_BASE_URL}{target_path}')


def index(request):
    return _redirect_to_frontend(request)


def trailers_view(request):
    return _redirect_to_frontend(request)


def tendances_view(request):
    return _redirect_to_frontend(request)


def dashboard(request):
    return _redirect_to_frontend(request)


def films_list(request):
    return _redirect_to_frontend(request)


def custom_logout(request):
    locale = request.path.strip('/').split('/', 1)[0]
    return _redirect_to_frontend(request, f'/{locale}/logout-confirm/')
