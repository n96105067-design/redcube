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
    try:
        bot = await client.get_entity(BOT_USERNAME)
        await client(UnblockRequest(id=bot))
    except Exception as e:
        print(f"[{account_id}] Ошибка доступа к боту: {e}", flush=True)
        return

    # 1. СТАРТ ПО РЕФКЕ
    print(f"[{account_id}] Отправка /start {REF_CODE}...", flush=True)
    await client.send_message(bot, f"/start {REF_CODE}")
    await asyncio.sleep(3)

    # 2. ПОДПИСКА НА КАНАЛЫ И ЧАТЫ
    print(f"[{account_id}] Поиск кнопок подписки...", flush=True)
    msgs = await client.get_messages(bot, limit=5)
    for msg in msgs:
        if not msg.buttons:
            continue
        for row in msg.buttons:
            for btn in row:
                if btn.url:
                    url = btn.url
                    print(f"[{account_id}] Найдена ссылка: {url}", flush=True)
                    try:
                        if "joinchat" in url or "+" in url:
                            # Приватный чат (invite link)
                            hash_part = url.split("/")[-1].replace("+", "")
                            await client(ImportChatInviteRequest(hash_part))
                        else:
                            # Публичный канал или чат
                            username = url.split("/")[-1]
                            channel = await client.get_entity(username)
                            await client(JoinChannelRequest(channel))
                        print(f"[{account_id}] ✅ Подписка успешна: {url}", flush=True)
                    except Exception as e:
                        print(f"[{account_id}] ⚠️ Ошибка подписки: {e}", flush=True)
                    await asyncio.sleep(1)

    # После подписки отправляем /start, чтобы обновить меню и получить капчу
    print(f"[{account_id}] Повторный /start для получения капчи...", flush=True)
    await client.send_message(bot, f"/start {REF_CODE}")
    await asyncio.sleep(3)

    # 3. ПОИСК И РЕШЕНИЕ КАПЧИ
    print(f"[{account_id}] Поиск капчи...", flush=True)
    msgs = await client.get_messages(bot, limit=5)
    captcha_msg = None
    for msg in msgs:
        if msg.photo:
            captcha_msg = msg
            break

    if not captcha_msg:
        print(f"[{account_id}] ❌ Капча не найдена (возможно, уже пройдена)", flush=True)
        return

    print(f"[{account_id}] Скачивание капчи...", flush=True)
    img_bytes = await captcha_msg.download_media(bytes)
    
    print(f"[{account_id}] Распознавание капчи через Gemini...", flush=True)
    answer = await solve_captcha(img_bytes)
    
    if not answer:
        print(f"[{account_id}] ❌ Не удалось распознать капчу", flush=True)
        return

    print(f"[{account_id}] Ответ на капчу: {answer}", flush=True)
    await client.send_message(bot, answer)
    await asyncio.sleep(3)

    # 4. ПРОВЕРКА УСПЕХА
    final_msgs = await client.get_messages(bot, limit=1)
    if final_msgs:
        text = final_msgs[0].text or ""
        print(f"[{account_id}] Ответ бота: {text[:60]}...", flush=True)
        if "неверный" in text.lower() or "ошибка" in text.lower() or "неправильно" in text.lower():
            print(f"[{account_id}] ❌ Капча решена неверно", flush=True)
            if db:
                acc = await db.get(Account, account_id)
                if acc:
                    acc.status = AccountStatus.ERROR
                    acc.last_error = "Капча решена неверно"
                await db.commit()
        else:
            print(f"[{account_id}] ✅ Сценарий GameUGS завершен", flush=True)
            if db:
                acc = await db.get(Account, account_id)
                if acc:
                    acc.status = AccountStatus.CHECKED
                await db.commit()