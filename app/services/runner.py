import asyncio
import re
import random
import traceback
from telethon.tl.functions.channels import JoinChannelRequest, LeaveChannelRequest
from telethon.tl.functions.contacts import BlockRequest
from telethon.tl.types import User
from app.services.tg_client import get_tg_client
from app.models import LogEntry, LogLevel, Account, AccountStatus, Check, CheckStatus
from app.database import get_session_factory

REF_CODE = "U1328914700"

async def run_scenario(account_id: int, encrypted_session: str):
    print(f"=== [{account_id}] СТАРТ ===", flush=True)
    session_factory = get_session_factory()
    
    async with session_factory() as db:
        try:
            client = get_tg_client(encrypted_session)
        except Exception as e:
            print(f"!!! [{account_id}] БИТАЯ СЕССИЯ: {e}", flush=True)
            return
            
        try:
            acc = await db.get(Account, account_id)
            if acc:
                acc.status = AccountStatus.ACTIVE
                await db.commit()

            await client.connect()
            if not await client.is_user_authorized():
                raise Exception("Сессия мертва")

            bot = await client.get_entity("redcubebetbot")

            # ТУРБО-КЛИКЕР: Вместо фиксированной паузы, проверяем каждые 0.2 сек (до 3 сек)
            async def click_btn(text_variants):
                for _ in range(15): 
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
                    await asyncio.sleep(0.2)
                return False

            # 1. СТАРТ И ПОДПИСКА
            await client.send_message(bot, f"/start {REF_CODE}")
            await asyncio.sleep(1) # Минимальная пауза на ответ
            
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
            await asyncio.sleep(1)

            # 2. СПИНЫ
            if await click_btn(["bonus spin", "бонус спин"]):
                await click_btn(["spin", "крутить"])
                await asyncio.sleep(2) # Ждем анимацию рулетки
                await click_btn(["claim", "забрать", "take"])
                await click_btn(["spin", "крутить"])
                await asyncio.sleep(2)

            # 3. ЧЕК
            await client.send_message(bot, f"/start {REF_CODE}")
            await asyncio.sleep(1)
            
            if await click_btn(["checks", "чеки"]):
                await click_btn(["create check", "создать чек"])
                await click_btn(["0.1", "min"]) 
                await click_btn(["activation", "активаци", "1", "skip"]) 
                await click_btn(["copy", "копировать"]) 
                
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
                    new_check = Check(account_id=account_id, amount_usd=0.10, activations=1, link=check_link, status=CheckStatus.CREATED)
                    db.add(new_check)
                    acc = await db.get(Account, account_id)
                    if acc: acc.status = AccountStatus.CHECKED
                    await db.commit()

            # 4. ОЧИСТКА (Ускоренная)
            try:
                await client(BlockRequest(id=bot))
                await client.delete_dialog(bot)
            except: pass

            # Используем LeaveChannelRequest (работает быстрее, чем удаление диалога)
            async for dialog in client.iter_dialogs(limit=20):
                if dialog.entity.id in [777000, 42777] or (isinstance(dialog.entity, User) and dialog.entity.is_self):
                    continue
                try:
                    if dialog.is_channel:
                        await client(LeaveChannelRequest(dialog.entity))
                    else:
                        await client.delete_dialog(dialog.entity)
                except: pass

            print(f"[{account_id}] ГОТОВО", flush=True)

        except Exception as e:
            print(f"!!! [{account_id}] ОШИБКА: {e}", flush=True)
            acc = await db.get(Account, account_id)
            if acc:
                acc.status = AccountStatus.ERROR
                acc.last_error = str(e)
            await db.commit()
        finally:
            await client.disconnect()


# ТЕПЕРЬ ЗАПУСКАЕМ В 3 ПОТОКА ОДНОВРЕМЕННО
async def process_queue(accounts_list: list):
    total = len(accounts_list)
    print(f"=== ПАРАЛЛЕЛЬНЫЙ ЗАПУСК: {total} АККОВ (по 3 шт) ===", flush=True)
    
    # Ограничитель: не больше 3 аккаунтов одновременно
    semaphore = asyncio.Semaphore(3)

    async def sem_task(acc_id, session_enc):
        async with semaphore:
            await run_scenario(acc_id, session_enc)
            # Микро-пауза перед тем, как взять следующий аккаунт в этот поток
            await asyncio.sleep(2) 

    # Создаем задачи для всех аккаунтов
    tasks = [sem_task(acc_id, sess) for acc_id, sess in accounts_list]
    
    # Запускаем всё разом
    await asyncio.gather(*tasks)
            
    print(f"=== ВСЕ АККАУНТЫ ОБРАБОТАНЫ ===", flush=True)