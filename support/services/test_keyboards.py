import json

from django.test import SimpleTestCase
from vk_api.keyboard import VkKeyboardColor

from .buttons import (
    BUTTONS,
    FINISH_DIALOG,
    HIDE_PROFILE,
    INTRODUCE,
    START_DIALOG,
    Button,
    get_button,
    make_rating_buttons,
)
from .keyboards import (
    get_active_ticket_keyboard,
    get_main_keyboard,
    get_rating_keyboard,
)


def _parse(keyboard_json: str) -> dict:
    return json.loads(keyboard_json)


def _payload_of(button: dict) -> dict:
    return json.loads(button['action']['payload'])


class MainKeyboardTests(SimpleTestCase):
    """Тесты клавиатуры главного меню."""

    def test_anonymous_keyboard_has_buttons_payloads_and_colors(self):
        """У кнопок заданы стабильные payload, текст и цвет."""
        data = _parse(get_main_keyboard(is_anonymous=True))
        rows = data['buttons']

        self.assertEqual(len(rows), 2)

        start = rows[0][0]
        self.assertEqual(start['action']['label'], START_DIALOG.label)
        self.assertEqual(_payload_of(start), START_DIALOG.payload)
        self.assertEqual(start['color'], START_DIALOG.color.value)

        introduce = rows[1][0]
        self.assertEqual(introduce['action']['label'], INTRODUCE.label)
        self.assertEqual(_payload_of(introduce), INTRODUCE.payload)
        self.assertEqual(introduce['color'], INTRODUCE.color.value)

    def test_authenticated_keyboard_uses_hide_profile(self):
        """Для неанонимного клиента вместо «Представиться» — «Скрыть профиль»."""
        data = _parse(get_main_keyboard(is_anonymous=False))
        rows = data['buttons']

        self.assertEqual(len(rows), 2)
        self.assertEqual(len(rows[0]), 1)
        self.assertEqual(rows[0][0]['action']['label'], START_DIALOG.label)
        self.assertEqual(_payload_of(rows[0][0]), START_DIALOG.payload)

        hide = rows[1][0]
        self.assertEqual(hide['action']['label'], HIDE_PROFILE.label)
        self.assertEqual(_payload_of(hide), HIDE_PROFILE.payload)
        self.assertEqual(hide['color'], HIDE_PROFILE.color.value)


class ActiveTicketKeyboardTests(SimpleTestCase):
    """Тесты клавиатуры активного обращения."""

    def test_single_negative_button_with_payload(self):
        """Одна красная кнопка «Завершить диалог» со стабильным payload."""
        data = _parse(get_active_ticket_keyboard())
        rows = data['buttons']

        self.assertEqual(len(rows), 1)
        self.assertEqual(len(rows[0]), 1)

        btn = rows[0][0]
        self.assertEqual(btn['action']['label'], FINISH_DIALOG.label)
        self.assertEqual(_payload_of(btn), FINISH_DIALOG.payload)
        self.assertEqual(btn['color'], FINISH_DIALOG.color.value)


class RatingKeyboardTests(SimpleTestCase):
    """Тесты клавиатуры оценки обращения (задача 21)."""

    TICKET_ID = 42

    def test_five_buttons_one_per_line_with_payloads(self):
        """Пять кнопок «1»–«5», по одной в строке, с payload и цветом."""
        expected = make_rating_buttons(self.TICKET_ID)

        data = _parse(get_rating_keyboard(self.TICKET_ID))
        rows = data['buttons']

        self.assertEqual(len(rows), len(expected))
        for row, button in zip(rows, expected):
            self.assertEqual(len(row), 1)
            self.assertEqual(row[0]['action']['label'], button.label)
            self.assertEqual(_payload_of(row[0]), button.payload)
            self.assertEqual(row[0]['color'], button.color.value)

    def test_payload_contains_action_value_and_ticket_id(self):
        """Payload каждой кнопки: действие, значение оценки и ticket_id."""
        for button in make_rating_buttons(self.TICKET_ID):
            self.assertEqual(
                button.payload,
                {
                    'action': 'ticket_rating',
                    'value': button.payload['value'],
                    'ticket_id': self.TICKET_ID,
                },
            )


class ButtonConstantsTests(SimpleTestCase):
    """Тесты констант кнопок."""

    def test_button_constants_have_expected_fields(self):
        """Каждая константа содержит label, color и payload."""
        self.assertEqual(START_DIALOG.label, 'Начать диалог')
        self.assertEqual(START_DIALOG.color, VkKeyboardColor.PRIMARY)
        self.assertEqual(START_DIALOG.payload, {'action': 'start_dialog'})

        self.assertEqual(FINISH_DIALOG.label, 'Завершить диалог')
        self.assertEqual(FINISH_DIALOG.color, VkKeyboardColor.NEGATIVE)
        self.assertEqual(FINISH_DIALOG.payload, {'action': 'finish_dialog'})


class ButtonDictionaryTests(SimpleTestCase):
    """Тесты словаря атрибутов кнопок."""

    def test_buttons_dict_contains_all_expected_actions(self):
        """В словаре описаны все ожидаемые действия кнопок."""
        self.assertEqual(
            set(BUTTONS),
            {'start_dialog', 'introduce', 'hide_profile', 'finish_dialog'},
        )

    def test_button_attributes_have_required_fields(self):
        """Каждая запись словаря содержит label, color и payload."""
        for button in BUTTONS.values():
            self.assertIsInstance(button, Button)
            self.assertTrue(hasattr(button, 'label'))
            self.assertTrue(hasattr(button, 'color'))
            self.assertTrue(hasattr(button, 'payload'))

    def test_get_button_returns_button_from_dict(self):
        """get_button строит Button из записи словаря по ключу действия."""
        button = get_button('start_dialog')
        self.assertIsInstance(button, Button)
        self.assertEqual(button.label, 'Начать диалог')
        self.assertEqual(button.color, VkKeyboardColor.PRIMARY)
        self.assertEqual(button.payload, {'action': 'start_dialog'})

    def test_get_button_unknown_action_raises_key_error(self):
        """Запрос неизвестного действия вызывает KeyError."""
        with self.assertRaises(KeyError):
            get_button('unknown_action')
