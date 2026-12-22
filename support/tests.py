import json

from django.test import SimpleTestCase, TestCase, override_settings

from .models import Client, Message, Ticket
from support.utils.nicknames import make_guest_nickname

URL = '/api/vk-callback/'
TEST_KEY = 'test-secret'


class GuestNicknameTests(SimpleTestCase):
    def setUp(self):
        # Кэш lru_cache живёт между тестами — сбрасываем, чтобы
        # тесты не влияли друг на друга.
        make_guest_nickname.cache_clear()
        self.addCleanup(make_guest_nickname.cache_clear)

    @override_settings(NICKNAME_HMAC_KEY=TEST_KEY)
    def test_format(self):
        name = make_guest_nickname(12345)
        self.assertRegex(name, r'^Гость #[0-9A-F]{6}$')

    @override_settings(NICKNAME_HMAC_KEY=TEST_KEY)
    def test_deterministic(self):
        a = make_guest_nickname(12345)
        b = make_guest_nickname(12345)
        self.assertEqual(a, b)

    @override_settings(NICKNAME_HMAC_KEY=TEST_KEY)
    def test_int_and_str_give_same_result(self):
        a = make_guest_nickname(12345)
        b = make_guest_nickname('12345')
        self.assertEqual(a, b)

    @override_settings(NICKNAME_HMAC_KEY=TEST_KEY)
    def test_different_vk_ids(self):
        a = make_guest_nickname(111)
        b = make_guest_nickname(222)
        self.assertNotEqual(a, b)

    @override_settings(NICKNAME_HMAC_KEY='secret-two')
    def test_key_change_changes_nickname(self):
        with override_settings(NICKNAME_HMAC_KEY='secret-one'):
            make_guest_nickname.cache_clear()
            a = make_guest_nickname(12345)
        make_guest_nickname.cache_clear()
        b = make_guest_nickname(12345)
        self.assertNotEqual(a, b)

    def test_none_vk_id_raises(self):
        with self.assertRaises(ValueError):
            make_guest_nickname(None)

    @override_settings(NICKNAME_HMAC_KEY=TEST_KEY)
    def test_empty_vk_id_raises(self):
        with self.assertRaises(ValueError):
            make_guest_nickname('   ')


class SupportAppConfigTest(SimpleTestCase):
    @override_settings(NICKNAME_HMAC_KEY='')
    def test_ready_fails_without_key(self):
        from django.core.exceptions import ImproperlyConfigured

        from support.apps import SupportConfig

        with self.assertRaises(ImproperlyConfigured):
            SupportConfig.create('support').ready()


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