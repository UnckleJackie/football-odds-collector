"""Инициализация базы данных football.db.

Создаёт таблицы fixtures, odds_snapshots, predictions, индексы и
включает WAL. Идемпотентен: можно запускать повторно — существующие
таблицы и данные не трогает.
"""

import sqlite3

conn = sqlite3.connect("football.db")
cursor = conn.cursor()

cursor.execute("PRAGMA foreign_keys = ON")
cursor.execute("PRAGMA journal_mode = WAL")

# Таблица матчей
cursor.execute("""
CREATE TABLE IF NOT EXISTS fixtures (
    id INTEGER PRIMARY KEY,
    league_id INTEGER,
    league_name TEXT,
    home_team TEXT,
    away_team TEXT,
    match_date TEXT,
    status TEXT,
    home_goals INTEGER,
    away_goals INTEGER,
    created_at TEXT
)
""")

# Таблица снимков коэффициентов
cursor.execute("""
CREATE TABLE IF NOT EXISTS odds_snapshots (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    fixture_id INTEGER,
    bookmaker TEXT,
    market TEXT,
    value_name TEXT,
    odd REAL,
    created_at TEXT,
    FOREIGN KEY (fixture_id) REFERENCES fixtures(id)
)
""")

# Таблица прогнозов
cursor.execute("""
CREATE TABLE IF NOT EXISTS predictions (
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

# Индексы для ускорения запросов (важно, когда данных станет много)
cursor.execute("""
CREATE INDEX IF NOT EXISTS idx_odds_fixture_bm_market
    ON odds_snapshots (fixture_id, bookmaker, market, value_name, created_at)
""")

cursor.execute("""
CREATE INDEX IF NOT EXISTS idx_predictions_status
    ON predictions (status)
""")

cursor.execute("""
CREATE INDEX IF NOT EXISTS idx_predictions_created_at
    ON predictions (created_at)
""")

cursor.execute("""
CREATE INDEX IF NOT EXISTS idx_predictions_result
    ON predictions (result)
""")

conn.commit()
conn.close()
print("База football.db инициализирована: fixtures, odds_snapshots, predictions")