from vk_api.keyboard import VkKeyboard

from support.services.buttons import (
    FINISH_DIALOG,
    HIDE_PROFILE,
    INTRODUCE,
    START_DIALOG,
    Button,
    make_rating_buttons,
)


def _add_button(keyboard: VkKeyboard, button: Button) -> None:
    """Добавляет кнопку на клавиатуру по описанию из констант."""
    keyboard.add_button(
        button.label,
        color=button.color,
        payload=button.payload,
    )


def get_main_keyboard(is_anonymous: bool = True) -> str:
    """Возвращает клавиатуру главного меню.

    Если клиент анонимен, показываются кнопки «Начать диалог» и
    «Представиться». Если клиент уже представился — вместо «Представиться»
    отображается кнопка «Скрыть профиль».
    """
    keyboard = VkKeyboard(one_time=False)

    _add_button(keyboard, START_DIALOG)
    keyboard.add_line()

    if is_anonymous:
        _add_button(keyboard, INTRODUCE)
    else:
        _add_button(keyboard, HIDE_PROFILE)

    return keyboard.get_keyboard()


def get_active_ticket_keyboard() -> str:
    """Возвращает клавиатуру для активного обращения.

    Содержит одну кнопку «Завершить диалог» красного цвета (NEGATIVE).
    """
    keyboard = VkKeyboard(one_time=False)
    _add_button(keyboard, FINISH_DIALOG)
    return keyboard.get_keyboard()


def get_rating_keyboard(ticket_id: int) -> str:
    """Возвращает клавиатуру оценки обращения (задача 21).

    Пять кнопок «1»–«5», каждая в отдельной строке.
    Payload кнопки: {'action': 'ticket_rating', 'value': N, 'ticket_id': <id>}.
    """
    keyboard = VkKeyboard(one_time=False)

    for index, button in enumerate(make_rating_buttons(ticket_id)):
        if index:
            keyboard.add_line()
        _add_button(keyboard, button)

    return keyboard.get_keyboard()
