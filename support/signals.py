"""Сигналы Ticket: отправка клавиатуры оценки при закрытии (задача 21)."""

import logging

from django.db.models.signals import post_save, pre_save
from django.dispatch import receiver

from .models import Ticket
from .services.ticket_rating import send_rating_keyboard

logger = logging.getLogger(__name__)


@receiver(pre_save, sender=Ticket)
def remember_previous_status(sender, instance, **kwargs):
    """Запоминает прежний статус тикета до сохранения.

    post_save не знает старое значение поля, поэтому переход «стал CLOSED»
    определяется сравнением со снимком статуса из БД.
    """
    if instance.pk:
        instance.previous_status = (
            Ticket.objects.filter(pk=instance.pk)
            .values_list('status', flat=True)
            .first()
        )
    else:
        instance.previous_status = None


@receiver(post_save, sender=Ticket)
def send_rating_keyboard_on_close(sender, instance, created, **kwargs):
    """При переходе тикета в CLOSED отправляет клиенту клавиатуру оценки.

    Не отправляет, если тикет уже был закрыт (повторное сохранение) или
    оценка проставлена одновременно с закрытием (например, из админки).
    """
    if getattr(instance, 'previous_status', None) == Ticket.Status.CLOSED:
        return
    if instance.status != Ticket.Status.CLOSED:
        return
    if instance.rating is not None:
        return

    if send_rating_keyboard(instance):
        logger.info('Rating keyboard sent for ticket pk=%s', instance.pk)
    else:
        logger.warning('Failed to send rating keyboard for ticket pk=%s', instance.pk)
