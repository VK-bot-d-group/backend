from django.db import models

from .constants import SLICE_OUTPUT_STR_METHOD
from .ticket import Ticket


class Message(models.Model):
    """Сообщение клиента или оператора внутри обращения."""

    ticket = models.ForeignKey(
        Ticket,
        on_delete=models.CASCADE,
        related_name='messages',
        verbose_name='Обращение',
    )
    text = models.TextField(verbose_name='Текст сообщения')
    is_from_operator = models.BooleanField(default=False, verbose_name='От оператора')
    vk_event_id = models.CharField(
        max_length=255, unique=True, null=True, blank=True, verbose_name='ID события VK'
    )
    created_at = models.DateTimeField(
        auto_now_add=True, verbose_name='Дата отправки сообщения'
    )

    class Meta:
        verbose_name = 'Сообщение'
        verbose_name_plural = 'Сообщения'
        ordering = ('created_at',)

    def __str__(self):
        return self.text[:SLICE_OUTPUT_STR_METHOD]
