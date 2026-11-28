from django.urls import path

from . import views

app_name = 'abonnement'

urlpatterns = [
    path('', views.plans, name='plans'),
]
