from django.urls import path
from django.views.generic import RedirectView
from . import views

app_name = 'films'

urlpatterns = [
    path('', views.index, name='index'),
    path('dashboard/', views.dashboard, name='dashboard'),
    path('trailers/admin/', RedirectView.as_view(pattern_name='admin:films_trailer_changelist'), name='trailers_admin'),
    path('trailers/', views.trailers_list, name='trailers_list'),
    path('films/', views.films_list, name='films_list'),
    path('api/search/', views.search_films_api, name='search_films_api'),
    path('films/admin/', RedirectView.as_view(pattern_name='users:admin_dashboard', permanent=False), name='admin_dashboard_legacy'),
    path('films/<slug:slug>/', views.film_detail, name='film_detail'),
    path('films/<slug:slug>/watch/', views.watch_film, name='watch_film'),
    path('trailer/<int:trailer_id>/', views.watch_trailer, name='watch_trailer'),
    path('api/save-watch-position/', views.save_watch_position, name='save_watch_position'),
    path('api/get-watch-position/', views.get_watch_position, name='get_watch_position'),
    # Legacy
    path('watch/<slug:slug>/', views.watch_film, name='watch_film_legacy'),
]