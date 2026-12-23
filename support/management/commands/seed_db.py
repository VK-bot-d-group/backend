"""Команда генерации тестовых данных.

Создаёт фейковых операторов, клиентов, тикеты и диалоги с маркером ``seed_``.
По умолчанию: 5 операторов, 20 клиентов, 30 тикетов, 1–10 сообщений на тикет.
С флагом ``--clear`` удаляет только ранее сгенерированные данные.
"""

from datetime import timezone

from django.core.management.base import BaseCommand, CommandParser
from faker import Faker

from support.models import Client, Message, Ticket
from users.models import User

FAKER = Faker('ru_RU')

SEED_PREFIX = 'seed_'

OPERATORS_COUNT = 5
CLIENTS_COUNT = 20
TICKETS_COUNT = 30
MIN_MESSAGES = 1
MAX_MESSAGES = 10
MIN_RATING = 1
MAX_RATING = 5


def seed_name(value: str) -> str:
    """Отмечает сгенерированное имя маркером seed_."""
    return f'{SEED_PREFIX}{value}'


def unique_vk_id(model: type[Client] | type[User]) -> int:
    """Возвращает VK ID, не занятый в переданной модели.

    Пересечение vk_id между Client и User на данный момент допускается
    до уточнения требований.
    """
    while True:
        candidate = FAKER.unique.random_number(digits=9, fix_len=True)
        if not model.objects.filter(vk_id=candidate).exists():
            return candidate


def clear_seeded_data() -> int:
    """Удаляет только данные с маркером seed_ и возвращает общее число удалённых."""
    deleted_with_clients, _ = Client.objects.filter(
        nickname__startswith=SEED_PREFIX
    ).delete()
    deleted_with_operators, _ = User.objects.filter(
        username__startswith=SEED_PREFIX
    ).delete()
    return deleted_with_clients + deleted_with_operators


def create_operators() -> list[User]:
    """Создаёт фейковых операторов и возвращает их список."""
    operators = []
    for _ in range(OPERATORS_COUNT):
        operators.append(
            User.objects.create_user(
                username=seed_name(FAKER.unique.user_name()),
                display_name=FAKER.name(),
                vk_id=unique_vk_id(User),
                is_operator=True,
                is_on_shift=FAKER.boolean(),
            )
        )
    return operators


def create_clients() -> list[Client]:
    """Создаёт фейковых клиентов и возвращает их список."""
    clients = []
    for _ in range(CLIENTS_COUNT):
        clients.append(
            Client.objects.create(
                nickname=seed_name(FAKER.user_name()),
                vk_id=unique_vk_id(Client),
            )
        )
    return clients


def create_tickets(clients: list[Client], operators: list[User]) -> list[Ticket]:
    """Создаёт фейковые обращения и возвращает их список.

    У закрытых обращений есть оценка, у остальных — нет.
    """
    tickets = []
    for _ in range(TICKETS_COUNT):
        status = FAKER.random_element(Ticket.Status.values)
        rating = (
            FAKER.random_int(min=MIN_RATING, max=MAX_RATING)
            if status == Ticket.Status.CLOSED
            else None
        )
        ticket = Ticket.objects.create(
            client=FAKER.random_element(clients),
            operator=FAKER.random_element(operators),
            status=status,
            rating=rating,
        )
        created_at = FAKER.date_time_between(
            start_date='-30d',
            end_date='now',
            tzinfo=timezone.utc,
        )
        Ticket.objects.filter(pk=ticket.pk).update(created_at=created_at)
        ticket.created_at = created_at
        tickets.append(ticket)
    return tickets


def create_messages(tickets: list[Ticket]) -> int:
    """Создаёт фейковую переписку внутри обращений и возвращает число сообщений."""
    created_count = 0
    for ticket in tickets:
        for index in range(FAKER.random_int(min=MIN_MESSAGES, max=MAX_MESSAGES)):
            message = Message.objects.create(
                ticket=ticket,
                text=FAKER.sentence(nb_words=8),
                is_from_operator=bool(index % 2),
                vk_event_id=f'{SEED_PREFIX}_event_{ticket.pk}_{index}',
            )
            Message.objects.filter(pk=message.pk).update(
                created_at=FAKER.date_time_between(
                    start_date=ticket.created_at,
                    end_date='now',
                    tzinfo=timezone.utc,
                )
            )
            created_count += 1
    return created_count


class Command(BaseCommand):
    """Заполняет базу тестовыми данными или очищает их по флагу --clear."""

    help = (
        'Создаёт 5 операторов, 20 клиентов, 30 тикетов и переписку; '
        'с --clear только удаляет сгенерированные данные.'
    )

    def add_arguments(self, parser: CommandParser) -> None:
        """Добавляет флаг очистки предыдущих сгенерированных данных."""
        parser.add_argument(
            '--clear',
            action='store_true',
            help='Только удалить сгенерированные данные, без создания новых.',
        )

    def handle(self, *args: object, **options: object) -> None:
        """Удаляет старые данные при --clear или создаёт новую тестовую партию."""
        if options['clear']:
            deleted_count = clear_seeded_data()
            self.stdout.write(
                self.style.SUCCESS(f'Удалено сгенерированных записей: {deleted_count}')
            )
            return

        operators = create_operators()
        clients = create_clients()
        tickets = create_tickets(clients, operators)
        messages_count = create_messages(tickets)

        self.stdout.write(
            self.style.SUCCESS(
                f'Создано: операторов — {len(operators)}, '
                f'клиентов — {len(clients)}, тикетов — {len(tickets)}, '
                f'сообщений — {messages_count}.'
            )
        )
