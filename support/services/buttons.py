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


# Словарь атрибутов кнопок.
# Ключ — стабильный идентификатор действия, значение — набор атрибутов кнопки:
# label, color, payload. Единый источник правды для всех кнопок клавиатур.
BUTTONS: dict[str, dict] = {
    # Кнопки главного меню
    'start_dialog': {
        'label': 'Начать диалог',
        'color': VkKeyboardColor.PRIMARY,
        'payload': {'action': 'start_dialog'},
    },
    'introduce': {
        'label': 'Представиться',
        'color': VkKeyboardColor.SECONDARY,
        'payload': {'action': 'introduce'},
    },
    'hide_profile': {
        'label': 'Скрыть профиль',
        'color': VkKeyboardColor.SECONDARY,
        'payload': {'action': 'hide_profile'},
    },
    # Кнопки активного обращения
    'finish_dialog': {
        'label': 'Завершить диалог',
        'color': VkKeyboardColor.NEGATIVE,
        'payload': {'action': 'finish_dialog'},
    },
}


def get_button(action: str) -> Button:
    """Возвращает описание кнопки по идентификатору действия из словаря BUTTONS."""
    try:
        attrs = BUTTONS[action]
    except KeyError:
        raise KeyError(
            f'Кнопка с действием {action!r} не описана в словаре BUTTONS'
        ) from None
    return Button(
        label=attrs['label'],
        color=attrs['color'],
        payload=attrs['payload'],
    )


# Готовые константы для удобства импорта в клавиатурах и тестах.
# Собираются из словаря BUTTONS, чтобы атрибуты описывались только в одном месте.
START_DIALOG = get_button('start_dialog')
INTRODUCE = get_button('introduce')
HIDE_PROFILE = get_button('hide_profile')
FINISH_DIALOG = get_button('finish_dialog')

__all__ = [
    'Button',
    'BUTTONS',
    'get_button',
    'START_DIALOG',
    'INTRODUCE',
    'HIDE_PROFILE',
    'FINISH_DIALOG',
]
