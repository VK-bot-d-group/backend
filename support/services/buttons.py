from dataclasses import dataclass

from vk_api.keyboard import VkKeyboardColor


@dataclass(frozen=True)
class Button:
    """Описание одной кнопки клавиатуры.

    label — текст для пользователя.
    color — цвет кнопки в интерфейсе VK.
    payload — стабильный идентификатор действия (словарь, сереализуется в JSON).
    """

    label: str
    color: VkKeyboardColor
    payload: dict


# Ключи действий (используются в payload и как ключи словаря BUTTONS).
START_DIALOG_KEY = 'start_dialog'
INTRODUCE_KEY = 'introduce'
HIDE_PROFILE_KEY = 'hide_profile'
FINISH_DIALOG_KEY = 'finish_dialog'
TICKET_RATING_KEY = 'ticket_rating'

# Метки кнопок (текст для пользователя).
START_DIALOG_LABEL = 'Начать диалог'
INTRODUCE_LABEL = 'Представиться'
HIDE_PROFILE_LABEL = 'Скрыть профиль'
FINISH_DIALOG_LABEL = 'Завершить диалог'


def make_button(
    key: str,
    label: str,
    color: VkKeyboardColor,
    **extra,
) -> Button:
    """Создаёт кнопку с payload, построенным на основе ключа действия."""
    return Button(
        label=label,
        color=color,
        payload={'action': key, **extra},
    )


# Единый источник правды для всех кнопок клавиатур.
# Ключ — стабильный идентификатор действия, значение — готовый объект Button.
BUTTONS: dict[str, Button] = {
    # Кнопки главного меню
    START_DIALOG_KEY: make_button(
        START_DIALOG_KEY,
        START_DIALOG_LABEL,
        VkKeyboardColor.PRIMARY,
    ),
    INTRODUCE_KEY: make_button(
        INTRODUCE_KEY,
        INTRODUCE_LABEL,
        VkKeyboardColor.SECONDARY,
    ),
    HIDE_PROFILE_KEY: make_button(
        HIDE_PROFILE_KEY,
        HIDE_PROFILE_LABEL,
        VkKeyboardColor.SECONDARY,
    ),
    # Кнопки активного обращения
    FINISH_DIALOG_KEY: make_button(
        FINISH_DIALOG_KEY,
        FINISH_DIALOG_LABEL,
        VkKeyboardColor.NEGATIVE,
    ),
}

# Значения оценки (задача 21): действие у всех кнопок одно — ticket_rating,
# различаются value; ticket_id подставляется при создании клавиатуры.
RATING_VALUES: tuple[int, ...] = (1, 2, 3, 4, 5)


def make_rating_buttons(ticket_id: int) -> list[Button]:
    """Создаёт кнопки оценки 1–5 для конкретного обращения.

    ticket_id включается в payload, чтобы нажатие кнопки оценивало именно
    то обращение, при закрытии которого отправлена клавиатура.
    """
    return [
        make_button(
            TICKET_RATING_KEY,
            str(value),
            VkKeyboardColor.PRIMARY,
            value=value,
            ticket_id=ticket_id,
        )
        for value in RATING_VALUES
    ]


def get_button(action: str) -> Button:
    """Возвращает описание кнопки по идентификатору действия из словаря BUTTONS."""
    try:
        return BUTTONS[action]
    except KeyError:
        raise KeyError(
            f'Кнопка с действием {action!r} не описана в словаре BUTTONS'
        ) from None


# Готовые константы для удобства импорта в клавиатурах и тестах.
# Собираются из словаря BUTTONS, чтобы атрибуты описывались только в одном месте.
START_DIALOG = get_button(START_DIALOG_KEY)
INTRODUCE = get_button(INTRODUCE_KEY)
HIDE_PROFILE = get_button(HIDE_PROFILE_KEY)
FINISH_DIALOG = get_button(FINISH_DIALOG_KEY)

__all__ = [
    'Button',
    'BUTTONS',
    'get_button',
    'make_rating_buttons',
    'RATING_VALUES',
    'START_DIALOG',
    'INTRODUCE',
    'HIDE_PROFILE',
    'FINISH_DIALOG',
    'START_DIALOG_KEY',
    'INTRODUCE_KEY',
    'HIDE_PROFILE_KEY',
    'FINISH_DIALOG_KEY',
    'TICKET_RATING_KEY',
    'START_DIALOG_LABEL',
    'INTRODUCE_LABEL',
    'HIDE_PROFILE_LABEL',
    'FINISH_DIALOG_LABEL',
]
