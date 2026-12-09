import logging
from functools import lru_cache

import vk_api
from django.conf import settings
from requests.exceptions import RequestException
from vk_api.exceptions import ApiError, ApiHttpError
from vk_api.utils import get_random_id

logger = logging.getLogger(__name__)


def get_default_vk_api():
    """Return the default VK API client if a group token is configured."""
    token = getattr(settings, "VK_GROUP_TOKEN", None)
    if not token:
        logger.warning("VK_GROUP_TOKEN is not set.")
        return None

    return _get_cached_vk_api(token)


@lru_cache(maxsize=1)
def _get_cached_vk_api(token):
    """Create and cache a VK API client for the given token."""
    session = vk_api.VkApi(token=token)
    return session.get_api()


class VKBotService:
    """Send messages through the VK API."""

    def __init__(self, api=None):
        """Use the supplied API client or resolve the default client."""
        self.api = api if api is not None else get_default_vk_api()

    def send_vk_message(self, user_id, text, keyboard=None):
        """Send text with an optional JSON keyboard and report success."""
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
