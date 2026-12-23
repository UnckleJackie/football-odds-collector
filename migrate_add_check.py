"""
Миграция: добавить CHECK-констрейнт на predictions.status и predictions.result.
SQLite не умеет ALTER TABLE ADD CONSTRAINT, поэтому делаем через
"создать новую таблицу — скопировать данные — удалить старую — переименовать".
"""

import sqlite3
import sys

# 1. Подключение
conn = sqlite3.connect("football.db")
conn.execute("PRAGMA foreign_keys = ON")
cursor = conn.cursor()

# 2. Проверяем, есть ли уже CHECK в таблице predictions
cursor.execute(
    "SELECT sql FROM sqlite_master WHERE type='table' AND name='predictions'"
)
row = cursor.fetchone()

if row is None:
    print("Таблицы predictions нет. Сначала запусти db_init.py.")
    conn.close()
    sys.exit(1)

if "CHECK (status" in row[0]:
    print("CHECK уже есть в таблице predictions — миграция не нужна.")
    conn.close()
    sys.exit(0)

# 3. Проверка «сирот» — прогнозов на несуществующие матчи
cursor.execute("""
    SELECT COUNT(*) FROM predictions p
    LEFT JOIN fixtures f ON f.id = p.fixture_id
    WHERE f.id IS NULL
""")
orphans = cursor.fetchone()[0]
if orphans > 0:
    print(f"⚠ Найдено {orphans} прогнозов с несуществующим fixture_id.")
    print("Миграция остановлена — иначе INSERT ... SELECT упадёт на FK.")
    print("Удали сирот и запусти снова:")
    print("  DELETE FROM predictions WHERE fixture_id NOT IN (SELECT id FROM fixtures);")
    conn.close()
    sys.exit(1)

print("Миграция: добавляем CHECK на status и result...")

# 4. Удаляем остатки от возможной неудачной прошлой миграции
cursor.execute("DROP TABLE IF EXISTS predictions_new")

# 5. Создаём новую таблицу с нужной схемой (пока под временным именем)
cursor.execute("""
CREATE TABLE predictions_new (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    fixture_id INTEGER NOT NULL,
    prediction TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'pending' CHECK (status IN ('pending', 'sent')),
    result TEXT CHECK (result IS NULL OR result IN ('win', 'lose', 'void', 'unknown')),
    created_at TEXT NOT NULL,
    sent_at TEXT,
    FOREIGN KEY (fixture_id) REFERENCES fixtures(id)
)
""")

# 6. Копируем данные. Явный список колонок — надёжнее SELECT *
cursor.execute("""
INSERT INTO predictions_new (id, fixture_id, prediction, status, result, created_at, sent_at)
SELECT id, fixture_id, prediction, status, result, created_at, sent_at
FROM predictions
""")
copied = cursor.rowcount
print(f"Скопировано строк: {copied}")

# 7. Удаляем старую таблицу
cursor.execute("DROP TABLE predictions")

# 8. Переименовываем новую в predictions
cursor.execute("ALTER TABLE predictions_new RENAME TO predictions")

# 9. Подтверждаем транзакцию
conn.commit()

# 10. Проверка: сколько строк в новой таблице
cursor.execute("SELECT COUNT(*) FROM predictions")
total = cursor.fetchone()[0]
print(f"Строк в новой таблице predictions: {total}")

conn.close()
print("Готово. CHECK на status и result добавлены, данные сохранены.")