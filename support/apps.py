from django.apps import AppConfig
from django.conf import settings
from django.core.exceptions import ImproperlyConfigured


class SupportConfig(AppConfig):
    default_auto_field = 'django.db.models.BigAutoField'
    name = 'support'

    def ready(self):
        if not getattr(settings, 'NICKNAME_HMAC_KEY', ''):
            raise ImproperlyConfigured(
                'NICKNAME_HMAC_KEY не задан. Добавь его в .env — '
                'он нужен для генерации анонимных псевдонимов.'
            )
