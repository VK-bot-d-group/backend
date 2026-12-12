import hashlib
import hmac

from django.conf import settings


def make_guest_nickname(
    vk_id: int | str,
    secret_key: str | bytes | None = None,
) -> str:
    """
    Генерирует анонимный псевдоним вида 'Гость #9B3E'.

    Один и тот же vk_id при одном и том же SECRET_KEY всегда даёт
    один и тот же код. Расшифровать обратно (получить vk_id или ключ)
    по коду нельзя.
    """
    # В проде ключ берём из настроек, в тестах можно передать свой.
    if secret_key is None:
        secret_key = settings.SECRET_KEY

    if not secret_key:
        raise ValueError('SECRET_KEY не задан, нельзя сгенерировать псевдоним')

    if vk_id is None:
        raise ValueError('vk_id не должен быть None')

    vk_id_str = str(vk_id).strip()
    if not vk_id_str:
        raise ValueError('vk_id не должен быть пустым')

    # Ключ может прийти как str — тогда кодируем в байты.
    if isinstance(secret_key, str):
        key_bytes = secret_key.encode('utf-8')
    else:
        key_bytes = secret_key

    msg_bytes = vk_id_str.encode('utf-8')

    digest = hmac.new(key_bytes, msg_bytes, hashlib.sha256).hexdigest()
    code = digest[:4].upper()

    return f'Гость #{code}'
