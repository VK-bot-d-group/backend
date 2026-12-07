import logging

import vk_api
from django.conf import settings
from vk_api.exceptions import ApiError
from vk_api.utils import get_random_id

logger = logging.getLogger(__name__)


class VKBotService:
    def __init__(self):
        session = vk_api.VkApi(token=settings.VK_GROUP_TOKEN)
        self.api = session.get_api()

    def send_vk_message(self, user_id, text, keyboard=None):
        params = {
            "user_id": user_id,
            "message": text,
            "random_id": get_random_id(),
        }

        if keyboard is not None:
            params["keyboard"] = keyboard

        try:
            self.api.messages.send(**params)
            return True

        except ApiError as error:
            logger.error("VK API error: code=%s", error.code)
            return False
