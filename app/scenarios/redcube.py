import asyncio
import re
import random
from telethon.tl.functions.contacts import UnblockRequest
from app.models import Account, AccountStatus, Check, CheckStatus

REF_CODE = "U1328914700"
BOT_USERNAME = "redcubebetuize6bot" 

async def run_redcube(account_id: int, client, db):
    print(f"=== [{account_id}] СЦЕНАРИЙ REDCUBE ===", flush=True)
    
    try:
        bot = await client.get_entity(BOT_USERNAME)
        await client(UnblockRequest(id=bot))
    except Exception as e:
        print(f"!!! [{account_id}] Бот не найден: {e}", flush=True)
        return

    # Кликер, который ищет и русские, и английские кнопки
    async def click_btn(text_variants, delay=1.5, retries=3):
        for attempt in range(retries):
            await asyncio.sleep(delay)
            msgs = await client.get_messages(bot, limit=5)
            for msg in msgs:
                if not msg.buttons: continue
                for row in msg.buttons:
                    for btn in row:
                        btn_text = btn.text.lower()
                        for variant in text_variants:
                            if variant == "check" and "checks" in btn_text: continue
                            if variant in btn_text:
                                print(f"[{account_id}] -> {btn.text}", flush=True)
                                await msg.click(text=btn.text)
                                return True
        return False

    # 1. СТАРТ (без подписки)
    await client.send_message(bot, f"/start {REF_CODE}")
    await asyncio.sleep(2)
    
    # 2. СПИНЫ
    print(f"[{account_id}] Крутим спины...", flush=True)
    # Ищем и русскую, и английскую кнопку бонуса
    if await click_btn(["bonus spin", "бонус спин"], delay=2):
        await click_btn(["spin", "крутить"], delay=2)
        await asyncio.sleep(2.5) 
        await click_btn(["claim", "забрать"], delay=2)
        await click_btn(["spin", "крутить"], delay=2)
        await asyncio.sleep(2.5)

    # 3. БАЛАНС
    await client.send_message(bot, "Баланс")
    await asyncio.sleep(2)
    
    current_balance = 0.0
    msgs_bal = await client.get_messages(bot, limit=3)
    for m in msgs_bal:
        if m.text:
            match_bal = re.search(r'[Бб]аланс:\s*([\d\.]+)|[Bb]alance:\s*([\d\.]+)', m.text)
            if match_bal:
                bal_str = (match_bal.group(1) or match_bal.group(2)).replace(',', '.')
                current_balance = float(bal_str)
                break

    acc = await db.get(Account, account_id)
    if acc: 
        acc.balance = current_balance
        await db.commit()

    # 4. ЧЕК
    if current_balance >= 0.1:
        print(f"[{account_id}] Баланс {current_balance}$. Идем в Чеки...", flush=True)
        
        # Возвращаем меню через /start
        await client.send_message(bot, f"/start {REF_CODE}")
        await asyncio.sleep(2) 
        
        # Ищем "Checks" или "Чеки"
        if await click_btn(["checks", "чеки"], delay=1.5):
            # Ищем "Create check" или "Создать чек"
            if await click_btn(["create check", "создать чек"], delay=1.5):
                
                if current_balance > 0.1:
                    await click_btn(["max", "макс"], delay=1.5) 
                else:
                    await click_btn(["min", "мин"], delay=1.5) 
                    
                await click_btn(["skip", "пропустить", "1"], delay=1.5) 
                await click_btn(["copy", "копировать"], delay=2) 
                
                # Вытаскиваем ссылку
                final_msgs = await client.get_messages(bot, limit=5)
                check_link = None
                for msg in final_msgs:
                    text = msg.text or ""
                    match = re.search(r'(https://t\.me/redcubebetuize6bot\?start=[a-zA-Z0-9_]+)', text)
                    if match: check_link = match.group(1); break
                    if msg.buttons:
                        for row in msg.buttons:
                            for btn in row:
                                if btn.url and "start=" in btn.url: check_link = btn.url; break
                        if check_link: break

                if check_link:
                    print(f"[{account_id}] ЧЕК: {check_link}", flush=True)
                    new_check = Check(account_id=account_id, amount_usd=current_balance, activations=1, link=check_link, status=CheckStatus.CREATED)
                    db.add(new_check)
                    if acc: 
                        acc.status = AccountStatus.CHECKED
                        acc.balance = 0.0
                    await db.commit()
                else:
                    print(f"[{account_id}] ОШИБКА: Чек не создан!", flush=True)
                    if acc:
                        acc.status = AccountStatus.ERROR
                        acc.last_error = "Чек не создан"
                    await db.commit()
            else:
                print(f"[{account_id}] ОШИБКА: Не найдена кнопка Создать чек", flush=True)
                if acc:
                    acc.status = AccountStatus.ERROR
                    acc.last_error = "Не найдена кнопка Создать чек"
                await db.commit()
        else:
            print(f"[{account_id}] ОШИБКА: Не найдена кнопка Чеки", flush=True)
            if acc:
                acc.status = AccountStatus.ERROR
                acc.last_error = "Не найдена кнопка Чеки"
            await db.commit()
    else:
        print(f"[{account_id}] Баланс {current_balance}$. Пропуск.", flush=True)
        if acc: 
            acc.status = AccountStatus.CHECKED
            await db.commit()