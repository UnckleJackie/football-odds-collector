import os
import sqlite3
import requests
from dotenv import load_dotenv

load_dotenv()
API_KEY = os.getenv("API_SPORTS_KEY")
if not API_KEY:
    raise ValueError("API_SPORTS_KEY не найден в .env - проверьте файл")
HEADERS = {"x-apisports-key": API_KEY}
BASE = "https://v3.football.api-sports.io"

FINISHED_STATUSES = {"FT", "AET", "PEN"}


def evaluate_prediction(prediction_text, home_goals, away_goals):
    """Сравнить текст прогноза со счётом. Вернуть 'win'/'lose'/'unknown'.

    Эвристика по ключевым словам: П1/П2/Х, Over 2.5/Under 2.5.
    Не покрывает форы, двойной исход, точный счёт — для них 'unknown'.

    Args:
        prediction_text: текст прогноза от пользователя.
        home_goals: голы хозяев.
        away_goals: голы гостей.

    Returns:
        'win', 'lose' или 'unknown'.
    """
    text = prediction_text.lower().strip()
    total = home_goals + away_goals

    # П1 / Home / 1
    if any(k in text for k in ["п1", "home", "победа хозяев"]) or text == "1":
        return "win" if home_goals > away_goals else "lose"
    # П2 / Away / 2
    if any(k in text for k in ["п2", "away", "победа гостей"]) or text == "2":
        return "win" if away_goals > home_goals else "lose"
    # Х / Draw - только если весь текст равен "x", либо есть "draw" / "ничья"
    if text in ("x", "х") or "draw" in text or "ничья" in text:
        return "win" if home_goals == away_goals else "lose"
    # Over 2.5 / ТБ 2.5
    if any(k in text for k in ["over 2.5", "тб 2.5", "тотал больше 2.5"]):
        return "win" if total > 2.5 else "lose"
    # Under 2.5 / ТМ 2.5
    if any(k in text for k in ["under 2.5", "тм 2.5", "тотал меньше 2.5"]):
        return "win" if total < 2.5 else "lose"
    return "unknown"


def evaluate_structured(market, value_name, home_goals, away_goals):
    """Структурированное сравнение прогноза со счётом.

    Args:
        market: название рынка (Match Winner, Double Chance, Goals Over/Under, Asian Handicap).
        value_name: значение (Home, Draw, Away, Over 2.5, Home -1, ...).
        home_goals: голы хозяев.
        away_goals: голы гостей.

    Returns:
        'win', 'lose', 'void' или 'unknown'.
    """
    total = home_goals + away_goals

    if market == "Match Winner":
        if value_name == "Home":
            return "win" if home_goals > away_goals else "lose"
        if value_name == "Draw":
            return "win" if home_goals == away_goals else "lose"
        if value_name == "Away":
            return "win" if away_goals > home_goals else "lose"

    elif market == "Double Chance":
        if value_name in ("Home/Draw", "1X"):
            return "win" if home_goals >= away_goals else "lose"
        if value_name in ("Draw/Away", "X2"):
            return "win" if away_goals >= home_goals else "lose"
        if value_name in ("Home/Away", "12"):
            return "win" if home_goals != away_goals else "lose"

    elif market == "Goals Over/Under":
        try:
            if value_name.startswith("Over "):
                line = float(value_name.split()[1])
                return "win" if total > line else "lose"
            if value_name.startswith("Under "):
                line = float(value_name.split()[1])
                return "win" if total < line else "lose"
        except (ValueError, IndexError):
            return "unknown"

    elif market == "Asian Handicap":
        parts = value_name.split()
        if len(parts) != 2:
            return "unknown"
        team, handicap_str = parts
        try:
            handicap = float(handicap_str)
        except ValueError:
            return "unknown"
        # Только целые и .5 (четвертные -0.25/-0.75 не поддерживаем)
        if abs(handicap * 2 - round(handicap * 2)) > 1e-6:
            return "unknown"

        # Применяем гандикап к СВОЕЙ команде и сравниваем с соперником
        if team == "Home":
            ours = home_goals + handicap
            theirs = away_goals
        elif team == "Away":
            ours = away_goals + handicap
            theirs = home_goals
        else:
            return "unknown"

        if ours > theirs:
            return "win"
        elif ours < theirs:
            return "lose"
        else:
            return "void"

    return "unknown"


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