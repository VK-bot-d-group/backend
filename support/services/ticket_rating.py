"""Сервис обработки оценки обращения (задача 21).

Вызывается из вебхука, когда клиент нажал кнопку оценки.
"""

import logging

from django.db import transaction

from support.models import Client, Ticket
from support.services.buttons import RATING_BUTTONS

logger = logging.getLogger(__name__)


@transaction.atomic
def handle_rating(vk_id: int, value: int) -> bool:
    """Записывает оценку в последнее закрытое обращение клиента без оценки.

    Возвращает True, если оценка записана. False — если клиент неизвестен,
    значение вне диапазона 1–5 или закрытого обращения без оценки нет.
    """
    if isinstance(vk_id, bool) or not isinstance(vk_id, int):
        logger.info('Rating from invalid vk_id: %r', vk_id)
        return False

    if isinstance(value, bool) or not isinstance(value, int):
        logger.info('Rating value is not an integer: %r', value)
        return False

    if value not in RATING_BUTTONS:
        logger.info('Rating value out of range: %s', value)
        return False

    try:
        client = Client.objects.get(vk_id=vk_id)
    except Client.DoesNotExist:
        logger.info('Rating from unknown vk_id=%s', vk_id)
        return False

    ticket = (
        Ticket.objects.select_for_update()
        .filter(client=client, status=Ticket.Status.CLOSED, rating__isnull=True)
        .order_by('-created_at', '-pk')
        .first()
    )
    if ticket is None:
        logger.info('No unrated closed ticket for vk_id=%s', vk_id)
        return False

    ticket.rating = value
    ticket.save(update_fields=['rating'])
    return True
