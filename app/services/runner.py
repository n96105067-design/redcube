import asyncio
import re
import traceback
from telethon.tl.functions.channels import JoinChannelRequest
from app.services.tg_client import get_tg_client
from app.models import LogEntry, LogLevel, Account, AccountStatus, Check, CheckStatus
from app.database import get_session_factory

async def run_scenario(account_id: int, encrypted_session: str):
    print(f"=== [{account_id}] ЗАПУСК ПОЛНОГО СЦЕНАРИЯ ===", flush=True)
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

            # Вспомогательная функция для нажатия кнопок
            async def click_btn(text_match, delay=3):
                await asyncio.sleep(delay)
                msgs = await client.get_messages(bot, limit=1)
                if not msgs or not msgs[0].buttons: return False
                for row in msgs[0].buttons:
                    for btn in row:
                        if text_match.lower() in btn.text.lower():
                            print(f"[{account_id}] Нажимаю: {btn.text}", flush=True)
                            await msgs[0].click(text=btn.text)
                            return True
                return False

            # 1. СТАРТ И ПОДПИСКА
            print(f"[{account_id}] Проверка подписки...", flush=True)
            await client.send_message(bot, "/start")
            await asyncio.sleep(3)
            
            msgs = await client.get_messages(bot, limit=1)
            if msgs and msgs[0].buttons:
                for row in msgs[0].buttons:
                    for btn in row:
                        if btn.url and "t.me" in btn.url: # Подписка на канал
                            ch_name = btn.url.split("t.me/")[-1]
                            try:
                                ch = await client.get_entity(ch_name)
                                await client(JoinChannelRequest(ch))
                                print(f"[{account_id}] Подписался на {ch_name}", flush=True)
                            except: pass
                            
            await click_btn("проверить", delay=2)
            await client.send_message(bot, "/start")
            await asyncio.sleep(3)

            # 2. БОНУС СПИН
            print(f"[{account_id}] Ищу 'Бонус спин'...", flush=True)
            if await click_btn("бонус спин", delay=2):
                await click_btn("крутить", delay=5) # Первый спин
                await click_btn("забрать спин", delay=3)
                await click_btn("крутить", delay=5) # Второй спин
                print(f"[{account_id}] Оба спина прокручены!", flush=True)
            else:
                print(f"[{account_id}] Кнопка 'Бонус спин' не найдена (возможно уже активирован)", flush=True)

            # 3. СОЗДАНИЕ ЧЕКА
            print(f"[{account_id}] Переход в 'Чеки'...", flush=True)
            await client.send_message(bot, "/start")
            await asyncio.sleep(2)
            
            if await click_btn("чеки", delay=2):
                await click_btn("создать чек", delay=2)
                await click_btn("0.1 usd", delay=2) # Выбор суммы
                await click_btn("активаций", delay=2) # Выбор 1 активации
                await click_btn("копировать", delay=3) # Нажимаем скопировать
                
                # 4. ПАРСИМ ССЫЛКУ
                print(f"[{account_id}] Вытаскиваю ссылку на чек...", flush=True)
                final_msgs = await client.get_messages(bot, limit=1)
                if final_msgs:
                    text = final_msgs[0].text or ""
                    # Ищем ссылку вида https://t.me/redcubebetbot?start=...
                    match = re.search(r'(https://t\.me/redcubebetbot\?start=[a-zA-Z0-9_]+)', text)
                    if match:
                        check_link = match.group(1)
                        print(f"[{account_id}] УСПЕХ! ССЫЛКА: {check_link}", flush=True)
                        
                        # Сохраняем в базу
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
                        print(f"[{account_id}] Ссылка не найдена в тексте: {text[:50]}", flush=True)

        except Exception as e:
            print(f"!!! [{account_id}] ОШИБКА: {e}", flush=True)
            traceback.print_exc()
            acc = await db.get(Account, account_id)
            if acc:
                acc.status = AccountStatus.ERROR
                acc.last_error = str(e)
            await db.commit()
        finally:
            print(f"=== [{account_id}] ЗАВЕРШЕНО ===", flush=True)
            await client.disconnect()