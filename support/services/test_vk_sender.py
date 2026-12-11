from unittest.mock import MagicMock, patch

from django.test import SimpleTestCase, override_settings
from requests import Response
from requests.exceptions import ConnectionError
from vk_api.exceptions import ApiError, ApiHttpError

from support.services.vk_sender import VKBotService, _get_cached_vk_api


class VKBotServiceTest(SimpleTestCase):
    def setUp(self):
        self.mock_api = MagicMock()
        self.service = VKBotService(api=self.mock_api)

    @patch('support.services.vk_sender.get_random_id', return_value=42)
    def test_send_message(self, mock_random_id):
        self.assertTrue(self.service.send_vk_message(123, 'Hello!'))
        self.mock_api.messages.send.assert_called_once_with(
            user_id=123, message='Hello!', random_id=42
        )
        mock_random_id.assert_called_once_with()

    @patch('support.services.vk_sender.get_random_id', return_value=42)
    def test_send_message_with_keyboard(self, mock_random_id):
        keyboard = '{"buttons": []}'

        self.assertTrue(self.service.send_vk_message(123, 'Choose', keyboard))
        self.mock_api.messages.send.assert_called_once_with(
            user_id=123, message='Choose', random_id=42, keyboard=keyboard
        )
        mock_random_id.assert_called_once_with()

    def test_api_error(self):
        error = ApiError(
            vk=None,
            method='messages.send',
            values={'user_id': 123, 'message': 'Private message'},
            raw=False,
            error={'error_code': 901, 'error_msg': 'Private message'},
        )
        self.assert_send_error(error, 'VK API error: code=901')

    def test_http_error(self):
        response = Response()
        response.status_code = 503
        error = ApiHttpError(None, 'messages.send', {}, False, response)
        self.assert_send_error(error, 'VK API HTTP error: status=503')

    def test_network_error(self):
        error = ConnectionError('Request with a private token')
        self.assert_send_error(error, 'VK API request failed: ConnectionError')

    def assert_send_error(self, error, expected_log):
        self.mock_api.messages.send.side_effect = error

        with self.assertLogs('support.services.vk_sender', level='ERROR') as logs:
            self.assertFalse(self.service.send_vk_message(123, 'Private message'))

        self.assertEqual(
            [record.getMessage() for record in logs.records], [expected_log]
        )
        self.assertIsNone(logs.records[0].exc_info)
        self.mock_api.messages.send.assert_called_once()

    @override_settings(VK_GROUP_TOKEN='')
    @patch('support.services.vk_sender.vk_api.VkApi')
    def test_injected_client_with_empty_token(self, mock_vk_api):
        self.mock_api.__bool__.return_value = False

        with self.assertNoLogs('support.services.vk_sender', level='WARNING'):
            service = VKBotService(api=self.mock_api)
            self.assertTrue(service.send_vk_message(123, 'Hello!'))

        self.assertIs(service.api, self.mock_api)
        self.mock_api.messages.send.assert_called_once()
        mock_vk_api.assert_not_called()


class DefaultVKApiTest(SimpleTestCase):
    def setUp(self):
        _get_cached_vk_api.cache_clear()
        self.addCleanup(_get_cached_vk_api.cache_clear)
        vk_api_patcher = patch('support.services.vk_sender.vk_api.VkApi')
        self.mock_vk_api = vk_api_patcher.start()
        self.addCleanup(vk_api_patcher.stop)

    @override_settings(VK_GROUP_TOKEN='')
    @patch('support.services.vk_sender.get_random_id')
    def test_missing_token(self, mock_random_id):
        with self.assertLogs('support.services.vk_sender', level='WARNING') as logs:
            service = VKBotService()
            self.assertFalse(service.send_vk_message(123, 'Hello!'))

        self.assertEqual(
            [record.getMessage() for record in logs.records],
            ['VK_GROUP_TOKEN is not set.'],
        )
        self.mock_vk_api.assert_not_called()
        mock_random_id.assert_not_called()
        self.assertEqual(_get_cached_vk_api.cache_info().currsize, 0)
        with override_settings(VK_GROUP_TOKEN='test-token'):
            self.assertIs(
                VKBotService().api,
                self.mock_vk_api.return_value.get_api.return_value,
            )
        self.mock_vk_api.assert_called_once_with(token='test-token')

    @override_settings(VK_GROUP_TOKEN='test-token')
    def test_default_client_is_cached(self):
        first = VKBotService()
        second = VKBotService()

        self.assertIsNot(first, second)
        self.assertIs(first.api, second.api)
        self.assertIs(first.api, self.mock_vk_api.return_value.get_api.return_value)
        self.mock_vk_api.assert_called_once_with(token='test-token')
        self.mock_vk_api.return_value.get_api.assert_called_once_with()
