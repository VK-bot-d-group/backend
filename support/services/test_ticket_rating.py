from unittest.mock import patch

from django.test import TestCase

from support.models import Client, Ticket
from support.services.ticket_rating import handle_rating


class HandleRatingTests(TestCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.patcher = patch('support.services.ticket_rating.VKBotService')
        cls.patcher.start()
        cls.addClassCleanup(cls.patcher.stop)

    def setUp(self):
        self.client_obj = Client.objects.create(vk_id=12345, nickname='Гость #3039')
        self.ticket = Ticket.objects.create(
            client=self.client_obj,
            status=Ticket.Status.CLOSED,
        )

    def test_rates_closed_unrated_ticket(self):
        """Оценка записывается в указанное закрытое обращение без оценки."""
        self.assertIs(handle_rating(12345, 5, self.ticket.pk), True)
        self.ticket.refresh_from_db()
        self.assertEqual(self.ticket.rating, 5)

    def test_unknown_client_returns_false(self):
        """Оценка от неизвестного клиента не записывается."""
        self.assertIs(handle_rating(999, 5, self.ticket.pk), False)
        self.ticket.refresh_from_db()
        self.assertIsNone(self.ticket.rating)

    def test_value_out_of_range_returns_false(self):
        """Значения вне диапазона 1–5 отклоняются без записи."""
        for value in (0, 6):
            with self.subTest(value=value):
                self.assertIs(handle_rating(12345, value, self.ticket.pk), False)
        self.ticket.refresh_from_db()
        self.assertIsNone(self.ticket.rating)

    def test_non_integer_args_return_false(self):
        """Нечисловые и булевы аргументы отклоняются без записи."""
        cases = [
            ('12345', 5, self.ticket.pk),
            (12345, '5', self.ticket.pk),
            (12345, True, self.ticket.pk),
            (12345, 5, 'x'),
        ]
        for vk_id, value, ticket_id in cases:
            with self.subTest(vk_id=vk_id, value=value, ticket_id=ticket_id):
                self.assertIs(handle_rating(vk_id, value, ticket_id), False)
        self.ticket.refresh_from_db()
        self.assertIsNone(self.ticket.rating)

    def test_open_ticket_is_not_rated(self):
        """Открытое обращение оценить нельзя — так требует и модель."""
        self.ticket.status = Ticket.Status.OPEN
        self.ticket.save()
        self.assertIs(handle_rating(12345, 5, self.ticket.pk), False)
        self.ticket.refresh_from_db()
        self.assertIsNone(self.ticket.rating)

    def test_rates_only_ticket_from_payload(self):
        """Оценивается тикет из payload, другие закрытые не трогаются."""
        latest = Ticket.objects.create(
            client=self.client_obj, status=Ticket.Status.CLOSED
        )
        self.assertIs(handle_rating(12345, 3, latest.pk), True)
        latest.refresh_from_db()
        self.assertEqual(latest.rating, 3)
        self.ticket.refresh_from_db()
        self.assertIsNone(self.ticket.rating)

    def test_second_press_does_not_overwrite(self):
        """Повторная оценка того же тикета не перезаписывает значение."""
        self.assertIs(handle_rating(12345, 4, self.ticket.pk), True)
        self.assertIs(handle_rating(12345, 5, self.ticket.pk), False)
        self.ticket.refresh_from_db()
        self.assertEqual(self.ticket.rating, 4)

    def test_second_press_on_latest_keyboard_does_not_rate_older_ticket(self):
        """Два закрытых тикета без оценки, два нажатия по клавиатуре последнего."""
        older = self.ticket
        latest = Ticket.objects.create(
            client=self.client_obj, status=Ticket.Status.CLOSED
        )

        self.assertIs(handle_rating(12345, 5, latest.pk), True)
        self.assertIs(handle_rating(12345, 5, latest.pk), False)

        latest.refresh_from_db()
        self.assertEqual(latest.rating, 5)
        older.refresh_from_db()
        self.assertIsNone(older.rating)

    def test_foreign_client_ticket_returns_false(self):
        """Тикет другого клиента не оценивается по чужому vk_id."""
        other_client = Client.objects.create(vk_id=1, nickname='Гость #1')
        other_ticket = Ticket.objects.create(
            client=other_client, status=Ticket.Status.CLOSED
        )
        self.assertIs(handle_rating(12345, 5, other_ticket.pk), False)
        other_ticket.refresh_from_db()
        self.assertIsNone(other_ticket.rating)
        self.ticket.refresh_from_db()
        self.assertIsNone(self.ticket.rating)
