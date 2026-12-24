"""Проверить, сколько NS-матчей и что в TOP_LEAGUES / BOOKMAKERS."""
import os
import sys

# Добавляем корень проекта в sys.path, чтобы import collect работал
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import collect

fixtures = collect.get_fixtures_today()
ns = [f for f in fixtures if f["fixture"]["status"]["short"] == "NS"]

print("Всего матчей:", len(fixtures))
print("NS всего (без фильтра):", len(ns))
print("TOP_LEAGUES:", collect.TOP_LEAGUES)
print("BOOKMAKERS:", collect.BOOKMAKERS)

if ns:
    print("\nПервые 5 NS:")
    for f in ns[:5]:
        print(f"  лига {f['league']['id']} ({f['league']['name']}): "
              f"{f['teams']['home']['name']} — {f['teams']['away']['name']}")