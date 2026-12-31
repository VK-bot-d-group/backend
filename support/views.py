"""Входящий вебхук VK Callback API (#15).

Анонимный приём сообщений:
* проверяем secret;
* отвечаем на confirmation;
* на message_new создаём Client/Ticket/Message;
* на payload кнопки оценки передаём обработку в сервис ticket_rating (#21);
* защищаемся от дублей по Message.vk_event_id (unique);
* игнорируем fwd_messages / reply_message / attachments.
"""

import hmac
import json
import logging

from django.conf import settings
from django.db import IntegrityError, transaction
from django.http import HttpResponse
from django.views.decorators.csrf import csrf_exempt

from .models import Client, Message, Ticket
from .services.buttons import TICKET_RATING_KEY
from .services.ticket_rating import handle_rating

logger = logging.getLogger(__name__)

TEXT_CONTENT_TYPE = 'text/plain; charset=utf-8'


def _reply(body, status=200):
    """Вернуть plain-text ответ VK с указанным HTTP-статусом."""
    return HttpResponse(body, status=status, content_type=TEXT_CONTENT_TYPE)


@csrf_exempt
def vk_callback(request):
    """Точка входа VK Callback API.

    Обрабатывает только POST с JSON-телом. Проверяет секретный ключ
    (если он настроен), отвечает на ``confirmation`` токеном из настроек
    и передаёт ``message_new`` в :func:`_handle_message_new`. На все
    остальные типы событий возвращает ``ok``, чтобы VK не ретраил запрос.
    """
    if request.method != 'POST':
        return _reply('method not allowed', status=405)

    try:
        payload = json.loads(request.body)
    except (json.JSONDecodeError, UnicodeDecodeError):
        return _reply('bad request', status=400)

    if not isinstance(payload, dict):
        return _reply('bad request', status=400)

    expected_secret = getattr(settings, 'VK_CALLBACK_SECRET', '') or ''
    if expected_secret:
        incoming = str(payload.get('secret', ''))
        if not hmac.compare_digest(incoming, expected_secret):
            logger.warning('VK callback: bad secret, type=%s', payload.get('type'))
            return _reply('forbidden', status=403)

    event_type = payload.get('type')

    if event_type == 'confirmation':
        return _reply(getattr(settings, 'VK_CONFIRMATION_TOKEN', ''))

    if event_type == 'message_new':
        return _handle_message_new(payload)

    return _reply('ok')


def _parse_button_payload(raw_payload):
    """Распаковать payload кнопки (строка JSON в событии VK) в словарь."""
    if isinstance(raw_payload, str):
        try:
            raw_payload = json.loads(raw_payload)
        except json.JSONDecodeError:
            return None
    if isinstance(raw_payload, dict):
        return raw_payload
    return None


def _handle_message_new(payload):
    """Обработать событие ``message_new`` от VK.

    Создаёт (или находит) клиента по ``from_id``, находит открытый тикет
    или открывает новый, сохраняет сообщение с текстом. Дубликаты
    отсекаются по ``Message.vk_event_id``. Метаданные пересланных
    сообщений и вложения намеренно игнорируются (анонимность).

    Если в сообщении есть payload кнопки с действием ``ticket_rating``,
    оценка передаётся в сервис :func:`handle_rating` и текст кнопки
    в тикет не сохраняется.
    """
    event_id = payload.get('event_id')
    if event_id is None:
        logger.warning('VK callback: message_new without event_id')
        return _reply('ok')

    event_id = str(event_id)

    # Быстрая ветка: VK шлёт ретраи, если не получил "ok" вовремя.
    if Message.objects.filter(vk_event_id=event_id).exists():
        return _reply('ok')

    obj = payload.get('object') or {}
    msg = obj.get('message') or {}
    from_id = msg.get('from_id')
    text = (msg.get('text') or '').strip()

    # Намеренно не смотрим fwd_messages / reply_message / attachments —
    # сохраняем только отправителя и текст (анонимность).
    if not from_id:
        logger.warning(
            'VK callback: message_new without from_id, event_id=%s', event_id
        )
        return _reply('ok')

    # Нажатие кнопки оценки (задача 21): обработка вместо сохранения текста.
    raw_payload = msg.get('payload')
    if raw_payload:
        button_payload = _parse_button_payload(raw_payload)
        if button_payload and button_payload.get('action') == TICKET_RATING_KEY:
            handle_rating(
                from_id,
                button_payload.get('value'),
                button_payload.get('ticket_id'),
            )
            return _reply('ok')

    try:
        with transaction.atomic():
            client, _ = Client.objects.get_or_create(
                vk_id=from_id,
                # TODO: заменить плейсхолдер на нормальный генератор алиаса
                # (будет в отдельной задаче про профиль клиента).
                defaults={'nickname': f'Гость_{from_id}'},
            )

            ticket = Ticket.objects.filter(
                client=client, status=Ticket.Status.OPEN
            ).first()
            if ticket is None:
                ticket = Ticket.objects.create(client=client)

            Message.objects.create(
                ticket=ticket,
                text=text,
                is_from_operator=False,
                vk_event_id=event_id,
            )
    except IntegrityError:
        # параллельный вебхук уже создал Message с этим event_id
        logger.info('VK callback: duplicate event_id=%s', event_id)
        return _reply('ok')

    return _reply('ok')
