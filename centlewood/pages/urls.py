from django.urls import path

from . import views

app_name = 'pages'

urlpatterns = [
    path('about/', views.static_page, name='about'),
    path('contact/', views.static_page, name='contact'),
    path('audio-subtitles/', views.static_page, name='audio_subtitles'),
    path('entreprise/', views.static_page, name='entreprise'),
    path('presse/', views.static_page, name='presse'),
    path('aide/', views.static_page, name='aide'),
    path('confidentialite/', views.static_page, name='confidentialite'),
    path('cartes-cadeaux/', views.static_page, name='cartes_cadeaux'),
    path('conditions/', views.static_page, name='conditions'),
    path('terms/', views.static_page, name='terms'),
]
