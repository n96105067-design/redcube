import os
import re
import asyncio
from google import genai
from google.genai import types

client = genai.Client()

async def solve_captcha(image_bytes):
    """Отправляет картинку в Gemini, делая до 5 попыток при ошибках"""
    prompt = "На картинке капча. Прочитай текст, реши математический пример и напиши ТОЛЬКО итоговое число цифрами. Ничего больше не пиши."
    
    # Пробуем 5 раз с паузой в 5 секунд
    for attempt in range(5):
        try:
            response = await client.aio.models.generate_content(
                model='gemini-2.0-flash', # <--- СМЕНИЛИ МОДЕЛЬ НА БОЛЕЕ СТАБИЛЬНУЮ
                contents=[
                    types.Part.from_bytes(data=image_bytes, mime_type='image/jpeg'),
                    prompt
                ]
            )
            answer = re.sub(r'[^\d-]', '', response.text.strip())
            return answer
            
        except Exception as e:
            print(f"Ошибка Gemini (попытка {attempt+1}/5): {e}", flush=True)
            if attempt < 4: # Если это не последняя попытка
                print("Ждем 5 секунд и пробуем снова...", flush=True)
                await asyncio.sleep(5)
            else:
                print("Все 5 попыток провалились. Google окончательно лег.", flush=True)
                return None