import asyncio
import random
from app.services.tg_client import get_tg_client
from app.models import Account, AccountStatus
from app.database import get_session_factory
from app.scenarios.redcube import run_redcube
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

            # ВЫБОР СЦЕНАРИЯ
            if bot_name == "redcube":
                await run_redcube(account_id, client, db)
            else:
                print(f"Бот {bot_name} пока не написан")

            # ОЧИСТКА ПОСЛЕ РАБОТЫ
            try:
                bot = await client.get_entity("redcubebetbot")
                await client(BlockRequest(id=bot))
                await client.delete_dialog(bot)
            except: pass

            async for dialog in client.iter_dialogs(limit=20):
                if dialog.entity.id in [777000, 42777] or (isinstance(dialog.entity, User) and dialog.entity.is_self):
                    continue
                try:
                    if dialog.is_channel: await client(LeaveChannelRequest(dialog.entity))
                    else: await client.delete_dialog(dialog.entity)
                except: pass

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
    print(f"=== ЗАПУСК {bot_name} ({len(accounts_list)} шт) ===", flush=True)
    semaphore = asyncio.Semaphore(3) # По 3 аккаунта одновременно

    async def sem_task(acc_id, session_enc):
        async with semaphore:
            await run_single_account(acc_id, session_enc, bot_name)
            await asyncio.sleep(2) 

    tasks = [sem_task(acc_id, sess) for acc_id, sess in accounts_list]
    await asyncio.gather(*tasks)