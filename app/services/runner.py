import asyncio
import re
import traceback
from telethon.tl.functions.channels import JoinChannelRequest
from app.services.tg_client import get_tg_client
from app.models import LogEntry, LogLevel, Account, AccountStatus, Check, CheckStatus
from app.database import get_session_factory

# Твой реферальный код
REF_CODE = "U1328914700"

async def run_scenario(account_id: int, encrypted_session: str):
    print(f"=== [{account_id}] ЗАПУСК СЦЕНАРИЯ ===", flush=True)
    session_factory = get_session_factory()
    
    async with session_factory() as db:
        try:
            client = get_tg_client(encrypted_session)
        except Exception as e:
            print(f"!!! [{account_id}] ОШИБКА СЕССИИ: {e}", flush=True)
            acc = await db.get(Account, account_id)
            if acc:
                acc.status = AccountStatus.ERROR
                acc.last_error = f"Битая сессия: {str(e)}"
                await db.commit()
            return
            
        try:
            acc = await db.get(Account, account_id)
            if acc:
                acc.status = AccountStatus.ACTIVE
                await db.commit()

            print(f"[{account_id}] Подключение к Telegram...", flush=True)
            await client.connect()
            if not await client.is_user_authorized():
                raise Exception("Сессия невалидна (разлогинен или забанен)")

            bot = await client.get_entity("redcubebetbot")

            async def click_btn(text_variants, delay=3):
                await asyncio.sleep(delay)
                msgs = await client.get_messages(bot, limit=15)
                for msg in msgs:
                    if not msg.buttons: continue
                    for row in msg.buttons:
                        for btn in row:
                            btn_text = btn.text.lower()
                            if any(variant in btn_text for variant in text_variants):
                                print(f"[{account_id}] НАЖИМАЮ: {btn.text}", flush=True)
                                await msg.click(text=btn.text)
                                return True
                return False

            # 1. СТАРТ И ПОДПИСКА (С РЕФКОЙ)
            print(f"[{account_id}] Проверка подписки...", flush=True)
            await client.send_message(bot, f"/start {REF_CODE}")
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
            
            print(f"[{account_id}] Повторный /start...", flush=True)
            await client.send_message(bot, f"/start {REF_CODE}")
            await asyncio.sleep(4)

            # 2. БОНУС СПИН
            print(f"[{account_id}] Ищу Бонус спин...", flush=True)
            if await click_btn(["bonus spin", "бонус спин"], delay=2):
                await click_btn(["spin", "крутить"], delay=6) 
                await click_btn(["claim", "забрать", "take"], delay=4)
                await click_btn(["spin", "крутить"], delay=6) 
                print(f"[{account_id}] Оба спина прокручены!", flush=True)
            else:
                print(f"[{account_id}] Кнопка спина не найдена", flush=True)

            # --- ЧИТАЕМ БАЛАНС ---
            print(f"[{account_id}] Проверяю баланс...", flush=True)
            await client.send_message(bot, f"/start {REF_CODE}")
            await asyncio.sleep(2)
            msgs_bal = await client.get_messages(bot, limit=3)
            for m in msgs_bal:
                if m.text:
                    match_bal = re.search(r'[Бб]аланс:\s*([\d\.]+)|[Bb]alance:\s*([\d\.]+)', m.text)
                    if match_bal:
                        bal_val = match_bal.group(1) or match_bal.group(2)
                        current_balance = float(bal_val)
                        
                        acc = await db.get(Account, account_id)
                        if acc: 
                            acc.balance = current_balance
                            await db.commit()
                        print(f"[{account_id}] ТЕКУЩИЙ БАЛАНС: {current_balance}$", flush=True)
                        break

            # 3. СОЗДАНИЕ ЧЕКА
            print(f"[{account_id}] Переход в Чеки...", flush=True)
            await client.send_message(bot, f"/start {REF_CODE}")
            await asyncio.sleep(3)
            
            if await click_btn(["checks", "чеки"], delay=2):
                await click_btn(["create check", "создать чек"], delay=3)
                await click_btn(["0.1", "min"], delay=3) 
                await click_btn(["activation", "активаци", "1", "skip"], delay=3) 
                await click_btn(["copy", "копировать"], delay=3) 
                
                print(f"[{account_id}] Вытаскиваю ссылку...", flush=True)
                await asyncio.sleep(2)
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
                    print(f"[{account_id}] ОШИБКА: Ссылка не найдена.", flush=True)

            # --- ОЧИСТКА СЛЕДОВ ---
            print(f"[{account_id}] Подчищаю следы...", flush=True)
            await asyncio.sleep(2)
            
            # 1. Удаляем диалог с ботом (вся история)
            try:
                await client.delete_dialog(bot)
                print(f"[{account_id}] Диалог с ботом удален", flush=True)
            except Exception as e:
                print(f"[{account_id}] Ошибка удаления бота: {e}", flush=True)

            # 2. Выходим из каналов (удаляем диалоги каналов)
            try:
                dialogs = await client.get_dialogs(limit=15)
                for dialog in dialogs:
                    if dialog.is_channel and not dialog.is_group: # Только каналы
                        try:
                            await client.delete_dialog(dialog.entity)
                            print(f"[{account_id}] Вышел из канала: {dialog.name}", flush=True)
                        except: pass
            except Exception as e:
                print(f"[{account_id}] Ошибка выхода из каналов: {e}", flush=True)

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


async def process_queue(accounts_list: list):
    """
    Принимает список кортежей (account_id, session_enc)
    и запускает их строго по очереди с паузами.
    """
    import random
    total = len(accounts_list)
    print(f"=== ЗАПУСК ОЧЕРЕДИ ИЗ {total} АККАУНТОВ ===", flush=True)
    
    for index, (acc_id, session_enc) in enumerate(accounts_list):
        print(f"\n--- ОЧЕРЕДЬ: {index+1} из {total} (ID: {acc_id}) ---", flush=True)
        await run_scenario(acc_id, session_enc)
        
        if index < total - 1:
            delay = random.randint(30, 60)
            print(f"--- ПАУЗА {delay} СЕК ПЕРЕД СЛЕДУЮЩИМ ---", flush=True)
            await asyncio.sleep(delay)
            
    print(f"=== ОЧЕРЕДЬ ЗАВЕРШЕНА ===", flush=True)