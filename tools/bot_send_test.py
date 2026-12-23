import os
import requests
from dotenv import load_dotenv

load_dotenv() # читает .env и кладет в os.environ

TOKEN = os.getenv("TELEGRAM_TOKEN")
CHAT_ID = os.getenv("TELEGRAM_CHAT_ID")

if not TOKEN or not CHAT_ID:
    print("Ошибка: не заданы TELEGRAM_TOKEN или TELEGRAM_CHAT_ID в .env")
    exit(1)

url = f"https://api.telegram.org/bot{TOKEN}/sendMessage"
payload = {
    "chat_id": CHAT_ID,
    "text": "Привет! Это тестовое сообщение от моего первого бота.",
    "parse_mode": "HTML"
}

response = requests.post(url, json=payload)
print("Статус:", response.status_code)
print("Ответ Telegram:", response.json())