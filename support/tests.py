"""Тесты команд seed_db/load_faq и VK Callback API."""

import json
from io import StringIO
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from django.core.management import call_command
from django.test import TestCase, override_settings

from support.management.commands.load_faq import PLACEHOLDER_PREFIX
from support.models import Client, FAQCategory, FAQItem, Message, Ticket
from support.services.keyboards import get_rating_keyboard
from support.services.ticket_rating import RATING_REQUEST_TEXT
from users.models import User

MANUAL_VK_ID = 1
URL = '/api/vk-callback/'

SAMPLE_FAQ = [
    {
        'category': 'Общие вопросы',
        'is_active': True,
        'items': [
            {
                'question': 'Как связаться с оператором?',
                'answer': 'Нажмите кнопку «Начать диалог».',
                'keywords': 'оператор, поддержка',
                'is_published': False,
            },
            {
                'question': 'В какое время работает поддержка?',
                'answer': 'В рабочие часы.',
                'keywords': 'время, график',
                'is_published': False,
            },
        ],
    },
    {
        'category': 'Технические вопросы',
        'is_active': True,
        'items': [
            {
                'question': 'Бот не отвечает, что делать?',
                'answer': 'Напишите оператору.',
                'keywords': 'бот, ошибка',
                'is_published': False,
            },
        ],
    },
]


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


@override_settings(
    VK_CALLBACK_SECRET='test-secret',
    VK_CONFIRMATION_TOKEN='confirm-me',
)
class VKCallbackRatingPayloadTests(TestCase):
    """Обработка payload кнопки оценки (задача 21).

    Payload кнопки приходит строкой JSON в object.message.payload.
    Оценка записывается в сервисе, текст кнопки в тикет не попадает.
    """

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.patcher = patch('support.services.ticket_rating.VKBotService')
        cls.patcher.start()
        cls.addClassCleanup(cls.patcher.stop)

    def setUp(self):
        self.vk_id = 12345
        self.client_obj = Client.objects.create(
            vk_id=self.vk_id, nickname='Гость #3039'
        )
        self.ticket = Ticket.objects.create(
            client=self.client_obj,
            status=Ticket.Status.CLOSED,
        )

    def _post_rating(self, value, vk_id=None, payload=None, ticket_id=None):
        return self.client.post(
            URL,
            data=json.dumps(
                {
                    'type': 'message_new',
                    'secret': 'test-secret',
                    'event_id': f'evt-rating-{value}',
                    'object': {
                        'message': {
                            'from_id': vk_id if vk_id is not None else self.vk_id,
                            'text': str(value),
                            'payload': (
                                payload
                                if payload is not None
                                else json.dumps(
                                    {
                                        'action': 'ticket_rating',
                                        'value': value,
                                        'ticket_id': (
                                            self.ticket.pk
                                            if ticket_id is None
                                            else ticket_id
                                        ),
                                    }
                                )
                            ),
                        },
                    },
                }
            ),
            content_type='application/json',
        )

    def _post_plain(self, text):
        return self.client.post(
            URL,
            data=json.dumps(
                {
                    'type': 'message_new',
                    'secret': 'test-secret',
                    'event_id': f'evt-plain-{text}',
                    'object': {
                        'message': {'from_id': self.vk_id, 'text': text},
                    },
                }
            ),
            content_type='application/json',
        )

    def test_rating_payload_updates_ticket_without_message(self):
        r = self._post_rating(5)
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.content.decode(), 'ok')

        self.ticket.refresh_from_db()
        self.assertEqual(self.ticket.rating, 5)
        self.assertEqual(Message.objects.count(), 0)

    def test_rating_payload_repeated_press_does_not_overwrite(self):
        self._post_rating(4)
        self._post_rating(5)

        self.ticket.refresh_from_db()
        self.assertEqual(self.ticket.rating, 4)

    def test_rating_payload_with_wrong_ticket_id_ignored(self):
        """Нажатие с чужим/несуществующим ticket_id ничего не записывает."""
        r = self._post_rating(5, ticket_id=99999)
        self.assertEqual(r.status_code, 200)

        self.ticket.refresh_from_db()
        self.assertIsNone(self.ticket.rating)
        self.assertEqual(Message.objects.count(), 0)

    def test_rating_payload_from_unknown_client_creates_nothing(self):
        r = self._post_rating(5, vk_id=999)
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.content.decode(), 'ok')

        self.assertEqual(Client.objects.count(), 1)
        self.assertEqual(Message.objects.count(), 0)
        self.ticket.refresh_from_db()
        self.assertIsNone(self.ticket.rating)

    def test_rating_payload_with_open_ticket_is_ignored(self):
        self.ticket.status = Ticket.Status.OPEN
        self.ticket.save()

        r = self._post_rating(3)
        self.assertEqual(r.status_code, 200)

        self.ticket.refresh_from_db()
        self.assertIsNone(self.ticket.rating)
        self.assertEqual(Message.objects.count(), 0)

    def test_plain_text_without_payload_saved_as_message(self):
        """Текст «5» без payload кнопки — обычное сообщение клиента."""
        r = self._post_plain('5')
        self.assertEqual(r.status_code, 200)

        message = Message.objects.get()
        self.assertEqual(message.text, '5')
        self.assertFalse(message.is_from_operator)
        self.ticket.refresh_from_db()
        self.assertIsNone(self.ticket.rating)

    def test_foreign_action_payload_saved_as_message(self):
        """Payload чужого действия пока сохраняется как обычное сообщение."""
        r = self._post_rating(
            1,
            payload=json.dumps({'action': 'start_dialog'}),
        )
        self.assertEqual(r.status_code, 200)

        self.assertEqual(Message.objects.count(), 1)
        self.ticket.refresh_from_db()
        self.assertIsNone(self.ticket.rating)

    def test_malformed_payload_saved_as_message(self):
        """Некорректный payload кнопки не ломает обработку сообщения."""
        r = self._post_rating(1, payload='not-json')
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.content.decode(), 'ok')

        self.assertEqual(Message.objects.count(), 1)
        self.ticket.refresh_from_db()
        self.assertIsNone(self.ticket.rating)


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


