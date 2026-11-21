from telethon import TelegramClient
from telethon.sessions import StringSession
from app.config import get_settings
from app.security import decrypt_session

def get_tg_client(encrypted_session: str) -> TelegramClient:
    s = get_settings()
    # Расшифровываем сессию
    session_str = decrypt_session(encrypted_session)
    
    # Создаем клиент
    client = TelegramClient(
        StringSession(session_str),
        s.tg_api_id,
        s.tg_api_hash,
        device_model=s.tg_device_model,
        system_version=s.tg_system_version,
        app_version=s.tg_app_version,
        connection_retries=3,
        timeout=20
    )
    return client