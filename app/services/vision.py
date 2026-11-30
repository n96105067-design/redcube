import os
import re
import google.generativeai as genai

# Настройка Gemini
genai.configure(api_key=os.environ.get("GEMINI_API_KEY"))
vision_model = genai.GenerativeModel('gemini-1.5-flash')

async def solve_captcha(image_bytes):
    """Отправляет картинку в Gemini и просит решить пример"""
    try:
        prompt = "На картинке капча. Прочитай текст, реши математический пример и напиши ТОЛЬКО итоговое число цифрами. Ничего больше не пиши."
        response = vision_model.generate_content([
            prompt,
            {'mime_type': 'image/jpeg', 'data': image_bytes}
        ])
        # Очищаем ответ от лишних пробелов и символов
        answer = re.sub(r'[^\d-]', '', response.text.strip())
        return answer
    except Exception as e:
        print(f"Ошибка Gemini: {e}", flush=True)
        return None