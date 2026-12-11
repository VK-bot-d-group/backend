import logging
from functools import lru_cache

import vk_api
from django.conf import settings
from requests.exceptions import RequestException
from vk_api.exceptions import ApiError, ApiHttpError
from vk_api.utils import get_random_id

logger = logging.getLogger(__name__)


def get_default_vk_api():
    """Возвращает клиент VK API при наличии токена сообщества."""
    token = getattr(settings, "VK_GROUP_TOKEN", None)
    if not token:
        logger.warning("VK_GROUP_TOKEN is not set.")
        return None

    return _get_cached_vk_api(token)


@lru_cache(maxsize=1)
def _get_cached_vk_api(token):
    """Создаёт и кеширует клиент VK API для указанного токена."""
    session = vk_api.VkApi(token=token)
    return session.get_api()


class VKBotService:
    """Сервис отправки сообщений через VK API."""

    def __init__(self, api=None):
        """Использует переданный API-клиент или получает клиент по умолчанию."""
        self.api = api if api is not None else get_default_vk_api()

    def send_vk_message(self, user_id, text, keyboard=None):
        """Отправляет сообщение с необязательной JSON-клавиатурой и возвращает результат отправки."""
        if self.api is None:
            return False

        params = {
            "user_id": user_id,
            "message": text,
            "random_id": get_random_id(),
        }

        if keyboard is not None:
            params["keyboard"] = keyboard

        try:
            self.api.messages.send(**params)
        except ApiError as error:
            logger.error("VK API error: code=%s", error.code)
        except ApiHttpError as error:
            logger.error("VK API HTTP error: status=%s", error.response.status_code)
        except RequestException as error:
            logger.error("VK API request failed: %s", type(error).__name__)
        else:
            return True

        return False
