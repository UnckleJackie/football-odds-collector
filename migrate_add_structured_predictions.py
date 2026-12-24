"""
Миграция: добавить в predictions поля bookmaker, market, value_name, odd_at_prediction.
Пересоздаём таблицу (SQLite не умеет ALTER COLUMN для ослабления NOT NULL).
Старые прогнозы (текстовые) сохраняются с bookmaker/market/value_name = NULL.
"""
import sqlite3
import sys

conn = sqlite3.connect("football.db")
conn.execute("PRAGMA foreign_keys = ON")
cursor = conn.cursor()

cursor.execute("SELECT sql FROM sqlite_master WHERE type='table' AND name='predictions'")
row = cursor.fetchone()

if row is None:
    print("Таблицы predictions нет. Сначала запусти db_init.py.")
    conn.close()
    sys.exit(1)

if "value_name" in row[0]:
    print("Поля bookmaker/market/value_name уже есть — миграция не нужна.")
    conn.close()
    sys.exit(0)

# Проверка сирот
cursor.execute("""
    SELECT COUNT(*) FROM predictions p
    LEFT JOIN fixtures f ON f.id = p.fixture_id
    WHERE f.id IS NULL
""")
if cursor.fetchone()[0] > 0:
    print("⚠ Есть сироты. Удали их и запусти снова:")
    print("DELETE FROM predictions WHERE fixture_id NOT IN (SELECT id FROM fixtures);")
    conn.close()
    sys.exit(1)

print("Миграция: добавляем структурированные поля...")

cursor.execute("DROP TABLE IF EXISTS predictions_new")
cursor.execute("""
CREATE TABLE predictions_new (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    fixture_id INTEGER NOT NULL,
    bookmaker TEXT,
    market TEXT,
    value_name TEXT,
    odd_at_prediction REAL,
    prediction TEXT,
    status TEXT NOT NULL DEFAULT 'pending' CHECK (status IN ('pending', 'sent')),
    result TEXT CHECK (result IS NULL OR result IN ('win', 'lose', 'void', 'unknown')),
    created_at TEXT NOT NULL,
    sent_at TEXT,
    FOREIGN KEY (fixture_id) REFERENCES fixtures(id)
)
""")

cursor.execute("""
INSERT INTO predictions_new (id, fixture_id, prediction, status, result, created_at, sent_at)
SELECT id, fixture_id, prediction, status, result, created_at, sent_at FROM predictions
""")
copied = cursor.rowcount
print(f"Скопировано строк: {copied}")

cursor.execute("DROP TABLE predictions")
cursor.execute("ALTER TABLE predictions_new RENAME TO predictions")
conn.commit()

cursor.execute("SELECT COUNT(*) FROM predictions")
print(f"Строк в новой таблице: {cursor.fetchone()[0]}")
conn.close()
print("Готово. Поля добавлены, старые прогнозы сохранены (новые поля = NULL).")