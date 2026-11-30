import os
import re
import asyncio
from google import genai
from google.genai import types

# Явно указываем стабильный API v1, чтобы избежать ошибок 404 на v1beta
client = genai.Client(http_options=types.HttpOptions(api_version='v1'))

async def solve_captcha(image_bytes):
    prompt = "На картинке капча. Прочитай текст, реши математический пример и напиши ТОЛЬКО итоговое число цифрами. Ничего больше не пиши."
    
    # Актуальная модель, которая точно поддерживает изображения
    model_name = "gemini-4-hydrogen"
    
    for attempt in range(3):
        try:
            response = await client.aio.models.generate_content(
                model=model_name,
                contents=[
                    types.Part.from_bytes(data=image_bytes, mime_type='image/jpeg'),
                    prompt
                ]
            )
            # Очищаем ответ от лишних символов
            answer = re.sub(r'[^\d-]', '', response.text.strip())
            return answer
            
        except Exception as e:
            print(f"Ошибка Gemini (попытка {attempt+1}/3): {e}", flush=True)
            if attempt < 2:
                print("Ждем 5 секунд и пробуем снова...", flush=True)
                await asyncio.sleep(5)
            else:
                print("Все 3 попытки провалились.", flush=True)
                return None