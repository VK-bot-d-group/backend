"""Тесты команды генерации тестовых данных."""

from io import StringIO

from django.core.management import call_command
from django.test import TestCase

from support.models import Client, Message, Ticket
from users.models import User

MANUAL_VK_ID = 1


class SeedDbCommandTests(TestCase):
    """Проверки команды seed_db."""

    def test_seed_creates_consistent_dataset(self):
        """seed_db создаёт связные обращения с корректными оценками."""
        call_command('seed_db', stdout=StringIO())

        self.assertTrue(User.objects.filter(is_operator=True).exists())
        self.assertTrue(Client.objects.exists())
        self.assertTrue(Ticket.objects.exists())
        self.assertTrue(Message.objects.exists())

        for ticket in Ticket.objects.select_related('client', 'operator'):
            self.assertIsNotNone(ticket.client)
            self.assertIsNotNone(ticket.operator)
            if ticket.status == Ticket.Status.CLOSED:
                self.assertIsNotNone(ticket.rating)
            else:
                self.assertIsNone(ticket.rating)

        for message in Message.objects.all():
            self.assertTrue(message.text.strip())
            self.assertIsNotNone(message.ticket_id)

    def test_clear_only_removes_seeded_data(self):
        """--clear удаляет только сгенерированные данные, не создавая новых."""
        manual_operator = User.objects.create_user(username='manual_operator')
        manual_client = Client.objects.create(
            nickname='manual_client', vk_id=MANUAL_VK_ID
        )

        call_command('seed_db', stdout=StringIO())
        call_command('seed_db', '--clear', stdout=StringIO())

        self.assertTrue(User.objects.filter(pk=manual_operator.pk).exists())
        self.assertTrue(Client.objects.filter(pk=manual_client.pk).exists())
        self.assertFalse(User.objects.filter(username__startswith='seed_').exists())
        self.assertFalse(Client.objects.filter(nickname__startswith='seed_').exists())
        self.assertFalse(Ticket.objects.exists())
        self.assertFalse(Message.objects.exists())
