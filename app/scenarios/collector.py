import asyncio
import re
from telethon.tl.functions.contacts import UnblockRequest
from app.models import Account, AccountStatus, Check, CheckStatus

BOT_USERNAME = "redcubebetuize6bot" 
REF_CODE = "U1328914700"

async def run_collector(account_id: int, client, db, links_list: list):
    print(f"=== [{account_id}] СБОРЩИК ЧЕКОВ ===", flush=True)
    
    try:
        bot = await client.get_entity(BOT_USERNAME)
        await client(UnblockRequest(id=bot))
    except Exception as e:
        print(f"!!! [{account_id}] Бот не найден: {e}", flush=True)
        return

    # 1. СТАРТ
    await client.send_message(bot, f"/start {REF_CODE}")
    await asyncio.sleep(2)

    # 2. АКТИВАЦИЯ ЧЕКОВ
    for i, link in enumerate(links_list):
        print(f"[{account_id}] Активация чека {i+1}/{len(links_list)}...", flush=True)
        # Отправляем саму ссылку в чат боту (это триггерит активацию)
        await client.send_message(bot, link)
        await asyncio.sleep(2) # Ждем, пока деньги упадут на баланс
        
        # Проверяем, не появилась ли ошибка "чек уже активирован"
        msgs = await client.get_messages(bot, limit=1)
        if msgs and msgs[0].text:
            if "уже активирован" in msgs[0].text.lower() or "ошибка" in msgs[0].text.lower():
                print(f"[{account_id}] Чек {i+1} не активирован (мертвый или уже использован)", flush=True)

    # 3. ПРОВЕРКА БАЛАНСА
    print(f"[{account_id}] Проверяем итоговый баланс...", flush=True)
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

    print(f"[{account_id}] Итоговый баланс: {current_balance}$", flush=True)
    
    acc = await db.get(Account, account_id)
    if acc: 
        acc.balance = current_balance
        await db.commit()

    # 4. СОЗДАНИЕ БОЛЬШОГО МУЛЬТИ-ЧЕКА
    if current_balance >= 0.1:
        activations = int(current_balance / 0.1)
        print(f"[{account_id}] Создаем мульти-чек на {activations} активаций...", flush=True)
        
        await client.send_message(bot, f"/start {REF_CODE}")
        await asyncio.sleep(2)
        
        # Ищем кнопки (русские и английские)
        async def click_btn(text_variants, delay=1.5):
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
                
                # Выбираем Максимум
                await click_btn(["max", "макс"]) 
                    
                # Вводим количество активаций
                print(f"[{account_id}] Вводим активаций: {activations}", flush=True)
                await client.send_message(bot, str(activations))
                await asyncio.sleep(2)
                
                # Ищем кнопку подтверждения
                await click_btn(["создать", "create", "подтвердить", "готово"])
                await click_btn(["copy", "копировать"]) 
                
                # Вытаскиваем ссылку
                final_msgs = await client.get_messages(bot, limit=5)
                check_link = None
                for msg in final_msgs:
                    text = msg.text or ""
                    match = re.search(r'(https://t\.me/redcubebetuize6bot\?start=[a-zA-Z0-9_]+)', text)
                    if match: check_link = match.group(1); break

                if check_link:
                    print(f"[{account_id}] МЕГА-ЧЕК СОЗДАН: {check_link}", flush=True)
                    # Сохраняем в базу
                    new_check = Check(account_id=account_id, amount_usd=current_balance, activations=activations, link=check_link, status=CheckStatus.CREATED)
                    db.add(new_check)
                    if acc: 
                        acc.status = AccountStatus.CHECKED
                        acc.balance = 0.0
                    await db.commit()
                else:
                    print(f"[{account_id}] ОШИБКА: Ссылка не найдена!", flush=True)