import asyncio
import re
import random
import traceback
from telethon.tl.functions.channels import JoinChannelRequest
from telethon.tl.functions.contacts import BlockRequest
from telethon.tl.types import User
from app.services.tg_client import get_tg_client
from app.models import LogEntry, LogLevel, Account, AccountStatus, Check, CheckStatus
from app.database import get_session_factory

REF_CODE = "U1328914700"

async def run_scenario(account_id: int, encrypted_session: str):
    print(f"=== [{account_id}] ЗАПУСК ===", flush=True)
    session_factory = get_session_factory()
    
    async with session_factory() as db:
        try:
            client = get_tg_client(encrypted_session)
        except Exception as e:
            print(f"!!! [{account_id}] ОШИБКА СЕССИИ: {e}", flush=True)
            return
            
        try:
            acc = await db.get(Account, account_id)
            if acc:
                acc.status = AccountStatus.ACTIVE
                await db.commit()

            print(f"[{account_id}] Подключение...", flush=True)
            await client.connect()
            if not await client.is_user_authorized():
                raise Exception("Сессия мертва")

            bot = await client.get_entity("redcubebetbot")

            # Турбо-кликер: ждем 1 секунду, чтобы бот успел прислать сообщение
            async def click_btn(text_variants, delay=1.0):
                await asyncio.sleep(delay)
                msgs = await client.get_messages(bot, limit=5)
                for msg in msgs:
                    if not msg.buttons: continue
                    for row in msg.buttons:
                        for btn in row:
                            btn_text = btn.text.lower()
                            if any(variant in btn_text for variant in text_variants):
                                print(f"[{account_id}] -> {btn.text}", flush=True)
                                await msg.click(text=btn.text)
                                return True
                return False

            # 1. СТАРТ
            print(f"[{account_id}] /start + подписка...", flush=True)
            await client.send_message(bot, f"/start {REF_CODE}")
            await asyncio.sleep(1.5) 
            
            msgs = await client.get_messages(bot, limit=5)
            for msg in msgs:
                if msg.buttons:
                    for row in msg.buttons:
                        for btn in row:
                            if btn.url and "t.me" in btn.url:
                                ch_name = btn.url.split("t.me/")[-1]
                                try:
                                    ch = await client.get_entity(ch_name)
                                    await client(JoinChannelRequest(ch))
                                except: pass
                                
            await click_btn(["проверить", "check"])
            
            await client.send_message(bot, f"/start {REF_CODE}")
            await asyncio.sleep(1.5)

            # 2. БОНУС СПИН
            print(f"[{account_id}] Спины...", flush=True)
            if await click_btn(["bonus spin", "бонус спин"]):
                await click_btn(["spin", "крутить"], delay=2.5) 
                await click_btn(["claim", "забрать", "take"], delay=1.5)
                await click_btn(["spin", "крутить"], delay=2.5) 
                print(f"[{account_id}] Спины готовы", flush=True)

            # 3. БАЛАНС И ЧЕК
            print(f"[{account_id}] Создание чека...", flush=True)
            await client.send_message(bot, f"/start {REF_CODE}")
            await asyncio.sleep(1.5)
            
            if await click_btn(["checks", "чеки"]):
                await click_btn(["create check", "создать чек"], delay=1.5)
                await click_btn(["0.1", "min"], delay=1.5) 
                await click_btn(["activation", "активаци", "1", "skip"], delay=1.5) 
                await click_btn(["copy", "копировать"], delay=1.5) 
                
                final_msgs = await client.get_messages(bot, limit=5)
                check_link = None
                
                for msg in final_msgs:
                    text = msg.text or ""
                    match = re.search(r'(https://t\.me/redcubebetbot\?start=[a-zA-Z0-9_]+)', text)
                    if match:
                        check_link = match.group(1)
                        break
                    if msg.buttons:
                        for row in msg.buttons:
                            for btn in row:
                                if btn.url and "start=" in btn.url:
                                    check_link = btn.url
                                    break
                        if check_link: break

                if check_link:
                    print(f"[{account_id}] ЧЕК: {check_link}", flush=True)
                    new_check = Check(
                        account_id=account_id, amount_usd=0.10, activations=1, link=check_link, status=CheckStatus.CREATED
                    )
                    db.add(new_check)
                    acc = await db.get(Account, account_id)
                    if acc: acc.status = AccountStatus.CHECKED
                    await db.commit()

            # 4. ОЧИСТКА
            print(f"[{account_id}] Очистка...", flush=True)
            try:
                await client(BlockRequest(id=bot))
                await client.delete_dialog(bot)
            except: pass

            async for dialog in client.iter_dialogs():
                if dialog.entity.id in [777000, 42777] or (isinstance(dialog.entity, User) and dialog.entity.is_self):
                    continue
                try:
                    if isinstance(dialog.entity, User) and dialog.entity.bot:
                        await client(BlockRequest(id=dialog.entity))
                    await client.delete_dialog(dialog.entity)
                    await asyncio.sleep(0.1) # Почти без паузы
                except: pass

            print(f"[{account_id}] ГОТОВО И ОЧИЩЕНО.", flush=True)

        except Exception as e:
            print(f"!!! [{account_id}] ОШИБКА: {e}", flush=True)
            acc = await db.get(Account, account_id)
            if acc:
                acc.status = AccountStatus.ERROR
                acc.last_error = str(e)
            await db.commit()
        finally:
            await client.disconnect()

async def process_queue(accounts_list: list):
    total = len(accounts_list)
    print(f"=== ОЧЕРЕДЬ: {total} АККОВ ===", flush=True)
    
    for index, (acc_id, session_enc) in enumerate(accounts_list):
        print(f"--- АКК {index+1}/{total} (ID: {acc_id}) ---", flush=True)
        await run_scenario(acc_id, session_enc)
        
        if index < total - 1:
            delay = random.randint(15, 25) # Пауза между аккаунтами всего 15-25 сек
            print(f"--- ПАУЗА {delay} СЕК ---", flush=True)
            await asyncio.sleep(delay)