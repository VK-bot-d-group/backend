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

    def test_clear_on_empty_database(self):
        """--clear на пустой БД не падает и сообщает об удалении нуля записей."""
        out = StringIO()
        call_command('seed_db', '--clear', stdout=out)

        self.assertIn('Удалено сгенерированных записей: 0', out.getvalue())
        self.assertFalse(User.objects.exists())
        self.assertFalse(Client.objects.exists())
        self.assertFalse(Ticket.objects.exists())
        self.assertFalse(Message.objects.exists())

    def test_second_seed_run_does_not_conflict(self):
        """Повторный запуск seed_db не конфликтует и добавляет новую партию."""
        call_command('seed_db', stdout=StringIO())
        operators_after_first = User.objects.filter(is_operator=True).count()
        clients_after_first = Client.objects.count()
        tickets_after_first = Ticket.objects.count()
        messages_after_first = Message.objects.count()

        call_command('seed_db', stdout=StringIO())

        self.assertEqual(
            User.objects.filter(is_operator=True).count(), operators_after_first * 2
        )
        self.assertEqual(Client.objects.count(), clients_after_first * 2)
        self.assertEqual(Ticket.objects.count(), tickets_after_first * 2)
        self.assertGreater(Message.objects.count(), messages_after_first)

        operator_vk_ids = list(
            User.objects.exclude(vk_id__isnull=True).values_list('vk_id', flat=True)
        )
        client_vk_ids = list(Client.objects.values_list('vk_id', flat=True))
        self.assertEqual(len(operator_vk_ids), len(set(operator_vk_ids)))
        self.assertEqual(len(client_vk_ids), len(set(client_vk_ids)))

        operator_usernames = list(User.objects.values_list('username', flat=True))
        client_nicknames = list(Client.objects.values_list('nickname', flat=True))
        self.assertEqual(len(operator_usernames), len(set(operator_usernames)))
        self.assertEqual(len(client_nicknames), len(set(client_nicknames)))
