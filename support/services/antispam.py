"""Ограничение частоты входящих сообщений клиентов VK."""

from django.core.cache import cache
from django.db import transaction

from support.models import Client
from support.services.vk_sender import VKBotService


class AntiSpamService:
    """Скользящее окно для каждого клиента в кеше Django."""

    MESSAGE_LIMIT = 5
    TIME_WINDOW = 60
    WARNING_MESSAGE = (
        'Вы отправляете сообщения слишком часто. '
        'Последнее сообщение не доставлено. Повторите его через минуту.'
    )

    @classmethod
    def check_message(cls, client: Client) -> bool:
        """Учесть новое сообщение и вернуть True, если его можно принять.

        Вызывать один раз после проверки события VK на дубликат.
        """
        # Каждое принятое сообщение занимает одно место ровно на 60 секунд.
        # cache.add не перезаписывает занятое место и не продлевает его срок.
        for slot in range(cls.MESSAGE_LIMIT):
            key = f'antispam:messages:{client.vk_id}:{slot}'
            if cache.add(key, True, timeout=cls.TIME_WINDOW):
                return True

        # Не держим транзакцию вебхука открытой во время запроса к VK.
        transaction.on_commit(lambda: cls.send_warning(client))
        return False

    @classmethod
    def send_warning(cls, client: Client) -> None:
        """Сделать не более одной попытки отправки предупреждения за минуту."""
        key = f'antispam:warning:{client.vk_id}'
        if cache.add(key, True, timeout=cls.TIME_WINDOW):
            VKBotService().send_vk_message(client.vk_id, cls.WARNING_MESSAGE)
