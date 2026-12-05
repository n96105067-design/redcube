import asyncio
import re
import random
from telethon.tl.functions.channels import JoinChannelRequest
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

    async def click_btn(text_variants, delay=None):
        wait_time = delay if delay else random.uniform(1.5, 3.0)
        await asyncio.sleep(wait_time)
        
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

    # 1. СТАРТ
    await client.send_message(bot, f"/start {REF_CODE}")
    await asyncio.sleep(random.uniform(3, 5))
    
    # Подписка
    msgs = await client.get_messages(bot, limit=5)
    for msg in msgs:
        if msg.buttons:
            for row in msg.buttons:
                for btn in row:
                    if btn.url and "t.me" in btn.url:
                        try:
                            ch = await client.get_entity(btn.url.split("t.me/")[-1])
                            await client(JoinChannelRequest(ch))
                        except: pass
                        
    await click_btn(["проверить", "check"], delay=random.uniform(2, 4))
    await client.send_message(bot, f"/start {REF_CODE}")
    await asyncio.sleep(random.uniform(3, 5))

    # 2. СПИНЫ (Исправлено)
    print(f"[{account_id}] Крутим спины...", flush=True)
    
    # Нажимаем Бонус спин
    if await click_btn(["bonus spin", "бонус спин"], delay=random.uniform(2, 4)):
        # Ждем появления кнопки Спин
        await asyncio.sleep(2) 
        
        # Крутим 1-й раз (с защитой от повторного нажатия Бонус спин)
        if await click_btn(["spin", "крутить"], delay=random.uniform(2, 4)):
            await asyncio.sleep(random.uniform(3, 5)) # Ждем анимацию
            await click_btn(["claim", "забрать"], delay=random.uniform(2, 4)) # Забираем
            
            # Крутим 2-й раз
            if await click_btn(["spin", "крутить"], delay=random.uniform(2, 4)):
                await asyncio.sleep(random.uniform(3, 5))

    # 3. БАЛАНС
    await client.send_message(bot, "Баланс")
    await asyncio.sleep(random.uniform(2, 4))
    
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
        await client.send_message(bot, f"/start {REF_CODE}")
        await asyncio.sleep(random.uniform(3, 5))
        
        if await click_btn(["checks", "чеки"], delay=random.uniform(2, 4)):
            await click_btn(["create check", "создать чек"], delay=random.uniform(2, 4))
            
            if current_balance > 0.1:
                await click_btn(["max", "макс"], delay=random.uniform(2, 4)) 
            else:
                await click_btn(["min", "мин"], delay=random.uniform(2, 4)) 
                
            await click_btn(["skip", "пропустить"], delay=random.uniform(2, 4)) 
            await click_btn(["copy", "копировать"], delay=random.uniform(2, 4)) 
            
            final_msgs = await client.get_messages(bot, limit=5)
            check_link = None
            for msg in final_msgs:
                text = msg.text or ""
                match = re.search(r'(https://t\.me/redcubebetuize6bot\?start=[a-zA-Z0-9_]+)', text)
                if match: check_link = match.group(1); break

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
        print(f"[{account_id}] Баланс {current_balance}$. Пропуск.", flush=True)
        if acc: 
            acc.status = AccountStatus.CHECKED
            await db.commit()