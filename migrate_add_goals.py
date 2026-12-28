"""Миграция: добавить home_goals, away_goals в fixtures.

SQLite поддерживает ALTER TABLE ADD COLUMN для nullable колонок.
"""
import sqlite3
import sys

conn = sqlite3.connect("football.db")
conn.execute("PRAGMA foreign_keys = ON")
cursor = conn.cursor()

cursor.execute("SELECT name FROM sqlite_master WHERE type='table' AND name='fixtures'")
if cursor.fetchone() is None:
    print("Таблицы fixtures нет. Сначала db_init.py.")
    conn.close()
    sys.exit(1)

def column_exists(cursor, table, column):
    cursor.execute(f"PRAGMA table_info({table})")
    return any(r[1] == column for r in cursor.fetchall())

added = []
if not column_exists(cursor, "fixtures", "home_goals"):
    cursor.execute("ALTER TABLE fixtures ADD COLUMN home_goals INTEGER")
    added.append("home_goals")
if not column_exists(cursor, "fixtures", "away_goals"):
    cursor.execute("ALTER TABLE fixtures ADD COLUMN away_goals INTEGER")
    added.append("away_goals")

if added:
    conn.commit()
    print("Добавлены поля:", ", ".join(added))
else:
    print("Поля home_goals/away_goals уже есть — миграция не нужна.")

conn.close()