import hmac
import hashlib
from django.conf import settings

def generate_nickname(vk_id: int) -> str:
    digest = hmac.new(
        settings.SECRET_KEY.encode('utf-8'),
        str(vk_id).encode('utf-8'),
        hashlib.sha256
    ).hexdigest()
    
    return f"Гость #{digest[:4].upper()}"