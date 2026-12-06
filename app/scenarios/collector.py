import asyncio
import re
from telethon.tl.functions.contacts import UnblockRequest
from app.models import Account, AccountStatus, Check, CheckStatus

BOT_USERNAME = "redcubebetuize6bot" 
REF_CODE = "U1328914700"

async def run_collector(account_id: int, client, db, links_list: list):
    print(f"=== [{account_id}] СБОРЩИК ЧЕКОВ ===", flush=True)
    
    try:
        await client.connect()
        if not await client.is_user_authorized():
            raise Exception("Сессия мертва")
        bot = await client.get_entity(BOT_USERNAME)
        await client(UnblockRequest(id=bot))
    except Exception as e:
        print(f"!!! [{account_id}] Ошибка подключения: {e}", flush=True)
        return

    await client.send_message(bot, f"/start {REF_CODE}")
    await asyncio.sleep(3)

    # Активация чеков через диплинк-хэш
    max_checks = min(len(links_list), 10) # Берем 10 чеков для теста
    for i, link in enumerate(links_list[:max_checks]):
        print(f"[{account_id}] Активация чека {i+1}/{max_checks}...", flush=True)
        
        # Вытаскиваем хэш из ссылки (все, что после start=)
        match = re.search(r'start=([a-zA-Z0-9_]+)', link)
        if match:
            check_hash = match.group(1)
            # Отправляем команду /start с хэшем
            await client.send_message(bot, f"/start {check_hash}")
            await asyncio.sleep(5)
        else:
            print(f"[{account_id}] Неверный формат ссылки: {link}", flush=True)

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

    # Создание мульти-чека
    if current_balance >= 0.1:
        activations = int(current_balance / 0.1)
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
                
                # Пропускаем выбор активаций (1 шт по умолчанию)
                await click_btn(["skip", "пропустить"])
                await click_btn(["copy", "копировать"]) 
                
                final_msgs = await client.get_messages(bot, limit=5)
                check_link = None
                for msg in final_msgs:
                    text = msg.text or ""
                    match = re.search(r'(https://t\.me/redcubebetuize6bot\?start=[a-zA-Z0-9_]+)', text)
                    if match: check_link = match.group(1); break

                if check_link:
                    print(f"[{account_id}] ЧЕК СОЗДАН: {check_link}", flush=True)
                    new_check = Check(account_id=account_id, amount_usd=current_balance, activations=1, link=check_link, status=CheckStatus.CREATED)
                    db.add(new_check)
                    if acc: 
                        acc.status = AccountStatus.CHECKED
                        acc.balance = 0.0
                    await db.commit()
                else:
                    print(f"[{account_id}] ОШИБКА: Ссылка не найдена!", flush=True)
    else:
        print(f"[{account_id}] Баланс {current_balance}$. Создавать нечего.", flush=True)
        if acc: 
            acc.status = AccountStatus.ERROR
            acc.last_error = "Нет баланса после сбора чеков"
        await db.commit()
        
    await client.disconnect()