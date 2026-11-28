from django.conf import settings
from django.shortcuts import redirect


def _redirect_to_frontend(request, path=None):
    target_path = path or request.path
    query = request.GET.urlencode()
    if query:
        target_path = f'{target_path}?{query}'
    return redirect(f'{settings.FRONTEND_BASE_URL}{target_path}')


def _localized_path(request, suffix):
    locale = request.path.strip('/').split('/', 1)[0]
    clean_suffix = suffix.strip('/')
    return f'/{locale}/{clean_suffix}/' if clean_suffix else f'/{locale}/'


def index(request):
    return _redirect_to_frontend(request, _localized_path(request, ''))


def dashboard(request):
    return _redirect_to_frontend(request, _localized_path(request, 'dashboard'))


def register(request):
    return _redirect_to_frontend(request, _localized_path(request, 'register'))


def user_login(request):
    return _redirect_to_frontend(request, _localized_path(request, 'login'))


def user_logout(request):
    return _redirect_to_frontend(request, _localized_path(request, 'logout-confirm'))


def profile_view(request):
    return _redirect_to_frontend(request, _localized_path(request, 'profile'))


def edit_profile(request):
    return _redirect_to_frontend(
        request,
        _localized_path(request, 'profile/edit'),
    )


def change_password(request):
    return _redirect_to_frontend(
        request,
        _localized_path(request, 'profile/password'),
    )


def user_list(request):
    return _redirect_to_frontend(
        request,
        _localized_path(request, 'dashboard/admin/users'),
    )


def user_detail(request, user_id):
    return _redirect_to_frontend(
        request,
        _localized_path(request, f'users/{user_id}'),
    )


def admin_dashboard(request):
    if not request.user.is_authenticated or not request.user.is_superuser:
        return redirect('users:login')
    return redirect('admin:index')


def admin_user_management(request):
    return _redirect_to_frontend(
        request,
        _localized_path(request, 'dashboard/admin/users'),
    )


def admin_edit_user(request, user_id):
    return _redirect_to_frontend(
        request,
        _localized_path(request, f'dashboard/admin/users/{user_id}/edit'),
    )
