"""Проверить, какие букмекеры реально приходят в /odds для матча."""
import os
import requests
from datetime import date
from dotenv import load_dotenv

load_dotenv()
API_KEY = os.getenv("API_SPORTS_KEY")
HEADERS = {"x-apisports-key": API_KEY}
BASE = "https://v3.football.api-sports.io"

today = date.today().isoformat()
r = requests.get(f"{BASE}/fixtures", headers=HEADERS, params={"date": today}, timeout=30)
fixtures = r.json().get("response", [])
ns = [f for f in fixtures if f["fixture"]["status"]["short"] == "NS"]
print(f"NS матчей на {today}: {len(ns)}")

if not ns:
    print("Нет NS матчей — попробуй другую дату (например, завтра).")
    exit()

# Проверим первые 5 матчей (как collect.py)
for f in ns[:5]:
    fid = f["fixture"]["id"]
    home = f["teams"]["home"]["name"]
    away = f["teams"]["away"]["name"]
    odds = requests.get(f"{BASE}/odds", headers=HEADERS, params={"fixture": fid}, timeout=30).json()
    response = odds.get("response", [])
    if not response:
        print(f"\nМатч {fid}: {home} — {away} → response пустой (кэфов нет)")
        continue
    bookmakers = [bm["name"] for bm in response[0]["bookmakers"]]
    print(f"\nМатч {fid}: {home} — {away}")
    print(f"  Букмекеров в ответе: {len(bookmakers)}")
    print(f"  Список: {bookmakers}")

print(f"\nBOOKMAKERS из .env: {os.getenv('BOOKMAKERS')}")