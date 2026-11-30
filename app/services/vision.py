import os
import re
import asyncio
from google import genai
from google.genai import types

client = genai.Client()

async def solve_captcha(image_bytes):
    """Отправляет картинку в Gemini, делая до 3 попыток при ошибках 503"""
    prompt = "На картинке капча. Прочитай текст, реши математический пример и напиши ТОЛЬКО итоговое число цифрами. Ничего больше не пиши."
    
    for attempt in range(3): # Делаем 3 попытки
        try:
            response = await client.aio.models.generate_content(
                model='gemini-3.8-flash',
                contents=[
                    types.Part.from_bytes(data=image_bytes, mime_type='image/jpeg'),
                    prompt
                ]
            )
            # Очищаем ответ от лишних пробелов и символов
            answer = re.sub(r'[^\d-]', '', response.text.strip())
            return answer
            
        except Exception as e:
            print(f"Ошибка Gemini (попытка {attempt+1}/3): {e}", flush=True)
            if attempt < 2: # Если это не последняя попытка
                print("Ждем 3 секунды и пробуем снова...", flush=True)
                await asyncio.sleep(3)
            else:
                print("Все 3 попытки провалились. Google реально лег.", flush=True)
                return None