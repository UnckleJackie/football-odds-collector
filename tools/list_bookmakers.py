"""Показать всех букмекеров, доступных в API-Sports."""
import os
import requests
from dotenv import load_dotenv

load_dotenv()
API_KEY = os.getenv("API_SPORTS_KEY")
HEADERS = {"x-apisports-key": API_KEY}
BASE = "https://v3.football.api-sports.io"

r = requests.get(f"{BASE}/odds/bookmakers", headers=HEADERS, timeout=30)
print("Статус:", r.status_code)
data = r.json()

if data.get("errors"):
    print("Ошибки API:", data["errors"])
    exit(1)

bookmakers = data.get("response", [])
print(f"Всего букмекеров: {len(bookmakers)}\n")

for bm in bookmakers:
    print(f"  id={bm.get('id')}  name={bm.get('name')}")