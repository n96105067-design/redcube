import asyncio
import random
from app.services.tg_client import get_tg_client
from app.models import Account, AccountStatus
from app.database import get_session_factory
from app.scenarios.redcube import run_redcube
from app.scenarios.bot2 import run_bot2
from app.services.profile import randomize_profile
from telethon.tl.functions.contacts import BlockRequest
from telethon.tl.functions.channels import LeaveChannelRequest
from telethon.tl.types import User

async def run_single_account(account_id: int, encrypted_session: str, bot_name: str = "redcube"):
    session_factory = get_session_factory()
    async with session_factory() as db:
        try:
            client = get_tg_client(encrypted_session)
            await client.connect()
            if not await client.is_user_authorized():
                raise Exception("Сессия мертва")
                
            acc = await db.get(Account, account_id)
            if acc: acc.status = AccountStatus.ACTIVE; await db.commit()

            # 1. СМЕНА ПРОФИЛЯ
            print(f"[{account_id}] Смена профиля...", flush=True)
            await randomize_profile(client)

            # 2. ВЫПОЛНЕНИЕ СЦЕНАРИЕВ
            if bot_name == "chain":
                print(f"[{account_id}] Запуск RedCube...", flush=True)
                await run_redcube(account_id, client, db)
                print(f"[{account_id}] Пауза 15 сек перед Bot2...", flush=True)
                await asyncio.sleep(15)
                print(f"[{account_id}] Запуск Bot2...", flush=True)
                await run_bot2(account_id, client, db)
            elif bot_name == "redcube":
                await run_redcube(account_id, client, db)
            elif bot_name == "bot2":
                await run_bot2(account_id, client, db)

            # --- ЖЕСТКАЯ ОЧИСТКА ---
            print(f"[{account_id}] Тотальная очистка аккаунта...", flush=True)
            
            # Берем больше диалогов, чтобы точно все почистить
            async for dialog in client.iter_dialogs(limit=100):
                # Оставляем только служебные сообщения Telegram (коды) и Избранное
                if dialog.entity.id in [777000, 42777] or (isinstance(dialog.entity, User) and dialog.entity.is_self):
                    continue
                
                try:
                    if isinstance(dialog.entity, User) and dialog.entity.bot:
                        # Если это БОТ - Блокируем и удаляем
                        await client(BlockRequest(id=dialog.entity))
                        await client.delete_dialog(dialog.entity)
                        print(f"[{account_id}] Бот заблокирован и удален: {dialog.name}", flush=True)
                    elif dialog.is_channel:
                        # Если это КАНАЛ или ГРУППА - Выходим
                        await client(LeaveChannelRequest(dialog.entity))
                        print(f"[{account_id}] Вышел из канала: {dialog.name}", flush=True)
                    else:
                        # Обычные чаты с людьми - просто удаляем
                        await client.delete_dialog(dialog.entity)
                except Exception as e:
                    pass # Пропускаем, если не удалось

            print(f"[{account_id}] Аккаунт чист. ГОТОВО.", flush=True)

        except Exception as e:
            print(f"!!! [{account_id}] ОШИБКА: {e}", flush=True)
            acc = await db.get(Account, account_id)
            if acc:
                acc.status = AccountStatus.ERROR
                acc.last_error = str(e)
            await db.commit()
        finally:
            await client.disconnect()

async def process_queue(accounts_list: list, bot_name: str):
    total = len(accounts_list)
    print(f"=== ЗАПУСК {bot_name} ({total} шт) В 1 ПОТОК ===", flush=True)
    
    for index, (acc_id, session_enc) in enumerate(accounts_list):
        print(f"--- АККАУНТ {index+1}/{total} (ID: {acc_id}) ---", flush=True)
        await run_single_account(acc_id, session_enc, bot_name)
        
        if index < total - 1:
            delay = random.randint(20, 40)
            print(f"--- ПАУЗА {delay} СЕК ПЕРЕД СЛЕДУЮЩИМ ---", flush=True)
            await asyncio.sleep(delay)
            
    print(f"=== ОЧЕРЕДЬ ЗАВЕРШЕНА ===", flush=True)