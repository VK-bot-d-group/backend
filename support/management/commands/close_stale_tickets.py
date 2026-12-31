from django.core.management.base import BaseCommand

from support.services.stale_ticket_closer import StaleTicketCloser


class Command(BaseCommand):
    """Команды для закрытия неактивных тикетов и уведомления клиентов."""

    help = 'Закрывает тикеты без активности дольше 24 часов и уведомляет клиентов.'

    def add_arguments(self, parser):
        parser.add_argument(
            '--hours',
            type=int,
            default=StaleTicketCloser.DEFAULT_TIMEOUT_HOURS,
            help='Порог неактивности в часах (по умолчанию 24).',
        )

        parser.add_argument(
            '--dry-run',
            action='store_true',
            help='Показать, какие тикеты будут закрыты, без изменений.',
        )

    def handle(self, *args, **options):

        closer = StaleTicketCloser(timeout_hours=options['hours'])

        if options['dry_run']:
            tickets = closer.get_stale_tickets()

            self.stdout.write(f'Будет закрыто тикетов {tickets.count()}')

            for ticket in tickets:
                self.stdout.write(f'  #{ticket.pk} - {ticket.client.nickname}')
            return

        result = closer.run()

        self.stdout.write(
            self.style.SUCCESS(
                f'Закрыто {result.closed_count},'
                f'ошибок закрытия {result.failed_count},'
                f'ошибок уведомления {result.notify_failed_count}'
            )
        )

        if result.failed_ids:
            self.stdout.write(
                self.style.WARNING(f'Не удалось закрыть: {result.failed_ids}')
            )

        if result.notify_failed_ids:
            self.stdout.write(
                self.style.WARNING(
                    f'Закрыты, но не уведомлены: {result.notify_failed_ids}'
                )
            )
