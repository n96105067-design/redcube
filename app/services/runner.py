async def process_queue(accounts_list: list, bot_name: str):
    total = len(accounts_list)
    print(f"=== ЗАПУСК {bot_name} ({total} шт) В 3 ПОТОКА ===", flush=True)
    
    sem = asyncio.Semaphore(3) # По 3 аккаунта одновременно

    async def worker(acc_id, sess):
        async with sem:
            await run_single_account(acc_id, sess, bot_name)
            await asyncio.sleep(random.randint(5, 10)) # Небольшая пауза перед следующим в этом потоке

    tasks = [worker(acc_id, sess) for acc_id, sess in accounts_list]
    await asyncio.gather(*tasks)
    
    print(f"=== ОЧЕРЕДЬ ЗАВЕРШЕНА ===", flush=True)