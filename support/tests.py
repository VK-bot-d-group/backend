from http import HTTPStatus
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from support.models import Client, Message, Ticket

User = get_user_model()
CHANGE_TICKET_URL = 'admin:support_ticket_change'
PATH_SEND_VK_MESSAGE = 'support.services.vk_sender.VKBotService.send_vk_message'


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
        cls.vk_client = Client.objects.create(vk_id=987654321, nickname='testclient')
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
