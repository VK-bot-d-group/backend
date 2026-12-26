"""Тесты команды seed_db и VK Callback API."""

import json
from io import StringIO
from unittest.mock import patch

from django.core.cache import cache
from django.core.management import call_command
from django.test import TestCase, override_settings

from support.models import Client, Message, Ticket
from support.services.antispam import AntiSpamService
from users.models import User

MANUAL_VK_ID = 1
URL = '/api/vk-callback/'


@override_settings(
    VK_CALLBACK_SECRET='test-secret',
    VK_CONFIRMATION_TOKEN='confirm-me',
    CACHES={
        'default': {
            'BACKEND': 'django.core.cache.backends.locmem.LocMemCache',
            'LOCATION': 'vk-callback-tests',
        }
    },
)
class VKCallbackTests(TestCase):
    """Проверки /api/vk-callback/ в штатном режиме (secret задан)."""

    def setUp(self):
        self.addCleanup(cache.clear)

    def _post(self, payload):
        return self.client.post(
            URL,
            data=json.dumps(payload),
            content_type='application/json',
        )

    def test_confirmation_returns_token(self):
        r = self._post(
            {
                'type': 'confirmation',
                'secret': 'test-secret',
                'group_id': 1,
            }
        )
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.content.decode(), 'confirm-me')
        self.assertTrue(r['Content-Type'].startswith('text/plain'))

    def test_bad_secret_rejected(self):
        r = self._post({'type': 'confirmation', 'secret': 'nope'})
        self.assertEqual(r.status_code, 403)
        self.assertEqual(Client.objects.count(), 0)
        self.assertEqual(Message.objects.count(), 0)

    def test_missing_secret_rejected(self):
        r = self._post({'type': 'confirmation'})
        self.assertEqual(r.status_code, 403)

    def test_bad_json(self):
        r = self.client.post(URL, data='not-json', content_type='application/json')
        self.assertEqual(r.status_code, 400)

    def test_get_not_allowed(self):
        r = self.client.get(URL)
        self.assertEqual(r.status_code, 405)

    def test_unknown_event_type_returns_ok(self):
        r = self._post({'type': 'wall_post_new', 'secret': 'test-secret'})
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.content.decode(), 'ok')

    def test_message_new_creates_client_ticket_message(self):
        r = self._post(
            {
                'type': 'message_new',
                'secret': 'test-secret',
                'event_id': 'evt-1',
                'group_id': 1,
                'object': {
                    'message': {
                        'from_id': 12345,
                        'peer_id': 12345,
                        'text': 'Нужна помощь',
                    },
                },
            }
        )
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.content.decode(), 'ok')

        client = Client.objects.get(vk_id=12345)
        ticket = Ticket.objects.get(client=client)
        self.assertEqual(ticket.status, Ticket.Status.OPEN)

        message = Message.objects.get(ticket=ticket)
        self.assertEqual(message.text, 'Нужна помощь')
        self.assertFalse(message.is_from_operator)
        self.assertEqual(message.vk_event_id, 'evt-1')

    def test_duplicate_event_id_is_idempotent(self):
        payload = {
            'type': 'message_new',
            'secret': 'test-secret',
            'event_id': 'evt-dup',
            'object': {'message': {'from_id': 111, 'text': 'hi'}},
        }
        r1 = self._post(payload)
        r2 = self._post(payload)
        self.assertEqual(r1.content.decode(), 'ok')
        self.assertEqual(r2.content.decode(), 'ok')

        self.assertEqual(Client.objects.count(), 1)
        self.assertEqual(Ticket.objects.count(), 1)
        self.assertEqual(Message.objects.count(), 1)

    def _post_message(self, vk_id, event_id):
        with self.captureOnCommitCallbacks(execute=True):
            response = self._post(
                {
                    'type': 'message_new',
                    'secret': 'test-secret',
                    'event_id': event_id,
                    'object': {'message': {'from_id': vk_id, 'text': 'Привет'}},
                }
            )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.content, b'ok')

    @patch('support.services.antispam.VKBotService')
    def test_rate_limit_warns_once_and_does_not_reopen_ticket(self, bot):
        for i in range(5):
            self._post_message(111, f'evt-{i}')
        bot.assert_not_called()
        Ticket.objects.update(status=Ticket.Status.CLOSED)

        self._post_message(111, 'blocked-1')
        self._post_message(111, 'blocked-2')
        self.assertEqual(Message.objects.count(), 5)
        self.assertEqual(Ticket.objects.count(), 1)
        self.assertEqual(Ticket.objects.get().status, Ticket.Status.CLOSED)
        bot.return_value.send_vk_message.assert_called_once_with(
            111, AntiSpamService.WARNING_MESSAGE
        )

        self._post_message(222, 'other-client')
        self.assertTrue(Message.objects.filter(ticket__client__vk_id=222).exists())

    @patch('support.services.antispam.VKBotService')
    def test_duplicate_event_does_not_consume_limit(self, bot):
        self._post_message(111, 'evt-0')
        for i in range(5):
            self._post_message(111, f'evt-{i}')
        self.assertEqual(Message.objects.count(), 5)
        bot.assert_not_called()

    @patch('support.services.antispam.VKBotService')
    def test_rate_limit_releases_one_slot_at_a_time(self, bot):
        with patch('time.time', return_value=1000) as now:
            self._post_message(111, 'first')
            now.return_value = 1010
            for i in range(4):
                self._post_message(111, f'evt-{i}')
            now.return_value = 1059
            self._post_message(111, 'too-early')
            now.return_value = 1060
            self._post_message(111, 'accepted')
            self._post_message(111, 'still-blocked')

        self.assertEqual(Message.objects.count(), 6)
        self.assertTrue(Message.objects.filter(vk_event_id='accepted').exists())
        bot.return_value.send_vk_message.assert_called_once()

    def test_second_message_goes_to_same_open_ticket(self):
        self._post(
            {
                'type': 'message_new',
                'secret': 'test-secret',
                'event_id': 'evt-a',
                'object': {'message': {'from_id': 222, 'text': 'первое'}},
            }
        )
        self._post(
            {
                'type': 'message_new',
                'secret': 'test-secret',
                'event_id': 'evt-b',
                'object': {'message': {'from_id': 222, 'text': 'второе'}},
            }
        )
        self.assertEqual(Client.objects.count(), 1)
        self.assertEqual(Ticket.objects.count(), 1)
        self.assertEqual(Message.objects.count(), 2)

    def test_forwarded_metadata_is_ignored(self):
        self._post(
            {
                'type': 'message_new',
                'secret': 'test-secret',
                'event_id': 'evt-fwd',
                'object': {
                    'message': {
                        'from_id': 555,
                        'text': 'смотри что переслали',
                        'fwd_messages': [
                            {'from_id': 99999, 'text': 'секрет пересланного'},
                        ],
                        'reply_message': {'from_id': 88888, 'text': 'скрытый ответ'},
                        'attachments': [
                            {'type': 'photo', 'photo': {'owner_id': 77777}},
                        ],
                    },
                },
            }
        )

        # только отправитель входящего сообщения стал клиентом
        self.assertEqual(Client.objects.count(), 1)
        self.assertEqual(Client.objects.get().vk_id, 555)

        # и одно сообщение с исходным текстом, без чужих данных
        self.assertEqual(Message.objects.count(), 1)
        self.assertEqual(Message.objects.get().text, 'смотри что переслали')

    def test_attachment_only_message_is_saved_with_empty_text(self):
        self._post(
            {
                'type': 'message_new',
                'secret': 'test-secret',
                'event_id': 'evt-no-text',
                'object': {
                    'message': {'from_id': 42, 'attachments': [{'type': 'photo'}]}
                },
            }
        )
        self.assertEqual(Message.objects.count(), 1)
        self.assertEqual(Message.objects.get().text, '')

    def test_event_without_event_id_still_ok(self):
        r = self._post(
            {
                'type': 'message_new',
                'secret': 'test-secret',
                'object': {'message': {'from_id': 1, 'text': 'x'}},
            }
        )
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.content.decode(), 'ok')
        self.assertEqual(Message.objects.count(), 0)

    def test_event_without_from_id_still_ok(self):
        r = self._post(
            {
                'type': 'message_new',
                'secret': 'test-secret',
                'event_id': 'evt-no-from',
                'object': {'message': {'text': 'x'}},
            }
        )
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.content.decode(), 'ok')
        self.assertEqual(Client.objects.count(), 0)


@override_settings(VK_CALLBACK_SECRET='', VK_CONFIRMATION_TOKEN='c')
class VKCallbackNoSecretTests(TestCase):
    """Поведение /api/vk-callback/, когда секретный ключ не настроен."""

    def test_allows_request_when_secret_not_configured(self):
        r = self.client.post(
            URL,
            data=json.dumps({'type': 'confirmation'}),
            content_type='application/json',
        )
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.content.decode(), 'c')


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
