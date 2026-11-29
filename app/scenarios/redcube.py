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

    # Разблокировка
    try:
        await client(UnblockRequest(id=bot))
    except Exception:
        pass 

    # Умный кликер (ищет кнопки в последних 5 сообщениях, предпочитая новые)
    async def click_btn(text_variants, delay=2.0, retries=3):
        for attempt in range(retries):
            await asyncio.sleep(delay)
            msgs = await client.get_messages(bot, limit=5)
            
            for msg in msgs:
                if not msg.buttons: continue
                for row in msg.buttons:
                    for btn in row:
                        btn_text = btn.text.lower()
                        
                        for variant in text_variants:
                            if variant in btn_text:
                                print(f"[{account_id}] -> {btn.text}", flush=True)
                                await msg.click(text=btn.text)
                                return True
                                
            print(f"[{account_id}] Не найдено {text_variants} (попытка {attempt+1}/{retries})...", flush=True)
        return False

    # 1. СТАРТ
    await client.send_message(bot, f"/start {REF_CODE}")
    await asyncio.sleep(3) 
    
    # Подписка (если есть)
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
                        
    await click_btn(["проверить", "check subscription"], delay=1)
    
    # Возвращаем главное меню
    await client.send_message(bot, f"/start {REF_CODE}")
    await asyncio.sleep(3)

    # 2. БОНУС СПИН
    print(f"[{account_id}] Крутим спины...", flush=True)
    if await click_btn(["бонус спин"], delay=2):
        # Первый спин
        await click_btn(["крутить"], delay=2)
        await asyncio.sleep(3) # Ждем анимацию
        await click_btn(["забрать спин", "крутить"], delay=2)
        # Второй спин
        await click_btn(["крутить"], delay=2)
        await asyncio.sleep(3)

    # 3. ЗАПРАШИВАЕМ БАЛАНС (пишем текстом в чат)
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
        
        # ОБЯЗАТЕЛЬНО возвращаем меню через /start, иначе кнопки "Чеки" нет!
        await client.send_message(bot, f"/start {REF_CODE}")
        await asyncio.sleep(3)
        
        if await click_btn(["чеки"], delay=2):
            if await click_btn(["создать чек"], delay=2):
                
                if current_balance > 0.1:
                    print(f"[{account_id}] ДЖЕКПОТ! Чек на всё ({current_balance}$)", flush=True)
                    await click_btn(["макс"], delay=2) 
                else:
                    print(f"[{account_id}] Обычный чек на 0.1$", flush=True)
                    await click_btn(["мин"], delay=2) 
                    
                # Экран выбора активаций
                await click_btn(["пропустить", "1"], delay=2) 
                
                # Копируем
                await click_btn(["копировать"], delay=3) 
                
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
                print(f"[{account_id}] ОШИБКА: Не найдена кнопка 'Создать чек'", flush=True)
                if acc:
                    acc.status = AccountStatus.ERROR
                    acc.last_error = "Не найдена кнопка Создать чек"
                await db.commit()
        else:
            print(f"[{account_id}] ОШИБКА: Не найдена кнопка 'Чеки'", flush=True)
            if acc:
                acc.status = AccountStatus.ERROR
                acc.last_error = "Не найдена кнопка Чеки"
            await db.commit()
    else:
        print(f"[{account_id}] Баланс {current_balance}$. Создавать нечего, пропуск.", flush=True)
        if acc: 
            acc.status = AccountStatus.CHECKED
            await db.commit()