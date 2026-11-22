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
        
        bot_username = "redcubebetbot"
            print(f"[{account_id}] Поиск бота {bot_username}...", flush=True)
            bot = await client.get_entity(bot_username)
            
            print(f"[{account_id}] Отправка /start...", flush=True)
            msg = await client.send_message(bot, "/start")
            await asyncio.sleep(4)
            
            # Получаем последнее сообщение от бота
            messages = await client.get_messages(bot, limit=1)
            if not messages:
                raise Exception("Бот не ответил на /start")
                
            last_msg = messages[0]
            print(f"[{account_id}] ОТВЕТ БОТА: {last_msg.text[:50]}", flush=True)
            
            # Ищем кнопку "Проверить"
            clicked = False
            if last_msg.buttons:
                for row in last_msg.buttons:
                    for button in row:
                        print(f"[{account_id}] Найдена кнопка: {button.text}", flush=True)
                        if "проверить" in button.text.lower() or "check" in button.text.lower():
                            print(f"[{account_id}] Нажимаю кнопку {button.text}...", flush=True)
                            await last_msg.click(text=button.text)
                            clicked = True
                            break
                    if clicked:
                        break
            
            if not clicked: