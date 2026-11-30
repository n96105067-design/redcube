import os
import re
import asyncio
from google import genai
from google.genai import types

client = genai.Client()

async def solve_captcha(image_bytes):
    prompt = "На картинке капча. Прочитай текст, реши математический пример и напиши ТОЛЬКО итоговое число цифрами. Ничего больше не пиши."
    
    # Используем стабильную 1.5-flash
    model_name = "gemini-1.5-flash"
    
    for attempt in range(5): # Делаем 5 попыток
        try:
            response = await client.aio.models.generate_content(
                model=model_name,
                contents=[
                    types.Part.from_bytes(data=image_bytes, mime_type='image/jpeg'),
                    prompt
                ]
            )
            answer = re.sub(r'[^\d-]', '', response.text.strip())
            return answer
        except Exception as e:
            print(f"Ошибка Gemini (попытка {attempt+1}/5): {e}", flush=True)
            if attempt < 4:
                print("Ждем 10 секунд...", flush=True)
                await asyncio.sleep(10) # Увеличили паузу
            else:
                print("Все 5 попыток провалились.", flush=True)
                return None