class FAQModelsTests(TestCase):
    """Проверки моделей FAQ."""

    def test_defaults_and_relations(self):
        """Новая категория активна, вопрос скрыт, счётчики нулевые."""
        category = FAQCategory.objects.create(name='Общие вопросы')
        item = FAQItem.objects.create(
            category=category,
            question='Как задать вопрос?',
            answer='Напишите в чат.',
        )

        self.assertTrue(category.is_active)
        self.assertFalse(item.is_published)
        self.assertEqual(item.shown_count, 0)
        self.assertEqual(item.helpful_count, 0)
        self.assertEqual(item.not_helpful_count, 0)
        self.assertIn(item, category.items.all())


class LoadFaqCommandTests(TestCase):
    """Проверки команды load_faq."""

    def setUp(self):
        self.temp_dir = TemporaryDirectory()
        self.addCleanup(self.temp_dir.cleanup)

    def _write_faq(self, payload=None):
        path = Path(self.temp_dir.name) / 'faq.json'
        path.write_text(
            json.dumps(
                SAMPLE_FAQ if payload is None else payload,
                ensure_ascii=False,
            ),
            encoding='utf-8',
        )
        return str(path)

    def test_load_creates_categories_and_items(self):
        """load_faq загружает категории и вопросы из JSON."""
        out = StringIO()
        call_command('load_faq', self._write_faq(), stdout=out)

        self.assertEqual(FAQCategory.objects.count(), 2)
        self.assertEqual(FAQItem.objects.count(), 3)
        self.assertIn('категорий: 2', out.getvalue())
        self.assertIn('вопросов: 3', out.getvalue())

    def test_repeated_load_does_not_create_duplicates(self):
        """Повторный запуск не создаёт дубли категорий и вопросов."""
        path = self._write_faq()
        call_command('load_faq', path, stdout=StringIO())
        categories_count = FAQCategory.objects.count()
        items_count = FAQItem.objects.count()

        call_command('load_faq', path, stdout=StringIO())

        self.assertEqual(FAQCategory.objects.count(), categories_count)
        self.assertEqual(FAQItem.objects.count(), items_count)

    def test_repeated_load_updates_fields_and_keeps_counters(self):
        """Повторный запуск обновляет поля из файла и сохраняет счётчики."""
        first = [
            {
                'category': 'Общие вопросы',
                'is_active': False,
                'items': [
                    {
                        'question': 'Как связаться с оператором?',
                        'answer': 'Старый ответ',
                        'keywords': 'старые слова',
                        'is_published': False,
                    }
                ],
            }
        ]
        second = [
            {
                'category': 'Общие вопросы',
                'is_active': True,
                'items': [
                    {
                        'question': 'Как связаться с оператором?',
                        'answer': 'Новый ответ',
                        'keywords': 'новые слова',
                        'is_published': True,
                    }
                ],
            }
        ]
        call_command('load_faq', self._write_faq(first), stdout=StringIO())
        item = FAQItem.objects.get()
        FAQItem.objects.filter(pk=item.pk).update(shown_count=5)

        call_command('load_faq', self._write_faq(second), stdout=StringIO())

        item.refresh_from_db()
        category = item.category
        category.refresh_from_db()
        self.assertEqual(item.answer, 'Новый ответ')
        self.assertEqual(item.keywords, 'новые слова')
        self.assertTrue(item.is_published)
        self.assertEqual(item.shown_count, 5)
        self.assertTrue(category.is_active)

    def test_clear_removes_only_placeholders(self):
        """--clear удаляет только категории и вопросы с меткой заглушки."""
        real_category = FAQCategory.objects.create(name='Реальная категория')
        real_item = FAQItem.objects.create(
            category=real_category,
            question='Реальный вопрос',
            answer='Ответ',
        )
        placeholder_category = FAQCategory.objects.create(
            name=f'{PLACEHOLDER_PREFIX} Категория'
        )
        placeholder_item = FAQItem.objects.create(
            category=placeholder_category,
            question=f'{PLACEHOLDER_PREFIX} Вопрос',
            answer='Ответ',
        )
        nested_placeholder = FAQItem.objects.create(
            category=real_category,
            question=f'{PLACEHOLDER_PREFIX} Вопрос в реальной категории',
            answer='Ответ',
        )

        call_command('load_faq', '--clear', stdout=StringIO())

        self.assertFalse(
            FAQCategory.objects.filter(pk=placeholder_category.pk).exists()
        )
        self.assertFalse(FAQItem.objects.filter(pk=placeholder_item.pk).exists())
        self.assertFalse(FAQItem.objects.filter(pk=nested_placeholder.pk).exists())
        self.assertTrue(FAQCategory.objects.filter(pk=real_category.pk).exists())
        self.assertTrue(FAQItem.objects.filter(pk=real_item.pk).exists())


