from django.conf import settings
from django.shortcuts import redirect


def static_page(request):
    target_path = request.path
    query = request.GET.urlencode()
    if query:
        target_path = f'{target_path}?{query}'
    return redirect(f'{settings.FRONTEND_BASE_URL}{target_path}')
