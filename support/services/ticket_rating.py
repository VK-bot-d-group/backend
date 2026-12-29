"""Сервис обработки оценки обращения (задача 21).

Отправляет клавиатуру оценки при закрытии обращения и обрабатывает
нажатие кнопки оценки из вебхука.
"""

import logging

from django.db import transaction

from support.models import Client, Ticket
from support.services.buttons import RATING_VALUES
from support.services.keyboards import get_rating_keyboard
from support.services.vk_sender import VKBotService

logger = logging.getLogger(__name__)

RATING_REQUEST_TEXT = 'Обращение закрыто. Пожалуйста, оцените работу поддержки.'


def send_rating_keyboard(ticket: Ticket) -> bool:
    """Отправляет клиенту сообщение с клавиатурой оценки по обращению.

    Возвращает True, если сообщение ушло в VK.
    """
    return VKBotService().send_vk_message(
        ticket.client.vk_id,
        RATING_REQUEST_TEXT,
        keyboard=get_rating_keyboard(ticket.pk),
    )


def _is_not_int(obj) -> bool:
    """True, если obj не целое число (bool тоже не считается)."""
    return isinstance(obj, bool) or not isinstance(obj, int)


@transaction.atomic
def handle_rating(vk_id: int, value: int, ticket_id: int) -> bool:
    """Записывает оценку в указанное закрытое обращение клиента.

    Возвращает True, если оценка записана. False — если клиент неизвестен,
    ticket_id не найден среди закрытых обращений этого клиента без оценки,
    или значение вне диапазона 1–5.
    """
    if _is_not_int(vk_id) or _is_not_int(value) or _is_not_int(ticket_id):
        logger.info(
            'Rating with invalid arguments: vk_id=%r, value=%r, ticket_id=%r',
            vk_id,
            value,
            ticket_id,
        )
        return False

    if value not in RATING_VALUES:
        logger.info('Rating value out of range: %s', value)
        return False

    try:
        client = Client.objects.get(vk_id=vk_id)
    except Client.DoesNotExist:
        logger.info('Rating from unknown vk_id=%s', vk_id)
        return False

    try:
        ticket = Ticket.objects.select_for_update().get(
            pk=ticket_id,
            client=client,
            status=Ticket.Status.CLOSED,
            rating__isnull=True,
        )
    except Ticket.DoesNotExist:
        logger.info('No unrated closed ticket pk=%s for vk_id=%s', ticket_id, vk_id)
        return False

    ticket.rating = value
    ticket.save(update_fields=['rating'])
    return True
