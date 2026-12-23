import json
from io import StringIO
from http import HTTPStatus
from unittest.mock import patch

from django.core.management import call_command
from django.contrib.auth import get_user_model
from django.test import TestCase, override_settings
from django.urls import reverse

from support.models import Client, Message, Ticket


User = get_user_model()

CHANGE_TICKET_URL = 'admin:support_ticket_change'
PATH_SEND_VK_MESSAGE = (
    'support.services.vk_sender.VKBotService.send_vk_message'
)
MANUAL_VK_ID = 1
URL = '/api/vk-callback/'


class CommonBaseTest(TestCase):
    """Общий базовый класс для тестов.

    Создаёт пользователя-оператора,
    клиента, его обращение и тикет по обращению.
    """

    @classmethod
    def setUpTestData(cls):
        cls.user = User.objects.create_superuser(
            username='testuser',
            password='testpassword',
            display_name='Тестовый оператор',
            vk_id=123456789,
        )
        cls.vk_client = Client.objects.create(
            vk_id=987654321, nickname='testclient'
        )
        cls.ticket = Ticket.objects.create(
            client=cls.vk_client, operator=cls.user, status=Ticket.Status.OPEN
        )
        cls.message = Message.objects.create(
            ticket=cls.ticket,
            text='Тестовое сообщение от клиента',
            is_from_operator=False,
            vk_event_id='2h92uh42',
        )
        cls.form_data = {
            'client': cls.vk_client.pk,
            'operator': cls.user.pk,
            'status': cls.ticket.status,
            'answer_text': 'Ответ оператора',
            'messages-TOTAL_FORMS': '0',
            'messages-INITIAL_FORMS': '0',
        }


class TestOperatorAnswerSend(CommonBaseTest):
    """Набор тестов, проверяющих отправку ответа оператора."""

    def setUp(self):
        self.client.force_login(self.user)
        self.url = reverse(CHANGE_TICKET_URL, args=[self.ticket.pk])

    @patch(PATH_SEND_VK_MESSAGE, return_value=True)
    def test_send_empty_str_answer_text(self, mock_send):
        """Проверяет, что при отправке пустой строки в ответе, сообщение
        не отправлено и в базу данных не записано.
        """
        self.form_data['answer_text'] = ''
        response = self.client.post(self.url, self.form_data)
        self.assertEqual(response.status_code, HTTPStatus.FOUND)
        mock_send.assert_not_called()
        self.assertFalse(Message.objects.filter(is_from_operator=True).exists())
        self.ticket.refresh_from_db()
        self.assertEqual(self.ticket.status, Ticket.Status.OPEN)

    @patch(PATH_SEND_VK_MESSAGE, return_value=True)
    def test_user_send_answer(self, mock_send):
        """Проверяет, что при отправке ответа, ответ сохранятся в модели
        и статус тикета меняется на В работе.
        """
        self.client.post(self.url, self.form_data)
        mock_send.assert_called_once_with(
            self.vk_client.vk_id, self.form_data['answer_text']
        )
        self.assertTrue(Message.objects.filter(is_from_operator=True).exists())
        self.ticket.refresh_from_db()
        self.assertEqual(self.ticket.status, Ticket.Status.IN_PROGRESS)

    @patch(PATH_SEND_VK_MESSAGE, return_value=False)
    def test_user_cant_send_answer(self, mock_send):
        """Проверяет, что при ошибке отправки сообщения,
        оно в базу не записано, статус тикета не изменен.
        """
        self.client.post(self.url, self.form_data)
        mock_send.assert_called_once_with(
            self.vk_client.vk_id, self.form_data['answer_text']
        )
        self.assertFalse(Message.objects.filter(is_from_operator=True).exists())
        self.ticket.refresh_from_db()
        self.assertEqual(self.ticket.status, Ticket.Status.OPEN)

    @patch(PATH_SEND_VK_MESSAGE, return_value=True)
    def test_ticket_operator_none_operator_is_user(self, mock_send):
        """Проверяет, если модератор не назначил оператора и отвечает сам,
        то он записывается в качестве оператора.
        """
        self.ticket.operator = None
        self.ticket.save()
        self.form_data['operator'] = ''
        self.client.post(self.url, self.form_data)
        mock_send.assert_called_once_with(
            self.vk_client.vk_id, self.form_data['answer_text']
        )
        self.assertTrue(Message.objects.filter(is_from_operator=True).exists())
        self.ticket.refresh_from_db()
        self.assertEqual(self.ticket.operator, self.user)


@override_settings(
    VK_CALLBACK_SECRET='test-secret',
    VK_CONFIRMATION_TOKEN='confirm-me',
)
class VKCallbackTests(TestCase):
    """Проверки /api/vk-callback/ в штатном режиме (secret задан)."""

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
        r = self.client.post(
            URL, data='not-json', content_type='application/json'
        )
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
