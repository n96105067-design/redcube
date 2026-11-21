import asyncio
from app.services.tg_client import get_tg_client
from app.models import LogEntry, LogLevel, Account, AccountStatus
from app.database import get_session_factory

async def run_scenario(account_id: int, encrypted_session: str):
    session_factory = get_session_factory()
    
    async with session_factory() as db:
        client = get_tg_client(encrypted_session)
        
        try:
            acc = await db.get(Account, account_id)
            if acc:
                acc.status = AccountStatus.ACTIVE
                await db.commit()

            await client.connect()
            if not await client.is_user_authorized():
                raise Exception("Сессия невалидна (аккаунт разлогинен или забанен)")
                
            db.add(LogEntry(level=LogLevel.INFO, source="runner", account_id=account_id, message="Успешный коннект к Telegram"))
            await db.commit()
            
            bot_username = "redcubebetbot"
            bot = await client.get_entity(bot_username)
            
            await client.send_message(bot, "/start")
            await asyncio.sleep(3)
            
            messages = await client.get_messages(bot, limit=1)
            if messages:
                last_msg = messages[0]
                text = last_msg.text or "[Медиа-файл/Кнопки]"
                db.add(LogEntry(level=LogLevel.INFO, source="runner", account_id=account_id, message=f"Ответ бота: {text[:60]}..."))
                await db.commit()
                
        except Exception as e:
            db.add(LogEntry(level=LogLevel.ERROR, source="runner", account_id=account_id, message=f"Ошибка: {str(e)}"))
            acc = await db.get(Account, account_id)
            if acc:
                acc.status = AccountStatus.ERROR
                acc.last_error = str(e)
            await db.commit()
            
        finally:
            await client.disconnect()
