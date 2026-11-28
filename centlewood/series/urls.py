from django.urls import path
from django.views.generic import RedirectView

from . import views

app_name = 'series'

urlpatterns = [
    path('list/', views.series_list_redirect, name='series_list'),
    path('list/admin/', RedirectView.as_view(pattern_name='series:admin_series', permanent=False), name='admin_series_legacy'),
    path('admin/', views.admin_series, name='admin_series'),
    path('<int:pk>/', views.serie_detail_redirect, name='serie_detail'),
    path('<int:pk>/watch/', views.watch_serie_redirect, name='watch_serie'),
]
