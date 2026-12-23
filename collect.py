import requests
import sqlite3
import os
from dotenv import load_dotenv
from datetime import datetime, date

load_dotenv() # обязательно ДО чтения переменных
API_KEY = os.getenv("API_SPORTS_KEY")
if not API_KEY:
    raise ValueError("API_SPORTS_KEY не найден в .env - проверьте файл")

HEADERS = {"x-apisports-key": API_KEY}
BASE = "https://v3.football.api-sports.io"

# Каких букмекеров берем (Босс сказал "по определенным")
BOOKMAKERS = ["Betano", "William Hill"]

TOP_LEAGUES = {
    39,   # АПЛ
    140,  # Ла Лига
    135,  # Серия А
    78,   # Бундеслига
    61,   # Лига 1
    235,  # РПЛ
    2,    # Лига Чемпионов
    3,    # Лига Европы
    253,  # MLS
    262,  # Liga MX (Мексика)
    71,   # Бразилия Серия А
    128,  # Аргентина
    45,   # Англия (FA Cup)
    48,   # Англия (League Cup)
    137,  # Кубок Италии
    143,  # Кубок Испании
    66,   # Кубок Франции
    81,   # Кубок Германии
}

# Какие рынки нам нужны по заданию Босса
# Match Winner = П1/Х/П2
# Home/Away = двойной исход
# Goals Over/Under = тотал (в т.ч. 2.5 и 3.5)
# Asian Handicap = фора (Ф1/Ф2, ищем целые значения)
MARKETS = ["Match Winner", "Double Chance", "Goals Over/Under", "Asian Handicap"]
ALLOWED_TOTAL_VALUES = {"Over 2.5", "Under 2.5", "Over 3.5", "Under 3.5"}

# Сколько матчей обрабатываем за раз (экономия лимита)
MAX_MATCHES = 5

def get_fixtures_today():
    """Получить список матчей на сегодня.

    Запрашивает /fixtures?date=сегодня у API-Sports.

    Returns:
        Список словарей (response из JSON). Пустой список при ошибке.
    """
    today = date.today().isoformat()
    r = requests.get(f"{BASE}/fixtures", headers=HEADERS, params={"date": today}, timeout=30)
    r.raise_for_status()
    data = r.json()
    if data.get("errors"):
        print("   !!! API errors:", data["errors"])
    return data.get("response", [])

def get_odds(fixture_id):
    """Получить коэффициенты на матч.

    Запрашивает /odds?fixture=<id> у API-Sports.

    Args:
        fixture_id: ID матча (fixtures.id).

    Returns:
        JSON-ответ API в виде словаря (поле response — список).
    """
    r = requests.get(f"{BASE}/odds", headers=HEADERS, params={"fixture": fixture_id}, timeout=30)
    r.raise_for_status()
    data = r.json()
    if data.get("errors"):
        print(f" !!! API errors для fixture {fixture_id}: {data['errors']}")
    return data


def save_fixture(conn, fixture):
    """Сохранить матч в таблицу fixtures (upsert).

    Использует INSERT ... ON CONFLICT(id) DO UPDATE — если матч уже
    есть, обновляет лигу, команды, дату и статус.

    Args:
        conn: соединение sqlite3.
        fixture: словарь одного матча из response /fixtures.
    """
    cursor = conn.cursor()
    f = fixture["fixture"]
    league = fixture["league"]
    teams = fixture["teams"]
    cursor.execute("""
INSERT INTO fixtures
    (id, league_id, league_name, home_team, away_team, match_date, status, created_at)
VALUES (?, ?, ?, ?, ?, ?, ?, ?)
ON CONFLICT(id) DO UPDATE SET
    league_id = excluded.league_id,
    league_name = excluded.league_name,
    home_team = excluded.home_team,
    away_team = excluded.away_team,
    match_date = excluded.match_date,
    status = excluded.status
""", (...))
    conn.commit()


def save_odds(conn, fixture_id, odds_data):
    """Сохранить коэффициенты в odds_snapshots.

    Проходит по букмекерам → рынкам → значениям, фильтрует по BOOKMAKERS
    и MARKETS (для тоталов — только 2.5 и 3.5), вставляет строки с текущим
    timestamp. Каждый вызов добавляет НОВЫЕ строки (история, не перезапись).

    Args:
        conn: соединение sqlite3.
        fixture_id: ID матча (fixtures.id).
        odds_data: JSON-ответ от API /odds.

    Returns:
        Число вставленных строк (int). 0, если response пустой.
    """
    if not odds_data.get("response"):
        return 0

    cursor = conn.cursor()
    now = datetime.now().isoformat()
    first = odds_data["response"][0]
    count = 0

    for bm in first["bookmakers"]:
        if bm["name"] not in BOOKMAKERS:
            continue
        for bet in bm["bets"]:
            if bet["name"] not in MARKETS:
                continue
            for val in bet["values"]:
                if bet["name"] == "Goals Over/Under" and val["value"] not in ALLOWED_TOTAL_VALUES:
                    continue
                cursor.execute("""
                INSERT INTO odds_snapshots
                    (fixture_id, bookmaker, market, value_name, odd, created_at)
                VALUES (?, ?, ?, ?, ?, ?)
                """, (fixture_id, bm["name"], bet["name"], val["value"], float(val["odd"]), now))
                count += 1
    conn.commit()
    return count


def run_collection():
    """Один цикл сбора: fixtures → фильтр NS → odds → сохранение.

    Получает матчи на сегодня, оставляет только NS в топ-лигах,
    берёт первые MAX_MATCHES, для каждого сохраняет fixture и
    запрашивает /odds, затем сохраняет коэффициенты.
    Ошибки ловит и печатает, соединение закрывает в finally.

    Returns:
        None.
    """
    print(f"\n=== Запуск сбора: {datetime.now().isoformat()} ===")

    conn = sqlite3.connect("football.db")
    try:
        conn.execute("PRAGMA foreign_keys = ON")

        fixtures = get_fixtures_today()
        print(f"Матчей на сегодня: {len(fixtures)}")

        ns_fixtures = [
            f for f in fixtures 
            if f["fixture"]["status"]["short"] == "NS" 
            and f["league"]["id"] in TOP_LEAGUES
            ]
        print(f"Не начавшихся (NS): {len(ns_fixtures)}")

        if not ns_fixtures:
            print("Нечего собирать. Выходим.")
            return

        # Ограничиваем число матчей (экономия лимита API)
        to_process = ns_fixtures[:MAX_MATCHES]
        print(f"Обрабатываем: {len(to_process)} матчей (лимит {MAX_MATCHES})")

        total_inserted = 0
        for fixture in to_process:
            fid = fixture["fixture"]["id"]
            home = fixture["teams"]["home"]["name"]
            away = fixture["teams"]["away"]["name"]
            print(f"\n  Матч {fid}: {home} - {away}")

            save_fixture(conn, fixture)
            odds_data = get_odds(fid)
            n = save_odds(conn, fid, odds_data)
            total_inserted += n
            print(f"    Вставлено коэффициентов: {n}")

        print(f"\n=== Сбор завершен. Всего вставлено: {total_inserted} ===")
    except Exception as e:
        print(f"Ошибка сбора: {e}")
    finally:
        conn.close()


if __name__ == "__main__":
    run_collection()
