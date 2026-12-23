import requests
import json
import os
from dotenv import load_dotenv

load_dotenv()
API_KEY = os.getenv("API_SPORTS_KEY")
URL = "https://v3.football.api-sports.io/status"

HEADERS = {"x-apisports-key": API_KEY}
response = requests.get(URL, headers=HEADERS)

print("Код ответа:", response.status_code)

data = response.json()
print(json.dumps(data, indent=2, ensure_ascii=False))

with open("status_python.json", "w", encoding="utf-8") as f:
    json.dump(data, f, indent=2, ensure_ascii=False)

print("Сохранено в status_python.json")