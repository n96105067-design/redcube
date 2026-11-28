import asyncio
import re
from telethon.tl.functions.channels import JoinChannelRequest
from telethon.tl.functions.contacts import UnblockRequest
from app.models import Account, AccountStatus, Check, CheckStatus

REF_CODE = "U1328914700"
BOT_USERNAME = "redcubebetuize6bot" # Зеркало

async def run_redcube(account_id: int, client, db):
    print(f"=== [{account_id}] СЦЕНАРИЙ REDCUBE ({BOT_USERNAME}) ===", flush=True)
    bot = await client.get_entity(BOT_USERNAME)

    try:
        await client(UnblockRequest(id=bot))
    except Exception:
        pass 

    async def click_btn(text_variants, delay=2):
        await asyncio.sleep(delay)
        msgs = await client.get_messages(bot, limit=5) 
        for msg in msgs:
            if not msg.buttons: continue
            for row in msg.buttons:
                for btn in row:
                    btn_text = btn.text.lower()
                    for variant in text_variants:
                        if variant == "check" and "checks" in btn_text:
                            continue
                        if btn_text == variant or (len(variant) > 3 and variant in btn_text):
                            print(f"[{account_id}] -> {btn.text}", flush=True)
                            await msg.click(text=btn.text)
                            return True
        return False

    # 1. СТАРТ
    await client.send_message(bot, f"/start {REF_CODE}")
    await asyncio.sleep(2) 
    
    # Подписка
    msgs = await client.get_messages(bot, limit=3)
    for msg in msgs:
        if msg.buttons:
            for row in msg.buttons:
                for btn in row:
                    if btn.url and "t.me" in btn.url:
                        try:
                            ch = await client.get_entity(btn.url.split("t.me/")[-1])
                            await client(JoinChannelRequest(ch))
                        except: pass
                        
    await click_btn(["проверить", "check subscription"], delay=1)
    
    await client.send_message(bot, f"/start {REF_CODE}")
    await asyncio.sleep(2)

    # 2. СПИНЫ
    print(f"[{account_id}] Крутим спины...", flush=True)
    if await click_btn(["bonus spin", "бонус спин"], delay=1.5):
        await click_btn(["spin", "крутить", "spinning"], delay=2)
        await asyncio.sleep(3) 
        await click_btn(["claim", "забрать", "take"], delay=1.5)
        await click_btn(["spin", "крутить"], delay=2)
        await asyncio.sleep(3)

    # 3. ЗАПРАШИВАЕМ БАЛАНС
    print(f"[{account_id}] Проверяем баланс...", flush=True)
    await client.send_message(bot, "Баланс")
    await asyncio.sleep(2)
    
    current_balance = 0.0
    msgs_bal = await client.get_messages(bot, limit=3)
    for m in msgs_bal:
        if m.text:
            match_bal = re.search(r'[Бб]аланс:\s*([\d\.\,]+)|[Bb]alance:\s*([\d\.\,]+)', m.text)
            if match_bal:
                bal_str = (match_bal.group(1) or match_bal.group(2)).replace(',', '.')
                current_balance = float(bal_str)
                break

    acc = await db.get(Account, account_id)
    if acc: 
        acc.balance = current_balance
        await db.commit()

    # 4. СОЗДАНИЕ ЧЕКА
    if current_balance >= 0.1:
        print(f"[{account_id}] Баланс {current_balance}$. Идем в Чеки...", flush=True)
        
        await client.send_message(bot, f"/start {REF_CODE}")
        await asyncio.sleep(2)
        
        if await click_btn(["checks", "чеки"], delay=1.5):
            if await click_btn(["create check", "создать чек"], delay=1.5):
                
                # --- РЕНТГЕН КНОПОК ---
                print(f"[{account_id}] Ждем появления меню суммы...", flush=True)
                await asyncio.sleep(3)
                debug_msgs = await client.get_messages(bot, limit=3)
                for m in debug_msgs:
                    if m.buttons:
                        for row in m.buttons:
                            for btn in row:
                                print(f"[{account_id}] КНОПКА НА ЭКРАНЕ: '{btn.text}'", flush=True)
                # ----------------------
                
                if current_balance > 0.1:
                    print(f"[{account_id}] ДЖЕКПОТ! Чек на всё ({current_balance}$)", flush=True)
                    await click_btn(["max", "макс", "все"], delay=1.5) 
                else:
                    print(f"[{account_id}] Обычный чек на 0.1$", flush=True)
                    await click_btn(["0.1", "0,1", "min", "мин"], delay=1.5) 
                    
                await click_btn(["activation", "активаци", "1", "skip", "макс"], delay=1.5) 
                await click_btn(["copy", "копировать"], delay=2) 
                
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
                    print(f"[{account_id}] ОШИБКА: Баланс {current_balance}$, но чек не создан!", flush=True)
                    if acc:
                        acc.status = AccountStatus.ERROR
                        acc.last_error = "Не удалось скопировать чек"
                    await db.commit()
    else:
        print(f"[{account_id}] Баланс {current_balance}$. Создавать нечего, пропуск.", flush=True)
        if acc: 
            acc.status = AccountStatus.CHECKED
            await db.commit()