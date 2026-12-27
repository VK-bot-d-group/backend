"""URL-маршруты приложения support."""

from django.urls import path

from . import views

app_name = 'support'

urlpatterns = [
    path('vk-callback/', views.vk_callback, name='vk_callback'),
]
