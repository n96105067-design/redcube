from telethon import TelegramClient
from telethon.sessions import StringSession
from app.config import get_settings
from app.security import decrypt_session

def get_tg_client(encrypted_session: str) -> TelegramClient:
    s = get_settings()
    session_str = decrypt_session(encrypted_session)
    
    client = TelegramClient(
        StringSession(session_str),
        s.tg_api_id,
        s.tg_api_hash,
        # МАСКИРОВКА ПОД ЖИВОЙ IPHONE
        device_model="iPhone 14 Pro",
        system_version="iOS 16.5",
        app_version="10.2.1",
        lang_code="en",
        system_lang_code="en-US",
        
        connection_retries=5,
        retry_delay=3,
        timeout=20
    )
    return client