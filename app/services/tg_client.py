import random
from telethon import TelegramClient
from telethon.sessions import StringSession
from app.config import get_settings
from app.security import decrypt_session

DEVICES = [
    ("iPhone 14 Pro", "iOS 16.5", "10.2.1"),
    ("Samsung Galaxy S23", "Android 13", "10.2.1"),
    ("Xiaomi 13 Pro", "Android 13", "10.1.0"),
    ("iPhone 13", "iOS 15.7", "9.7.1"),
    ("Google Pixel 7", "Android 13", "10.2.0"),
    ("iPhone 12 Mini", "iOS 15.6", "9.6.0")
]

def get_tg_client(encrypted_session: str) -> TelegramClient:
    s = get_settings()
    session_str = decrypt_session(encrypted_session)
    
    # Выбираем случайное устройство
    device_model, system_version, app_version = random.choice(DEVICES)
    
    client = TelegramClient(
        StringSession(session_str),
        s.tg_api_id,
        s.tg_api_hash,
        device_model=device_model,
        system_version=system_version,
        app_version=app_version,
        lang_code="en",
        system_lang_code="en-US",
        connection_retries=5,
        retry_delay=3,
        timeout=20
    )
    return client