from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models

from .client import Client

RATING_VALIDATORS = [
    MinValueValidator(1),
    MaxValueValidator(5),
]


class Ticket(models.Model):
    """Обращение клиента в службу поддержки."""

    client = models.ForeignKey(
        Client, on_delete=models.CASCADE, related_name='tickets', verbose_name='Клиент'
    )
    operator = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='assigned_tickets',
        verbose_name='Оператор',
    )
    rating = models.PositiveSmallIntegerField(
        null=True, blank=True, validators=RATING_VALIDATORS, verbose_name='Оценка'
    )

    class Status(models.TextChoices):
        OPEN = 'open', 'Открыто'
        IN_PROGRESS = 'in_progress', 'В работе'
        CLOSED = 'closed', 'Закрыто'

    status = models.CharField(
        max_length=20,
        choices=Status.choices,
        default=Status.OPEN,
        verbose_name='Статус',
    )
    created_at = models.DateTimeField(
        auto_now_add=True, verbose_name='Дата создания обращения'
    )

    class Meta:
        verbose_name = 'Обращение'
        verbose_name_plural = 'Обращения'
        ordering = ('-created_at',)
        indexes = [
            models.Index(
                fields=['status', '-created_at'], name='ticket_status_created_idx'
            ),
        ]
        constraints = [
            models.CheckConstraint(
                condition=(
                    models.Q(rating__isnull=True)
                    | (models.Q(rating__gte=1) & models.Q(rating__lte=5))
                ),
                name='ticket_rating_between_1_5',
                violation_error_message='Оценка должна быть в пределах от 1 до 5',
            ),
            models.CheckConstraint(
                condition=(models.Q(rating__isnull=True) | models.Q(status='closed')),
                name='ticket_rating_only_when_closed',
                violation_error_message=(
                    'Оценку можно поставить только закрытому обращению'
                ),
            ),
        ]

    def clean(self):
        super().clean()
        if self.rating is not None and self.status != self.Status.CLOSED:
            raise ValidationError(
                {'rating': 'Оценку можно поставить только закрытому обращению.'}
            )

    def __str__(self):
        return f'Обращение #{self.pk} ({self.client})'
