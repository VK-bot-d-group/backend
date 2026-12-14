import hashlib
import hmac
from functools import lru_cache

from django.conf import settings

# 6 hex-символов = 24 бита ≈ 16.7 млн комбинаций.
# При 4 символах (65k) коллизии на реальной аудитории становятся заметны.
_NICKNAME_HEX_LEN = 6


@lru_cache(maxsize=4096)
def make_guest_nickname(
    vk_id: int | str,
    secret_key: str | bytes | None = None,
) -> str:
    """
    Генерирует детерминированный анонимный псевдоним вида 'Гость #9B3E7A'.

    Один и тот же ``vk_id`` при одном и том же ключе всегда даёт один
    и тот же код. По коду нельзя восстановить ни ``vk_id``, ни ключ —
    это свойство HMAC-SHA256.

    Ключ берётся из ``settings.NICKNAME_HMAC_KEY`` (задаётся через .env),
    его наличие проверяется при старте приложения в ``SupportConfig.ready``.
    Параметр ``secret_key`` нужен только для тестов; в проде его не передают.

    :param vk_id: идентификатор пользователя ВК (int или str)
    :param secret_key: переопределение ключа (только для тестов)
    :return: строка вида ``'Гость #A1B2C3'``
    :raises ValueError: если ``vk_id`` пуст или ``None``
    """
    if secret_key is None:
        secret_key = settings.NICKNAME_HMAC_KEY

    if vk_id is None:
        raise ValueError('vk_id не должен быть None')

    vk_id_str = str(vk_id).strip()
    if not vk_id_str:
        raise ValueError('vk_id не должен быть пустым')

    if isinstance(secret_key, str):
        key_bytes = secret_key.encode('utf-8')
    else:
        key_bytes = secret_key

    msg_bytes = vk_id_str.encode('utf-8')

    digest = hmac.new(key_bytes, msg_bytes, hashlib.sha256).hexdigest()
    code = digest[:_NICKNAME_HEX_LEN].upper()

    return f'Гость #{code}'
