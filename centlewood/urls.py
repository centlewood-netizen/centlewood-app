from django.contrib import admin
from django.urls import path, include, re_path
from django.conf.urls.i18n import i18n_patterns
from django.views.generic import RedirectView
from django.contrib.auth import views as auth_views
from django.conf import settings
from django.conf.urls.static import static
from django.contrib.staticfiles.urls import staticfiles_urlpatterns
from centlewood.series import views as series_views
from . import views
from .views import healthz_view

# Healthcheck ultra-léger



urlpatterns = [
    # Métriques Prometheus
    path('metrics/', include('django_prometheus.urls')),


    # Healthcheck (LB)
    path('healthz/', healthz_view, name='healthz'),

    path('api/analytics/', include('centlewood.analytics.urls')),

    # Public read-only content API
    path('api/', include('centlewood.api.urls')),



    # Administration
    path('admin/', admin.site.urls),

    # Internationalisation
    path('i18n/', include('django.conf.urls.i18n')),
    re_path(r'^$', RedirectView.as_view(pattern_name='index', permanent=False), name='locale_root'),
]

urlpatterns += i18n_patterns(
    # Authentification et applications publiques
    path('accounts/', include('allauth.urls')),
    path('', include('centlewood.films.urls', namespace='films')),
    path('abonnement/', include('abonnement.urls', namespace='abonnement')),
    path('', views.index, name='index'),
    path('users/', include('centlewood.users.urls')),
    path('series/', include('centlewood.series.urls', namespace='series')),
    path('tendances/', include('centlewood.tendances.urls')),
    path('Maliste/', include('centlewood.Maliste.urls', namespace='Maliste')),
    path('pages/', include('centlewood.pages.urls', namespace='pages')),
    path('actualite/', include('centlewood.actualite.urls', namespace='actualite')),
    path('trailers/', views.trailers_view, name='trailers'),
    path('dashboard/admin/', RedirectView.as_view(pattern_name='users:admin_dashboard', permanent=False), name='admin_dashboard_legacy'),
    path('dashboard/', views.dashboard, name='dashboard'),
    prefix_default_language=True,
)


# Gestion des fichiers statiques et médias en mode debug
if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
    urlpatterns += staticfiles_urlpatterns()