class TicketCloseRatingKeyboardTests(TestCase):
    """Отправка клавиатуры оценки при переходе тикета в CLOSED (задача 21)."""

    def setUp(self):
        self.client_obj = Client.objects.create(vk_id=777, nickname='Гость #777')
        self.ticket = Ticket.objects.create(client=self.client_obj)

    def test_closing_ticket_sends_rating_keyboard(self):
        """Закрыли тикет — клиенту отправлена клавиатура оценки."""
        with patch('support.services.ticket_rating.VKBotService') as mock_service:
            self.ticket.status = Ticket.Status.CLOSED
            self.ticket.save()

        mock_service.return_value.send_vk_message.assert_called_once_with(
            777,
            RATING_REQUEST_TEXT,
            keyboard=get_rating_keyboard(self.ticket.pk),
        )

    def test_saving_open_ticket_does_not_send(self):
        """Сохранение открытого тикета без смены статуса ничего не шлёт."""
        with patch('support.services.ticket_rating.VKBotService') as mock_service:
            self.ticket.save()

        mock_service.return_value.send_vk_message.assert_not_called()

    def test_resaving_closed_ticket_does_not_send_again(self):
        """Повторное сохранение уже закрытого тикета не шлёт клавиатуру."""
        with patch('support.services.ticket_rating.VKBotService'):
            self.ticket.status = Ticket.Status.CLOSED
            self.ticket.save()

        with patch('support.services.ticket_rating.VKBotService') as mock_service:
            self.ticket.save()

        mock_service.return_value.send_vk_message.assert_not_called()

    def test_closing_with_rating_already_set_does_not_send(self):
        """Если оценка проставлена вместе с закрытием — клавиатура не шлётся."""
        with patch('support.services.ticket_rating.VKBotService') as mock_service:
            self.ticket.status = Ticket.Status.CLOSED
            self.ticket.rating = 5
            self.ticket.save()

        mock_service.return_value.send_vk_message.assert_not_called()
