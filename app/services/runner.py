import asyncio
import traceback
from app.services.tg_client import get_tg_client
from app.models import LogEntry, LogLevel, Account, AccountStatus
from app.database import get_session_factory

async def run_scenario(account_id: int, encrypted_session: str):
    print(f"=== [{account_id}] ЗАПУСК СЦЕНАРИЯ ===", flush=True)
    session_factory = get_session_factory()
    
    async with session_factory() as db:
        client = get_tg_client(encrypted_session)
        
        try:
            acc = await db.get(Account, account_id)
            if acc:
                acc.status = AccountStatus.ACTIVE
                await db.commit()

            print(f"[{account_id}] Подключение к Telegram...", flush=True)
            await client.connect()
            print(f"[{account_id}] Проверка авторизации...", flush=True)
            
            if not await client.is_user_authorized():
                raise Exception("Сессия невалидна (аккаунт разлогинен или забанен)")
                
            print(f"[{account_id}] УСПЕШНЫЙ КОННЕКТ!", flush=True)
            db.add(LogEntry(level=LogLevel.INFO, source="runner", account_id=account_id, message="Успешный коннект к Telegram"))
            await db.commit()
            
            bot_username = "redcubebetbot"
            print(f"[{account_id}] Поиск бота {bot_username}...", flush=True)
            bot = await client.get_entity(bot_username)
            
            print(f"[{account_id}] Отправка /start...", flush=True)
            await client.send_message(bot, "/start")
            await asyncio.sleep(3)
            
            print(f"[{account_id}] Чтение ответа от бота...", flush=True)
            messages = await client.get_messages(bot, limit=1)
            if messages:
                last_msg = messages[0]
                text = last_msg.text or "[Медиа-файл/Кнопки]"
                print(f"[{account_id}] ОТВЕТ БОТА: {text[:50]}", flush=True)
                db.add(LogEntry(level=LogLevel.INFO, source="runner", account_id=account_id, message=f"Ответ бота: {text[:60]}..."))
                await db.commit()
                
        except Exception as e:
            err_text = f"Ошибка: {str(e)}"
            print(f"!!! [{account_id}] {err_text}", flush=True)
            traceback.print_exc()
            
            db.add(LogEntry(level=LogLevel.ERROR, source="runner", account_id=account_id, message=err_text))
            acc = await db.get(Account, account_id)
            if acc:
                acc.status = AccountStatus.ERROR
                acc.last_error = str(e)
            await db.commit()
            
        finally:
            print(f"=== [{account_id}] ОТКЛЮЧЕНИЕ ===", flush=True)
            await client.disconnect()