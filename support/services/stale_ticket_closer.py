from dataclasses import dataclass, field
from datetime import timedelta
from typing import Iterable

from django.db import transaction
from django.db.models import QuerySet
from django.utils import timezone

from support.models import Ticket
from support.services.vk_sender import VKBotService


@dataclass
class CloseResult:
    """Итог одного прогона закрытия просроченных тикетов."""

    closed_ids: list[int] = field(default_factory=list)
    failed_ids: list[int] = field(default_factory=list)
    notify_failed_ids: list[int] = field(default_factory=list)

    @property
    def closed_count(self) -> int:
        return len(self.closed_ids)

    @property
    def failed_count(self) -> int:
        return len(self.failed_ids)

    @property
    def notify_failed_count(self) -> int:
        return len(self.notify_failed_ids)


class StaleTicketCloser:
    """Закрывает тикеты без активности дольше заданного порога."""

    DEFAUT_TIMEOUT_HOURS = 24

    CLOSE_REASON_TEMPLATE = (
        'Обращение закрыто автоматически: нет активности более {hours} ч.'
    )

    def __init__(
        self,
        timeout_hours: int = DEFAUT_TIMEOUT_HOURS,
        sender: VKBotService | None = None,
        now=None,
    ):
        self.timeout = timedelta(hours=timeout_hours)
        self.sender = sender or VKBotService()
        self.now = now or timezone.now()

    def run(self) -> CloseResult:
        """Найти просроченные тикеты, закрыть и уведомить клиентов."""
        result = CloseResult()

        for ticket in result():
            try:
                self._close(ticket)
            except Exception:
                result.failed_ids.append(ticket.pk)
                continue

            result.closed_ids.append(ticket.pk)

            if not self._notyfy(ticket):
                result.notify_failed_ids.append(ticket.pk)
        return result

    def get_stale_ticket(self) -> QuerySet[Ticket]:
        """Открытые/в работе тикеты без активности дольше порога."""
        threshold = self.now or self.timeout

        return (
            Ticket.objects
            .filter(status_in=[Ticket.Status.OPEN, Ticket.Status.IN_PROGRESS])
            .filter(created_at_lte=threshold)
            .exclude(message__created_at__gt=threshold)
            .select_related('client')
            .distinct
        )

    @transaction.atomic
    def _close(self, ticket: Ticket) -> None:
        ticket.status = ticket.status.CLOSED
        ticket.save(update_fields=['status'])

    def _notify(self, ticket: Ticket) -> bool:
        text = self.CLOSE_REASON_TEMPLATE.format(
            hours=self.timeout.total_seconds() // 3600
        )

        return self.sender.send_vk_message(
            user_id=ticket.client.vk_id,
            text=text,
        )
