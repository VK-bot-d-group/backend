import json
from django.http import HttpResponse
from django.views.decorators.csrf import csrf_exempt
from django.conf import settings
from django.core.cache import cache

# Попытка импорта моделей (их пока нет, но код готов к ним)
try:
    from users.models import User, Ticket, Message
    MODELS_READY = True
except ImportError:
    MODELS_READY = False


@csrf_exempt
def vk_callback(request):
    if request.method != 'POST':
        return HttpResponse(status=405)

    try:
        data = json.loads(request.body)
    except json.JSONDecodeError:
        return HttpResponse(status=400)

    # 1. Confirmation
    if data.get('type') == 'confirmation':
        return HttpResponse(settings.VK_CONFIRMATION_CODE, content_type='text/plain')

    # 2. Проверка секрета (если задан)
    secret = getattr(settings, 'VK_SECRET_KEY', '')
    if secret and data.get('secret') != secret:
        return HttpResponse(status=403)

    # 3. Защита от дублей через кэш
    event_id = data.get('event_id')
    if event_id and cache.get(f'vk_event_{event_id}'):
        return HttpResponse('ok', content_type='text/plain')
    if event_id:
        cache.set(f'vk_event_{event_id}', True, timeout=3600)

    # 4. message_new
    if data.get('type') == 'message_new':
        message = data.get('object', {}).get('message', {})
        vk_id = message.get('from_id')
        text = message.get('text', '')
        fwd = message.get('fwd_messages', [])

        # Игнорируем пересланные для анонимности
        if fwd:
            return HttpResponse('ok', content_type='text/plain')

        if MODELS_READY and vk_id and text:
            user, _ = User.objects.get_or_create(
                vk_id=vk_id,
                defaults={'username': f'vk_{vk_id}', 'is_anonymous': True}
            )
            ticket, _ = Ticket.objects.get_or_create(
                user=user,
                status='NEW',
                defaults={'track': 'PSYCHOLOGICAL'}
            )
            Message.objects.create(ticket=ticket, text=text, sender_type='USER')

    return HttpResponse('ok', content_type='text/plain')