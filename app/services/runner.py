import asyncio
import re
import traceback
from telethon.tl.functions.channels import JoinChannelRequest
from app.services.tg_client import get_tg_client
from app.models import LogEntry, LogLevel, Account, AccountStatus, Check, CheckStatus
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

            await client.connect()
            if not await client.is_user_authorized():
                raise Exception("Сессия невалидна (аккаунт разлогинен или забанен)")

            bot = await client.get_entity("redcubebetbot")

            # Функция для нажатия кнопок (ищет и на английском, и на русском)
            async def click_btn(text_variants, delay=3):
                await asyncio.sleep(delay)
                msgs = await client.get_messages(bot, limit=15)
                for msg in msgs:
                    if not msg.buttons: continue
                    for row in msg.buttons:
                        for btn in row:
                            btn_text = btn.text.lower()
                            if any(variant in btn_text for variant in text_variants):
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
                                
            await click_btn(["проверить", "check"], delay=2)
            
            print(f"[{account_id}] Отправка повторного /start...", flush=True)
            await client.send_message(bot, "/start")
            await asyncio.sleep(4)

            # 2. БОНУС СПИН
            print(f"[{account_id}] Ищу Бонус спин...", flush=True)
            if await click_btn(["bonus spin", "бонус спин"], delay=2):
                await click_btn(["spin", "крутить"], delay=5) # Первый спин
                await click_btn(["claim", "забрать", "take"], delay=4) # Забрать
                await click_btn(["spin", "крутить"], delay=5) # Второй спин
                print(f"[{account_id}] Оба спина прокручены!", flush=True)
            else:
                print(f"[{account_id}] Кнопка спина не найдена (возможно уже активирован)", flush=True)

            # 3. СОЗДАНИЕ ЧЕКА
            print(f"[{account_id}] Переход в Чеки...", flush=True)
            await client.send_message(bot, "/start")
            await asyncio.sleep(3)
            
            if await click_btn(["checks", "чеки"], delay=2):
                await click_btn(["create check", "создать чек"], delay=3)
                await click_btn(["0.1", "min"], delay=3) 
                await click_btn(["activation", "активаци", "1", "skip"], delay=3) 
                await click_btn(["copy", "копировать"], delay=3) 
                
                # 4. ПАРСИМ ССЫЛКУ
                print(f"[{account_id}] Вытаскиваю ссылку на чек...", flush=True)
                await asyncio.sleep(2)
                final_msgs = await client.get_messages(bot, limit=5)
                check_link = None
                
                for msg in final_msgs:
                    # Ищем в тексте
                    text = msg.text or ""
                    match = re.search(r'(https://t\.me/redcubebetbot\?start=[a-zA-Z0-9_]+)', text)
                    if match:
                        check_link = match.group(1)
                        break
                    
                    # Ищем в скрытых ссылках кнопок
                    if msg.buttons:
                        for row in msg.buttons:
                            for btn in row:
                                if btn.url and "start=" in btn.url:
                                    check_link = btn.url
                                    break
                        if check_link: break

                if check_link:
                    print(f"[{account_id}] УСПЕХ! ССЫЛКА: {check_link}", flush=True)
                    new_check = Check(
                        account_id=account_id,
                        amount_usd=0.10,
                        activations=1,
                        link=check_link,
                        status=CheckStatus.CREATED
                    )
                    db.add(new_check)
                    acc = await db.get(Account, account_id)
                    if acc: acc.status = AccountStatus.CHECKED
                    await db.commit()
                else:
                    print(f"[{account_id}] ОШИБКА: Ссылка не найдена в последних 5 сообщениях.", flush=True)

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
            print(f"=== [{account_id}] ЗАВЕРШЕНО ===", flush=True)
            await client.disconnect()