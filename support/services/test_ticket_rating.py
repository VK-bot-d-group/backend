from django.test import TestCase

from support.models import Client, Ticket
from support.services.ticket_rating import handle_rating


class HandleRatingTests(TestCase):
    def setUp(self):
        self.client_obj = Client.objects.create(vk_id=12345, nickname='Гость #3039')
        self.ticket = Ticket.objects.create(
            client=self.client_obj,
            status=Ticket.Status.CLOSED,
        )

    def test_rates_closed_unrated_ticket(self):
        """Оценка записывается в закрытое обращение без оценки."""
        self.assertIs(handle_rating(12345, 5), True)
        self.ticket.refresh_from_db()
        self.assertEqual(self.ticket.rating, 5)

    def test_unknown_client_returns_false(self):
        """Оценка от неизвестного клиента не записывается."""
        self.assertIs(handle_rating(999, 5), False)
        self.ticket.refresh_from_db()
        self.assertIsNone(self.ticket.rating)

    def test_value_out_of_range_returns_false(self):
        """Значения вне диапазона 1–5 отклоняются без записи."""
        for value in (0, 6):
            with self.subTest(value=value):
                self.assertIs(handle_rating(12345, value), False)
        self.ticket.refresh_from_db()
        self.assertIsNone(self.ticket.rating)

    def test_non_integer_value_returns_false(self):
        """Нечисловые и булевы значения отклоняются без записи."""
        for value in ('5', 5.0, None, True):
            with self.subTest(value=value):
                self.assertIs(handle_rating(12345, value), False)
        self.ticket.refresh_from_db()
        self.assertIsNone(self.ticket.rating)

    def test_non_integer_vk_id_returns_false(self):
        """Нечисловой vk_id отклоняется без записи."""
        self.assertIs(handle_rating('12345', 5), False)
        self.ticket.refresh_from_db()
        self.assertIsNone(self.ticket.rating)

    def test_open_ticket_is_not_rated(self):
        """Открытое обращение оценить нельзя — так требует и модель."""
        self.ticket.status = Ticket.Status.OPEN
        self.ticket.save()
        self.assertIs(handle_rating(12345, 5), False)
        self.ticket.refresh_from_db()
        self.assertIsNone(self.ticket.rating)

    def test_rates_latest_unrated_closed_ticket(self):
        """При нескольких закрытых оценивается самое позднее без оценки."""
        latest = Ticket.objects.create(
            client=self.client_obj, status=Ticket.Status.CLOSED
        )
        self.assertIs(handle_rating(12345, 3), True)
        latest.refresh_from_db()
        self.assertEqual(latest.rating, 3)
        self.ticket.refresh_from_db()
        self.assertIsNone(self.ticket.rating)

    def test_second_press_does_not_overwrite(self):
        """Повторная оценка не перезаписывает уже проставленную."""
        self.assertIs(handle_rating(12345, 4), True)
        self.assertIs(handle_rating(12345, 5), False)
        self.ticket.refresh_from_db()
        self.assertEqual(self.ticket.rating, 4)
