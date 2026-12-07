from django.urls import path
from .views import vk_callback

urlpatterns = [
    path('api/vk-callback/', vk_callback, name='vk_callback'),
]