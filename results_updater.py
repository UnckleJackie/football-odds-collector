import os
import sqlite3
import requests
from dotenv import load_dotenv
from evaluation import evaluate_prediction, evaluate_structured

load_dotenv()
API_KEY = os.getenv("API_SPORTS_KEY")
if not API_KEY:
    raise ValueError("API_SPORTS_KEY не найден в .env - проверьте файл")
HEADERS = {"x-apisports-key": API_KEY}
BASE = "https://v3.football.api-sports.io"

FINISHED_STATUSES = {"FT", "AET", "PEN"}


def update_results():
    """Обновить результаты для всех sent-прогнозов без результата.

    Запрашивает /fixtures?id=... для каждого прогноза, проверяет статус
    (FT/AET/PEN), парсит счёт, сравнивает с прогнозом, пишет result.
    Пропускает матчи, которые ещё не закончились, и с неизвестным счётом.
    """
    conn = sqlite3.connect("football.db")
    conn.row_factory = sqlite3.Row
    try:
        conn.execute("PRAGMA foreign_keys = ON")
        cursor = conn.cursor()
        cursor.execute("""
            SELECT id, fixture_id, prediction, bookmaker, market, value_name, odd_at_prediction
            FROM predictions
            WHERE status = 'sent' AND (result IS NULL OR result = '')
        """)
        rows = cursor.fetchall()
        print(f"Прогнозов для проверки: {len(rows)}")

        for row in rows:
            fid = row["fixture_id"]
            try:
                r = requests.get(f"{BASE}/fixtures", headers=HEADERS, params={"id": fid}, timeout=30)
                r.raise_for_status()
            except requests.RequestException as e:
                print(f"  Матч {fid}: ошибка запроса - {e}")
                continue  # переходим к следующему прогнозу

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
    finally:
        conn.close()


if __name__ == "__main__":
    update_results()