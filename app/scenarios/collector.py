import asyncio
import re
import os
from telethon import TelegramClient
from telethon.sessions import StringSession
from telethon.tl.functions.contacts import UnblockRequest
from app.models import Account, AccountStatus, Check, CheckStatus
from app.security import decrypt_session
from app.config import get_settings

BOT_USERNAME = "redcubebetuize6bot" 
REF_CODE = "U1328914700"

async def run_collector(account_id: int, encrypted_session: str, db, checks_text: str):
    print(f"=== [{account_id}] СБОРЩИК ЧЕКОВ ===", flush=True)
    
    # Читаем, на каком чеке мы остановились
    start_index = 0
    if os.path.exists("progress.txt"):
        with open("progress.txt", "r") as f:
            start_index = int(f.read().strip())
            
    links_list = [line.strip() for line in checks_text.split('\n') if line.strip()]
    print(f"[{account_id}] Всего чеков: {len(links_list)}. Начинаем с {start_index+1}-го.", flush=True)
    
    s = get_settings()
    session_str = decrypt_session(encrypted_session)
    
    client = TelegramClient(
        StringSession(session_str),
        s.tg_api_id,
        s.tg_api_hash,
        device_model="iPhone 14 Pro",
        system_version="iOS 16.5",
        app_version="10.2.1"
    )
    
    try:
        await client.connect()
        if not await client.is_user_authorized():
            raise Exception("Сессия мертва")
        bot = await client.get_entity(BOT_USERNAME)
        await client(UnblockRequest(id=bot))
    except Exception as e:
        print(f"!!! [{account_id}] Ошибка подключения: {e}", flush=True)
        await client.disconnect()
        return

    try:
        await client.send_message(bot, f"/start {REF_CODE}")
        await asyncio.sleep(3)
        
        # Активируем чеки, начиная с start_index
        for i in range(start_index, len(links_list)):
            link = links_list[i]
            print(f"[{account_id}] Активация чека {i+1}/{len(links_list)}...", flush=True)
            
            match = re.search(r'start=([a-zA-Z0-9_]+)', link)
            if match:
                check_hash = match.group(1)
                await client.send_message(bot, f"/start {check_hash}")
                await asyncio.sleep(15) # Пауза 15 секунд
                
                # Сохраняем прогресс после каждого успешного чека
                with open("progress.txt", "w") as f:
                    f.write(str(i + 1))
            else:
                print(f"[{account_id}] Неверный формат: {link}", flush=True)
                
    except Exception as e:
        print(f"!!! [{account_id}] ОШИБКА (возможно FloodWait): {e}", flush=True)
        print(f"[{account_id}] Прогресс сохранен. При следующем запуске продолжит с этого места.", flush=True)
        await client.disconnect()
        return

    # Проверка баланса
    print(f"[{account_id}] Проверяем баланс...", flush=True)
    await client.send_message(bot, "Баланс")
    await asyncio.sleep(3)
    
    current_balance = 0.0
    msgs_bal = await client.get_messages(bot, limit=3)
    for m in msgs_bal:
        if m.text:
            match_bal = re.search(r'[Бб]аланс:\s*([\d\.]+)|[Bb]alance:\s*([\d\.]+)', m.text)
            if match_bal:
                bal_str = (match_bal.group(1) or match_bal.group(2)).replace(',', '.')
                current_balance = float(bal_str)
                break

    print(f"[{account_id}] Итоговый баланс: {current_balance}$", flush=True)
    
    acc = await db.get(Account, account_id)
    if acc: 
        acc.balance = current_balance
        await db.commit()

    # Создание чека
    if current_balance >= 0.1:
        print(f"[{account_id}] Создаем чек на {current_balance}$...", flush=True)
        
        await client.send_message(bot, f"/start {REF_CODE}")
        await asyncio.sleep(3)
        
        async def click_btn(text_variants, delay=2):
            await asyncio.sleep(delay)
            msgs = await client.get_messages(bot, limit=5)
            for msg in msgs:
                if not msg.buttons: continue
                for row in msg.buttons:
                    for btn in row:
                        for variant in text_variants:
                            if variant in btn.text.lower():
                                print(f"[{account_id}] -> {btn.text}", flush=True)
                                await msg.click(text=btn.text)
                                return True
            return False

        if await click_btn(["checks", "чеки"]):
            if await click_btn(["create check", "создать чек"]):
                await click_btn(["max", "макс"]) 
                await click_btn(["skip", "пропустить"])
                await click_btn(["copy", "копировать"]) 
                
                final_msgs = await client.get_messages(bot, limit=5)
                check_link = None
                for msg in final_msgs:
                    text = msg.text or ""
                    match = re.search(r'(https://t\.me/redcubebetuize6bot\?start=[a-zA-Z0-9_]+)', text)
                    if match: check_link = match.group(1); break

                if check_link:
                    print(f"[{account_id}] МЕГА-ЧЕК: {check_link}", flush=True)
                    new_check = Check(account_id=account_id, amount_usd=current_balance, activations=1, link=check_link, status="created")
                    db.add(new_check)
                    if acc: 
                        acc.status = "checked"
                        acc.balance = 0.0
                    await db.commit()
                    # После создания чека обнуляем прогресс
                    if os.path.exists("progress.txt"):
                        os.remove("progress.txt")
                else:
                    print(f"[{account_id}] ОШИБКА: Ссылка не найдена!", flush=True)
    else:
        print(f"[{account_id}] Баланс {current_balance}$. Пропуск.", flush=True)
        if acc: 
            acc.status = "error"
            acc.last_error = "Нет баланса после сбора"
        await db.commit()
        
    await client.disconnect()