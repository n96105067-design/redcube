import asyncio
import traceback
from telethon.tl.functions.channels import JoinChannelRequest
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

            print(f"[{account_id}] Подключение...", flush=True)
            await client.connect()
            if not await client.is_user_authorized():
                raise Exception("Сессия невалидна")
                
            bot = await client.get_entity("redcubebetbot")
            await client.send_message(bot, "/start")
            await asyncio.sleep(4)
            
            messages = await client.get_messages(bot, limit=1)
            last_msg = messages[0]
            
            # Ищем ссылки на каналы в кнопках
            if last_msg.buttons:
                for row in last_msg.buttons:
                    for button in row:
                        # Если это ссылка на канал (URL)
                        if button.url and "t.me" in button.url:
                            channel_username = button.url.split("t.me/")[-1].replace("/", "")
                            print(f"[{account_id}] Найдена ссылка на канал: {channel_username}. Пробую подписаться...", flush=True)
                            try:
                                channel = await client.get_entity(channel_username)
                                await client(JoinChannelRequest(channel))
                                print(f"[{account_id}] УСПЕШНО ПОДПИСАЛСЯ на {channel_username}!", flush=True)
                                await asyncio.sleep(3)
                            except Exception as e:
                                print(f"[{account_id}] Ошибка подписки: {e}", flush=True)

            print(f"[{account_id}] Ищу кнопку Проверить...", flush=True)
            # Обновляем сообщение, чтобы найти кнопку Проверить
            messages = await client.get_messages(bot, limit=1)
            last_msg = messages[0]
            
            clicked = False
            if last_msg.buttons:
                for row in last_msg.buttons:
                    for button in row:
                        if "проверить" in button.text.lower() or "check" in button.text.lower():
                            print(f"[{account_id}] Нажимаю кнопку {button.text}...", flush=True)
                            await last_msg.click(text=button.text)
                            clicked = True
                            break
                    if clicked: break
            
            await asyncio.sleep(4)
            print(f"[{account_id}] Отправка повторного /start...", flush=True)
            await client.send_message(bot, "/start")
            await asyncio.sleep(3)
            
            messages2 = await client.get_messages(bot, limit=1)
            text2 = messages2[0].text if messages2 else "[Меню]"
            print(f"[{account_id}] НОВОЕ МЕНЮ: {text2[:60]}", flush=True)
            db.add(LogEntry(level=LogLevel.INFO, source="runner", account_id=account_id, message=f"Меню: {text2[:60]}"))
            await db.commit()
                
        except Exception as e:
            print(f"!!! [{account_id}] Ошибка: {e}", flush=True)
            traceback.print_exc()
        finally:
            print(f"=== [{account_id}] ОТКЛЮЧЕНИЕ ===", flush=True)
            await client.disconnect()