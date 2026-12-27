from django.db import models

from .constants import SLICE_OUTPUT_STR_METHOD


class Client(models.Model):
    """Клиент, взаимодействующий с поддержкой через VK."""

    vk_id = models.BigIntegerField(unique=True, verbose_name='ID пользователя')
    nickname = models.CharField(max_length=128, verbose_name='Никнейм')
    created_at = models.DateTimeField(auto_now_add=True, verbose_name='Дата создания')

    class Meta:
        verbose_name = 'Клиент'
        verbose_name_plural = 'Клиенты'
        ordering = ('nickname',)

    def __str__(self):
        return self.nickname[:SLICE_OUTPUT_STR_METHOD]
