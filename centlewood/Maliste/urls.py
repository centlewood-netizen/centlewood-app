from django.urls import path
from django.views.generic import RedirectView
from . import views

app_name = 'Maliste'

urlpatterns = [
    path('my-list/admin/', RedirectView.as_view(pattern_name='admin:Maliste_userlist_changelist'), name='my_list_admin'),
    path('my-list/', views.my_list, name='my_list'),
    path('continue-watching/', views.continue_watching, name='continue_watching'),
    path('toggle/<str:content_type>/<int:content_id>/', views.toggle_list, name='toggle_list'),
    path('check/<str:content_type>/<int:content_id>/', views.check_in_list, name='check_in_list'),
    path('update-playback/', views.update_playback_position, name='update_playback'),
    path('get-playback/<str:content_type>/<int:content_id>/', views.get_playback_position, name='get_playback'),
]
