import random
import asyncio
from telethon.tl.functions.account import UpdateProfileRequest

RUSSIAN_NAMES = [
    ("Иван", "Иванов"), ("Алексей", "Смирнов"), ("Дмитрий", "Кузнецов"),
    ("Сергей", "Попов"), ("Андрей", "Васильев"), ("Анна", "Иванова"),
    ("Мария", "Смирнова"), ("Елена", "Кузнецова"), ("Ольга", "Попова"),
    ("Татьяна", "Васильева"), ("Максим", "Петров"), ("Евгений", "Соколов"),
    ("Никита", "Михайлов"), ("Артем", "Новиков"), ("Александр", "Федоров")
]

async def randomize_profile(client):
    first_name, last_name = random.choice(RUSSIAN_NAMES)
    try:
        await client(UpdateProfileRequest(
            first_name=first_name,
            last_name=last_name,
            about="" # Очищает описание
        ))
        print(f"   👤 Профиль обновлен: {first_name} {last_name}", flush=True)
        await asyncio.sleep(2)
        return True
    except Exception as e:
        print(f"   ❌ Ошибка смены профиля: {e}", flush=True)
        return False