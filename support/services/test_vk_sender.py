from unittest.mock import patch

from django.test import SimpleTestCase
from vk_api.exceptions import ApiError

from support.services.vk_sender import VKBotService


class VKBotServiceTest(SimpleTestCase):

    @patch("support.services.vk_sender.vk_api.VkApi")
    def test_send_message(self, mock_vk_api):
        service = VKBotService()

        result = service.send_vk_message(123, "Привет!")

        self.assertTrue(result)
        service.api.messages.send.assert_called_once()

    @patch("support.services.vk_sender.vk_api.VkApi")
    def test_send_message_with_keyboard(self, mock_vk_api):
        service = VKBotService()
        keyboard = '{"buttons": []}'

        result = service.send_vk_message(
            123, "Выберите действие", keyboard
        )

        self.assertTrue(result)

        params = service.api.messages.send.call_args.kwargs
        self.assertEqual(params["keyboard"], keyboard)

    @patch("support.services.vk_sender.vk_api.VkApi")
    def test_send_message_error(self, mock_vk_api):
        service = VKBotService()

        service.api.messages.send.side_effect = ApiError(
            vk=None,
            method="messages.send",
            values={},
            raw=False,
            error={"error_code": 901, "error_msg": "Access denied"},
        )

        with self.assertLogs(
            "support.services.vk_sender", level="ERROR"
        ):
            result = service.send_vk_message(123, "Привет!")

        self.assertFalse(result)
