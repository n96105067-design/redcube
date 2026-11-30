import asyncio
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
    except Exception:
        pass

    print(f"[{account_id}] Отправка /start {REF_CODE}...", flush=True)
    await client.send_message(BOT_USERNAME, f"/start {REF_CODE}")
    await asyncio.sleep(4)

    # Подписка
    msgs = await client.get_messages(BOT_USERNAME, limit=5)
    for msg in msgs:
        if msg.buttons:
            for row in msg.buttons:
                for btn in row:
                    if btn.url:
                        try:
                            if "joinchat" in btn.url or "+" in btn.url:
                                await client(ImportChatInviteRequest(btn.url.split("/")[-1].replace("+", "")))
                            else:
                                channel = await client.get_entity(btn.url.split("/")[-1])
                                await client(JoinChannelRequest(channel))
                            print(f"[{account_id}] ✅ Подписка на {btn.url}", flush=True)
                        except Exception:
                            pass
                        await asyncio.sleep(1)

    print(f"[{account_id}] Запрос капчи...", flush=True)
    await client.send_message(BOT_USERNAME, f"/start {REF_CODE}")
    await asyncio.sleep(4)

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
    
    answer = await solve_captcha(img_bytes)
    if not answer:
        print(f"[{account_id}] ❌ Не удалось распознать", flush=True)
        return

    # ОТПРАВЛЯЕМ РЕПЛАЕМ
    print(f"[{account_id}] Отправка ответа '{answer}' реплаем...", flush=True)
    await client.send_message(BOT_USERNAME, answer, reply_to=captcha_msg.id)
    await asyncio.sleep(5)

    # ПРОВЕРКА
    final_msgs = await client.get_messages(BOT_USERNAME, limit=3)
    print(f"\n=== [{account_id}] ДАМП ОТВЕТОВ БОТА ===", flush=True)
    is_success = False
    for i, msg in enumerate(final_msgs):
        text = msg.text or "[Медиа]"
        print(f"MSG {i+1}: {text}", flush=True)
        if "неверный ответ" in text.lower():
            is_success = False
        elif "добро пожаловать" in text.lower() or "баланс" in text.lower() or "профиль" in text.lower():
            is_success = True
    print("=====================================\n", flush=True)

    if db:
        acc = await db.get(Account, account_id)
        if acc:
            if is_success:
                print(f"[{account_id}] ✅ КАПЧА ПРОЙДЕНА!", flush=True)
                acc.status = AccountStatus.CHECKED
            else:
                print(f"[{account_id}] ❌ КАПЧА НЕ ПРОЙДЕНА.", flush=True)
                acc.status = AccountStatus.ERROR
                acc.last_error = "Неверный ответ на капчу"
        await db.commit()