import os
import sqlite3
import requests
from dotenv import load_dotenv
from evaluation import evaluate_prediction, evaluate_structured
from datetime import datetime

load_dotenv()
API_KEY = os.getenv("API_SPORTS_KEY")
if not API_KEY:
    raise ValueError("API_SPORTS_KEY не найден в .env - проверьте файл")
HEADERS = {"x-apisports-key": API_KEY}
BASE = "https://v3.football.api-sports.io"

FINISHED_STATUSES = {"FT", "AET", "PEN"}


def update_results():
    """Обновить результаты для всех sent-прогнозов без результата.

    Пропускает матчи, которые ещё не начались (по match_date) — экономия
    лимита API. Запрашивает /fixtures?id=... только для тех, чьё время
    уже наступило. Проверяет статус (FT/AET/PEN), парсит счёт, пишет
    result и сохраняет счёт в fixtures.
    """
    conn = sqlite3.connect("football.db")
    conn.row_factory = sqlite3.Row
    try:
        conn.execute("PRAGMA foreign_keys = ON")
        cursor = conn.cursor()
        cursor.execute("""
            SELECT p.id, p.fixture_id, p.prediction, p.bookmaker, p.market,
                   p.value_name, p.odd_at_prediction, f.match_date
            FROM predictions p
            LEFT JOIN fixtures f ON f.id = p.fixture_id
            WHERE p.status = 'sent' AND (p.result IS NULL OR p.result = '')
        """)
        rows = cursor.fetchall()
        print(f"Прогнозов для проверки: {len(rows)}")

        skipped_future = 0
        for row in rows:
            fid = row["fixture_id"]

            # Пропуск, если матч ещё не начался (по match_date)
            md = row["match_date"]
            if md:
                try:
                    match_dt = datetime.fromisoformat(md.replace("Z", "+00:00"))
                    now_dt = datetime.now(match_dt.tzinfo) if match_dt.tzinfo else datetime.now()
                    if match_dt > now_dt:
                        print(f"  Матч {fid}: ещё не начался — пропуск")
                        skipped_future += 1
                        continue
                except (ValueError, TypeError):
                    pass  # дата не парсится — не пропускаем, идём в API

            try:
                r = requests.get(f"{BASE}/fixtures", headers=HEADERS, params={"id": fid}, timeout=30)
                r.raise_for_status()
            except requests.RequestException as e:
                print(f"  Матч {fid}: ошибка запроса - {e}")
                continue

            payload = r.json()
            if payload.get("errors"):
                print(f"   !!! API errors для fixture {fid}: {payload['errors']}")
                continue
            data = payload.get("response", [])
            if not data:
                print(f"  Матч {fid} не найден в API")
                continue

            f = data[0]
            status = f["fixture"]["status"]["short"]
            if status not in FINISHED_STATUSES:
                print(f"  Матч {fid}: статус {status} — ещё не закончился")
                continue

            home = f["goals"]["home"]
            away = f["goals"]["away"]
            if home is None or away is None:
                print(f"  Матч {fid}: счёт неизвестен")
                continue

            # сохранить счёт и статус в fixtures (для подсветки и сводной таблицы)
            cursor.execute(
                "UPDATE fixtures SET status=?, home_goals=?, away_goals=? WHERE id=?",
                (status, home, away, fid)
            )

            if row["market"] and row["value_name"]:
                result = evaluate_structured(row["market"], row["value_name"], home, away)
            else:
                result = evaluate_prediction(row["prediction"] or "", home, away)
            cursor.execute(
                "UPDATE predictions SET result=? WHERE id=?",
                (result, row["id"])
            )
            conn.commit()
            if row["market"] and row["value_name"]:
                pred_label = f"{row['market']} / {row['value_name']}"
            else:
                pred_label = row["prediction"] or "?"
            print(f"  Прогноз #{row['id']}: {pred_label} → {home}:{away} → {result}")

        if skipped_future:
            print(f"Пропущено будущих матчей: {skipped_future}")
    finally:
        conn.close()


if __name__ == "__main__":
    update_results()