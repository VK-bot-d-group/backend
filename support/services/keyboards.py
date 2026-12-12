from vk_api.keyboard import VkKeyboard, VkKeyboardColor


def get_main_keyboard(is_anonymous: bool = True) -> str:
    """Возвращает клавиатуру главного меню.

    Если клиент анонимен, показываются кнопки «Начать диалог» и
    «Представиться». Если клиент уже представился — вместо «Представиться»
    отображается кнопка «Скрыть профиль».
    """
    keyboard = VkKeyboard(one_time=False)

    keyboard.add_button("Начать диалог", color=VkKeyboardColor.PRIMARY)
    keyboard.add_line()

    if is_anonymous:
        keyboard.add_button("Представиться", color=VkKeyboardColor.SECONDARY)
    else:
        keyboard.add_button("Скрыть профиль", color=VkKeyboardColor.SECONDARY)

    return keyboard.get_keyboard()


def get_active_ticket_keyboard() -> str:
    """Возвращает клавиатуру для активного обращения.

    Содержит одну кнопку «Завершить диалог» красного цвета (NEGATIVE).
    """
    keyboard = VkKeyboard(one_time=False)
    keyboard.add_button("Завершить диалог", color=VkKeyboardColor.NEGATIVE)
    return keyboard.get_keyboard()
