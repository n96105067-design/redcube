import asyncio
import re
from telethon.tl.functions.channels import JoinChannelRequest
from app.models import Account, AccountStatus, Check, CheckStatus

REF_CODE = "U1328914700"

async def run_redcube(account_id: int, client, db):
    print(f"=== [{account_id}] СЦЕНАРИЙ REDCUBE ===", flush=True)
    
    bot = await client.get_entity("redcubebetbot")

    async def click_btn(text_variants):
        for _ in range(10): 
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
            await asyncio.sleep(0.5)
        return False

    # 1. СТАРТ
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
    await asyncio.sleep(2)

    # 2. СПИНЫ
    print(f"[{account_id}] Крутим спины...", flush=True)
    if await click_btn(["bonus spin", "бонус спин"]):
        await click_btn(["spin", "крутить"])
        await asyncio.sleep(2.5) 
        await click_btn(["claim", "забрать", "take"])
        await click_btn(["spin", "крутить"])
        await asyncio.sleep(2.5)

    # 3. ПРОВЕРКА БАЛАНСА
    print(f"[{account_id}] Проверяем баланс...", flush=True)
    await client.send_message(bot, f"/start {REF_CODE}")
    await asyncio.sleep(2)
    
    current_balance = 0.0
    msgs_bal = await client.get_messages(bot, limit=3)
    for m in msgs_bal:
        if m.text:
            match_bal = re.search(r'[Бб]аланс:\s*([\d\.]+)|[Bb]alance:\s*([\d\.]+)', m.text)
            if match_bal:
                bal_val = match_bal.group(1) or match_bal.group(2)
                current_balance = float(bal_val)
                break

    acc = await db.get(Account, account_id)
    if acc: 
        acc.balance = current_balance
        await db.commit()

    # 4. СОЗДАНИЕ ЧЕКА (Если баланс 0.1 или больше)
    if current_balance >= 0.1:
        print(f"[{account_id}] Баланс {current_balance}$. Идем в Чеки...", flush=True)
        
        if await click_btn(["checks", "чеки"]):
            await click_btn(["create check", "создать чек"])
            
            # Если баланс БОЛЬШЕ 0.1 - это джекпот, жмем Макс. Если ровно 0.1 - жмем 0.1
            if current_balance > 0.1:
                print(f"[{account_id}] ДЖЕКПОТ! Делаем чек на весь баланс ({current_balance}$)", flush=True)
                await click_btn(["max", "макс"]) 
            else:
                print(f"[{account_id}] Обычный чек на 0.1$", flush=True)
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
                print(f"[{account_id}] ЧЕК СОЗДАН: {check_link}", flush=True)
                new_check = Check(account_id=account_id, amount_usd=current_balance, activations=1, link=check_link, status=CheckStatus.CREATED)
                db.add(new_check)
                if acc: acc.status = AccountStatus.CHECKED
                await db.commit()
    else:
        # Если проиграл всё (баланс 0), просто ставим статус checked
        print(f"[{account_id}] Баланс {current_balance}$. Создавать нечего, пропускаем.", flush=True)
        if acc: 
            acc.status = AccountStatus.CHECKED
        await db.commit()