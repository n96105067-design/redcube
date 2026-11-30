import os
import re
from google import genai
from google.genai import types

# Инициализируем клиент. Он автоматически подхватит GEMINI_API_KEY из Render.
client = genai.Client()

async def solve_captcha(image_bytes):
    """Отправляет картинку в Gemini и просит решить пример"""
    try:
        prompt = "На картинке капча. Прочитай текст, реши математический пример и напиши ТОЛЬКО итоговое число цифрами. Ничего больше не пиши."
        
        response = await client.aio.models.generate_content(
            model='gemini-3.8-flash',  # <--- ОБНОВИЛИ МОДЕЛЬ
            contents=[
                types.Part.from_bytes(data=image_bytes, mime_type='image/jpeg'),
                prompt
            ]
        )
        # Очищаем ответ от лишних пробелов и символов
        answer = re.sub(r'[^\d-]', '', response.text.strip())
        return answer
    except Exception as e:
        print(f"Ошибка Gemini: {e}", flush=True)
        return None