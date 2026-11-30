import os
import base64
import httpx
import re

GROQ_API_KEY = os.environ.get("GROQ_API_KEY", "")

async def solve_captcha(image_bytes):
    if not GROQ_API_KEY:
        print("❌ ОШИБКА: Не указан GROQ_API_KEY!", flush=True)
        return None

    base64_image = base64.b64encode(image_bytes).decode('utf-8')
    
    # Жесткий промпт: просим проигнорировать шум и выдать только цифру
    prompt = (
        "На картинке математический пример на русском языке, на который нанесены линии-помехи. "
        "Проигнорируй линии. Прочитай слова, составь пример и реши его. "
        "Напиши ТОЛЬКО итоговое число цифрами. Никаких букв, объяснений или знаков препинания."
    )

    payload = {
        # Используем самую мощную 90b модель для зрения
        "model": "llama-3.2-90b-vision-preview",
        "messages": [
            {
                "role": "user",
                "content": [
                    {"type": "text", "text": prompt},
                    {"type": "image_url", "image_url": {"url": f"data:image/jpeg;base64,{base64_image}"}}
                ]
            }
        ],
        "temperature": 0.0, # Отключаем креативность, нужна точность
        "max_tokens": 20
    }

    headers = {"Authorization": f"Bearer {GROQ_API_KEY}", "Content-Type": "application/json"}

    try:
        async with httpx.AsyncClient() as client:
            response = await client.post("https://api.groq.com/openai/v1/chat/completions", json=payload, headers=headers, timeout=30.0)
            
            if response.status_code == 200:
                data = response.json()
                content = data['choices'][0]['message']['content'].strip()
                print(f"🤖 ИИ ответил сырым текстом: '{content}'", flush=True)
                
                # Оставляем только цифры и минус
                answer = re.sub(r'[^\d-]', '', content)
                return answer
            else:
                print(f"❌ Ошибка Groq ({response.status_code}): {response.text}", flush=True)
                return None
    except Exception as e:
        print(f"❌ Ошибка сети Groq: {e}", flush=True)
        return None