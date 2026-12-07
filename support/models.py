from django.conf import settings
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models


RATING_VALIDATORS = [
    MinValueValidator(1),
    MaxValueValidator(5),
]


class Client(models.Model):
    """Клиент, взаимодействующий с поддержкой через VK."""
    vk_id = models.BigIntegerField(unique=True, verbose_name='ID пользователя')
    nickname = models.CharField(max_length=128, verbose_name='Никнейм')
    created_at = models.DateTimeField(
        auto_now_add=True,
        verbose_name='Дата создания'
    )

    class Meta:
        verbose_name = 'Клиент'
        verbose_name_plural = 'Клиенты'


class Ticket(models.Model):
    """Обращение клиента в службу поддержки."""
    client = models.ForeignKey(
        Client,
        on_delete=models.CASCADE,
        related_name='tickets',
        verbose_name='Клиент'
    )
    operator = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='assigned_tickets',
        verbose_name='Оператор'
    )
    rating = models.PositiveSmallIntegerField(
        null=True,
        blank=True,
        validators=RATING_VALIDATORS,
        verbose_name='Оценка'
    )

    class Status(models.TextChoices):
        OPEN = 'open', 'Открыто'
        IN_PROGRESS = 'in_progress', 'В работе'
        CLOSED = 'closed', 'Закрыто'

    status = models.CharField(
        max_length=20,
        choices=Status.choices,
        default=Status.OPEN,
        verbose_name='Статус'
    )
    created_at = models.DateTimeField(
        auto_now_add=True,
        verbose_name='Дата создания обращения'
    )

    class Meta:
        verbose_name = 'Обращение'
        verbose_name_plural = 'Обращения'


class Message(models.Model):
    """Сообщение клиента или оператора внутри обращения."""
    ticket = models.ForeignKey(
        Ticket,
        on_delete=models.CASCADE,
        related_name='messages',
        verbose_name='Обращение'
    )
    text = models.TextField(verbose_name='Текст сообщения')
    is_from_operator = models.BooleanField(
        default=False,
        verbose_name='От оператора'
    )
    vk_event_id = models.CharField(
        max_length=255,
        unique=True,
        null=True,
        blank=True,
        verbose_name='ID события VK'
    )
    created_at = models.DateTimeField(
        auto_now_add=True,
        verbose_name='Дата отправки сообщения'
    )

    class Meta:
        verbose_name = 'Сообщение'
        verbose_name_plural = 'Сообщения'
