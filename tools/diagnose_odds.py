import os
import requests
from dotenv import load_dotenv

load_dotenv()
API_KEY = os.getenv("API_SPORTS_KEY")
HEADERS = {"x-apisports-key": API_KEY}
BASE = "https://v3.football.api-sports.io"

# Берём первый матч из списка NS (можно заменить на конкретный ID)
r = requests.get(f"{BASE}/fixtures", headers=HEADERS, params={"date": "2026-12-17"})
fixtures = r.json().get("response", [])
ns = [f for f in fixtures if f["fixture"]["status"]["short"] == "NS"]
print(f"Всего NS: {len(ns)}")

# Выведем первые 10 матчей с лигами — чтобы выбрать популярную
print("\nПервые 10 матчей:")
for f in ns[:10]:
    print(f"  ID {f['fixture']['id']} | лига {f['league']['id']} {f['league']['name']} | {f['teams']['home']['name']} — {f['teams']['away']['name']}")

# Возьмём первый матч и запросим odds
fid = ns[0]["fixture"]["id"]
print(f"\n=== Диагностика odds для матча {fid} ===")
odds = requests.get(f"{BASE}/odds", headers=HEADERS, params={"fixture": fid}).json()
print("errors:", odds.get("errors"))
print("results:", odds.get("results"))
if odds.get("response"):
    first = odds["response"][0]
    print("Букмекеры:", [bm["name"] for bm in first["bookmakers"]])
    if first["bookmakers"]:
        bm = first["bookmakers"][0]
        print(f"Рынки у {bm['name']}:", [bet["name"] for bet in bm["bets"]])