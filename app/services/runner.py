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
    client = None
    
    async with session_factory() as db:
        try:
            try:
                client = get_tg_client(encrypted_session)
                await client.connect()
            except Exception as e:
                print(f"!!! [{account_id}] ОШИБКА СЕССИИ: {e}", flush=True)
                acc = await db.get(Account, account_id)
                if acc:
                    acc.status = AccountStatus.ERROR
                    acc.last_error = "Битая сессия"
                await db.commit()
                return
                
            if not await client.is_user_authorized():
                raise Exception("Сессия мертва")
                
            acc = await db.get(Account, account_id)
            if acc: 
                if acc.status == AccountStatus.COLLECTOR:
                    print(f"!!! [{account_id}] Это аккаунт-кассир, пропускаем.", flush=True)
                    return
                acc.status = AccountStatus.ACTIVE
                await db.commit()

            # --- СМЕНА ПРОФИЛЯ ТОЛЬКО ДЛЯ UGS И ЦЕПОЧКИ ---
            if bot_name in ["bot2", "chain"]:
                print(f"[{account_id}] Смена профиля...", flush=True)
                await randomize_profile(client)
            # -----------------------------------------------

            # Сценарии
            if bot_name == "chain":
                await run_redcube(account_id, client, db)
                await asyncio.sleep(15)
                await run_bot2(account_id, client, db)
            elif bot_name == "redcube":
                await run_redcube(account_id, client, db)
            elif bot_name == "bot2":
                await run_bot2(account_id, client, db)

            # Очистка
            print(f"[{account_id}] Очистка...", flush=True)
            async for dialog in client.iter_dialogs(limit=100):
                if dialog.entity.id in [777000, 42777] or (isinstance(dialog.entity, User) and dialog.entity.is_self):
                    continue
                try:
                    if isinstance(dialog.entity, User) and dialog.entity.bot:
                        await client(BlockRequest(id=dialog.entity))
                        await client.delete_dialog(dialog.entity)
                    elif dialog.is_channel:
                        await client(LeaveChannelRequest(dialog.entity))
                    else:
                        await client.delete_dialog(dialog.entity)
                except Exception:
                    pass

            print(f"[{account_id}] ГОТОВО.", flush=True)

        except Exception as e:
            print(f"!!! [{account_id}] ОШИБКА: {e}", flush=True)
            acc = await db.get(Account, account_id)
            if acc:
                acc.status = AccountStatus.ERROR
                acc.last_error = str(e)
            await db.commit()
        finally:
            if client is not None:
                try:
                    await client.disconnect()
                except:
                    pass

async def process_queue(accounts_list: list, bot_name: str):
    total = len(accounts_list)
    print(f"=== ЗАПУСК {bot_name} ({total} шт) В 3 ПОТОКА ===", flush=True)
    
    sem = asyncio.Semaphore(3)

    async def worker(acc_id, sess):
        async with sem:
            await run_single_account(acc_id, sess, bot_name)
            await asyncio.sleep(random.randint(5, 10))

    tasks = [worker(acc_id, sess) for acc_id, sess in accounts_list]
    await asyncio.gather(*tasks)
    
    print(f"=== ОЧЕРЕДЬ ЗАВЕРШЕНА ===", flush=True)