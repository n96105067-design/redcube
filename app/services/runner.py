import asyncio
import re
import traceback
from telethon.tl.functions.channels import JoinChannelRequest
from app.services.tg_client import get_tg_client
from app.models import LogEntry, LogLevel, Account, AccountStatus, Check, CheckStatus
from app.database import get_session_factory

async def run_scenario(account_id: int, encrypted_session: str):
    print(f"=== [{account_id}] ЗАПУСК СЦЕНАРИЯ С ОТЛАДКОЙ ===", flush=True)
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
                raise Exception("Сессия невалидна")

            bot = await client.get_entity("redcubebetbot")

            async def click_btn(text_match, delay=3):
                await asyncio.sleep(delay)
                msgs = await client.get_messages(bot, limit=15) # Берем 15 сообщений!
                for msg in msgs:
                    if not msg.buttons: continue
                    for row in msg.buttons:
                        for btn in row:
                            if text_match.lower() in btn.text.lower():
                                print(f"[{account_id}] НАЖИМАЮ КНОПКУ: {btn.text}", flush=True)
                                await msg.click(text=btn.text)
                                return True
                return False

            # 1. СТАРТ И ПОДПИСКА
            print(f"[{account_id}] Проверка подписки...", flush=True)
            await client.send_message(bot, "/start")
            await asyncio.sleep(3)
            
            msgs = await client.get_messages(bot, limit=15)
            for msg in msgs:
                if msg.buttons:
                    for row in msg.buttons:
                        for btn in row:
                            if btn.url and "t.me" in btn.url:
                                ch_name = btn.url.split("t.me/")[-1]
                                try:
                                    ch = await client.get_entity(ch_name)
                                    await client(JoinChannelRequest(ch))
                                    print(f"[{account_id}] Подписался на {ch_name}", flush=True)
                                except: pass
                                
            await click_btn("проверить", delay=2)
            
            print(f"[{account_id}] Отправка повторного /start...", flush=True)
            await client.send_message(bot, "/start")
            await asyncio.sleep(5) # Даем боту время прислать все сообщения

            # --- ОТЛАДКА: ПЕЧАТАЕМ ВСЕ КНОПКИ ---
            print(f"--- [{account_id}] РЕНТГЕН МЕНЮ ---", flush=True)
            debug_msgs = await client.get_messages(bot, limit=15)
            for i, msg in enumerate(debug_msgs):
                text = (msg.text or "[Медиа]")[:40].replace("\n", " ")
                print(f"MSG {i}: {text}", flush=True)
                if msg.buttons:
                    for row in msg.buttons:
                        for btn in row:
                            print(f"   >>> КНОПКА: '{btn.text}'", flush=True)
            print(f"---------------------------------", flush=True)
            # -----------------------------------

            # 2. БОНУС СПИН
            if await click_btn("бонус спин", delay=2):
                await click_btn("крутить", delay=6)
                await click_btn("забрать спин", delay=4)
                await click_btn("крутить", delay=6)
                print(f"[{account_id}] Оба спина прокручены!", flush=True)
            else:
                print(f"[{account_id}] Кнопка 'Бонус спин' НЕ НАЙДЕНА В 15 СООБЩЕНИЯХ", flush=True)

        except Exception as e:
            print(f"!!! [{account_id}] ОШИБКА: {e}", flush=True)
        finally:
            print(f"=== [{account_id}] ЗАВЕРШЕНО ===", flush=True)
            await client.disconnect()