import os
import re
import asyncio
from google import genai
from google.genai import types

client = genai.Client()

async def solve_captcha(image_bytes):
    prompt = "На картинке капча. Прочитай текст, реши математический пример и напиши ТОЛЬКО итоговое число цифрами. Ничего больше не пиши."
    
    # Используем актуальное название модели
    model_name = "gemini-3.8-flash"
    
    for attempt in range(3):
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
            print(f"Ошибка Gemini (попытка {attempt+1}/3): {e}", flush=True)
            if attempt < 2:
                await asyncio.sleep(3)
            else:
                return None