from django.urls import path
from django.views.generic import RedirectView
from . import views

app_name = 'tendances'

urlpatterns = [
    # Page principale - Liste des tendances (style TikTok)
    path('', views.tendance_list, name='tendance_list'),

    # Anciennes URLs redirigées (doivent être AVANT le catch-all slug)
    path('list/', views.tendances_list, name='tendances_list'),
    path('dashboard/', views.tendances_dashboard, name='dashboard'),
    path(
        'dashboard/admin/',
        RedirectView.as_view(pattern_name='admin:tendances_tendance_changelist', permanent=False),
        name='admin_dashboard_legacy',
    ),
    path('admin/', RedirectView.as_view(pattern_name='admin:tendances_tendance_changelist'), name='admin'),

    # API endpoints
    path('api/increment-views/<int:episode_id>/', views.increment_views, name='increment_views'),
    path('api/toggle-like/episode/<int:episode_id>/', views.toggle_like, name='toggle_like_episode'),
    path('api/toggle-like/tendance/<int:tendance_id>/', views.toggle_like, name='toggle_like_tendance'),

    # Détail d'une tendance avec galerie saisons/épisodes
    path('<slug:slug>/', views.tendance_detail, name='tendance_detail'),

    # Galerie Netshot-style (saisons en onglets)
    path('<slug:slug>/galerie/', views.tendance_galerie, name='tendance_galerie'),

    # Lecteur vidéo pour un épisode spécifique
    path('<slug:slug>/watch/', views.tendance_watch, name='tendance_watch_first'),
    path('<slug:slug>/watch/<int:episode_id>/', views.tendance_watch, name='tendance_watch'),
]

