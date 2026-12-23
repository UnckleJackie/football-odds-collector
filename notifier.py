import os
import sqlite3
import requests
import time
from dotenv import load_dotenv
import html


load_dotenv()
TOKEN = os.getenv("TELEGRAM_TOKEN")
CHAT_ID = os.getenv("TELEGRAM_CHAT_ID")
if not TOKEN or not CHAT_ID:
    raise ValueError("TELEGRAM_TOKEN или TELEGRAM_CHAT_ID не найден в .env - проверьте файл")

def send_telegram(text):
    """Отправить сообщение в Telegram.

    Args:
        text: текст сообщения (HTML-разметка, parse_mode=HTML).

    Returns:
        True при успехе (HTTP 200 от Telegram), False иначе.
    """
    url = f"https://api.telegram.org/bot{TOKEN}/sendMessage"
    r = requests.post(url, json={
        "chat_id": CHAT_ID,
        "text": text,
        "parse_mode": "HTML"
    }, timeout=30)
    if not r.ok:
        print("Ошибка Telegram:", r.text)
    return r.ok


def check_pending():
    """Найти pending-прогнозы и отправить в Telegram.

    Выбирает predictions со status='pending', для каждого формирует
    сообщение, отправляет, при успехе обновляет status='sent' и sent_at.
    """
    conn = sqlite3.connect("football.db")
    conn.row_factory = sqlite3.Row
    try:
        conn.execute("PRAGMA foreign_keys = ON")
        cursor = conn.cursor()

        cursor.execute("""
            SELECT p.id, p.fixture_id, p.prediction,
                f.home_team, f.away_team, f.match_date
            FROM predictions p
            LEFT JOIN fixtures f ON f.id = p.fixture_id
            WHERE p.status = 'pending'
            ORDER BY p.created_at
        """)
        rows = cursor.fetchall()

        for row in rows:
            home = row['home_team'] or '?'
            away = row['away_team'] or '?'            
            safe_prediction = html.escape(row['prediction'])
            text = (
                f"<b>🎯 Новый прогноз #{row['id']}</b>\n\n"
                f"<b>Матч:</b> {home} — {away}\n"
                f"<b>Дата:</b> {row['match_date'][:16] if row['match_date'] else '?'}\n"
                f"<b>Прогноз:</b> {safe_prediction}"
            )
            if send_telegram(text):
                cursor.execute(
                    "UPDATE predictions SET status='sent', sent_at=datetime('now') WHERE id=?",
                    (row['id'],)
                )
                conn.commit()
                print(f"✓ Отправлен прогноз #{row['id']}")
    finally:
        conn.close()


if __name__ == "__main__":
    print("Notifier запущен. Ctrl+C для остановки.")
    print("Проверка каждые 60 секунд.\n")
    while True:
        try:
            check_pending()
        except Exception as e:
            print("Ошибка в цикле:", e)
        time.sleep(60)        