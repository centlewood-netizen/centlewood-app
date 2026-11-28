from django.urls import path
from django.views.generic import RedirectView
from . import views

app_name = 'actualite'

urlpatterns = [
    path('', views.actualite_home, name='home'),
    path('admin/', RedirectView.as_view(pattern_name='admin:actualite_post_changelist'), name='admin'),
    path('post/<int:post_id>/like/', views.like_post, name='like_post'),
    path('post/<int:post_id>/comment/', views.add_comment, name='add_comment'),
    path('post/<int:post_id>/share/', views.share_post, name='share_post'),
]