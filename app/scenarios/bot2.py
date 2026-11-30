import asyncio
import re
from telethon.tl.functions.channels import JoinChannelRequest
from telethon.tl.functions.messages import ImportChatInviteRequest
from telethon.tl.functions.contacts import UnblockRequest
from app.services.vision import solve_captcha
from app.models import Account, AccountStatus

BOT_USERNAME = "GameUGSbot"
REF_CODE = "427827903"

async def run_bot2(account_id: int, client, db):
    print(f"=== [{account_id}] СЦЕНАРИЙ BOT2 (GameUGS) ===", flush=True)
    
    # 1. РАЗБЛОКИРОВКА
    try:
        bot = await client.get_entity(BOT_USERNAME)
        await client(UnblockRequest(id=bot))
    except Exception:
        pass

    # 2. СТАРТ ПО РЕФКЕ
    print(f"[{account_id}] Отправка /start {REF_CODE}...", flush=True)
    try:
        await client.send_message(BOT_USERNAME, f"/start {REF_CODE}")
    except Exception as e:
        print(f"[{account_id}] ❌ НЕ УДАЛОСЬ ОТПРАВИТЬ СТАРТ: {e}", flush=True)
        return 
        
    await asyncio.sleep(4)

    # 3. ПОДПИСКА
    print(f"[{account_id}] Поиск кнопок подписки...", flush=True)
    msgs = await client.get_messages(BOT_USERNAME, limit=5)
    for msg in msgs:
        if not msg.buttons:
            continue
        for row in msg.buttons:
            for btn in row:
                if btn.url:
                    url = btn.url
                    print(f"[{account_id}] Ссылка: {url}", flush=True)
                    try:
                        if "joinchat" in url or "+" in url:
                            hash_part = url.split("/")[-1].replace("+", "")
                            await client(ImportChatInviteRequest(hash_part))
                        else:
                            username = url.split("/")[-1]
                            channel = await client.get_entity(username)
                            await client(JoinChannelRequest(channel))
                        print(f"[{account_id}] ✅ Подписка успешна", flush=True)
                    except Exception as e:
                        print(f"[{account_id}] ⚠️ Ошибка подписки: {e}", flush=True)
                    await asyncio.sleep(1)

    # 4. ПОЛУЧАЕМ КАПЧУ
    print(f"[{account_id}] Повторный /start для получения капчи...", flush=True)
    await client.send_message(BOT_USERNAME, f"/start {REF_CODE}")
    await asyncio.sleep(4)

    # 5. РЕШЕНИЕ КАПЧИ
    print(f"[{account_id}] Поиск капчи...", flush=True)
    msgs = await client.get_messages(BOT_USERNAME, limit=10)
    captcha_msg = None
    for msg in msgs:
        if msg.photo:
            captcha_msg = msg
            break

    if not captcha_msg:
        print(f"[{account_id}] ❌ Капча не найдена", flush=True)
        return

    print(f"[{account_id}] Скачивание капчи...", flush=True)
    img_bytes = await captcha_msg.download_media(bytes)
    
    print(f"[{account_id}] Распознавание...", flush=True)
    answer = await solve_captcha(img_bytes)
    
    if not answer:
        print(f"[{account_id}] ❌ Не удалось распознать капчу", flush=True)
        return

    print(f"[{account_id}] Отправка ответа: {answer}", flush=True)
    await client.send_message(BOT_USERNAME, answer)
    await asyncio.sleep(4)

    # --- ПОЛНЫЙ ДАМП ВСЕХ СООБЩЕНИЙ ОТ БОТА ---
    print(f"\n=== [{account_id}] ДАМП ПОСЛЕДНИХ СООБЩЕНИЙ ОТ БОТА ===", flush=True)
    final_msgs = await client.get_messages(BOT_USERNAME, limit=5)
    
    is_success = False
    is_fail = False
    
    for i, msg in enumerate(final_msgs):
        text = msg.text or "[Медиа/Кнопки без текста]"
        print(f"MSG {i+1}: {text}", flush=True)
        
        # Проверяем на признаки успеха или провала
        lower_text = text.lower()
        if any(word in lower_text for word in ["неверный", "ошибка", "неправильно", "попробуй", "капча"]):
            is_fail = True
        if any(word in lower_text for word in ["добро пожаловать", "баланс", "профиль", "меню", "играть"]):
            is_success = True

    print(f"===============================================\n", flush=True)

    # 6. СТАТУС
    if db:
        acc = await db.get(Account, account_id)
        if acc:
            if is_fail and not is_success:
                print(f"[{account_id}] ❌ Капча НЕ ПРОЙДЕНА (бот пишет про ошибку)", flush=True)
                acc.status = AccountStatus.ERROR
                acc.last_error = "Капча не пройдена"
            elif is_success:
                print(f"[{account_id}] ✅ Капча ПРОЙДЕНА (бот выдал меню)", flush=True)
                acc.status = AccountStatus.CHECKED
            else:
                print(f"[{account_id}] ❓ Статус неизвестен (нет явных признаков успеха/провала)", flush=True)
                acc.status = AccountStatus.ERROR
                acc.last_error = "Неизвестный ответ бота после капчи"
        await db.commit()