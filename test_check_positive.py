import sqlite3

conn = sqlite3.connect("football.db")
conn.execute("PRAGMA foreign_keys = ON")
cursor = conn.cursor()

cursor.execute("SELECT id FROM fixtures LIMIT 1")
row = cursor.fetchone()
if not row:
    print("В таблице fixtures пусто. Сначала запусти collect.py.")
    conn.close()
    exit(1)
fid = row[0]

try:
    cursor.execute(
        "INSERT INTO predictions (fixture_id, prediction, status, created_at) "
        "VALUES (?, ?, ?, ?)",
        (fid, "test_check_positive", "pending", "2026-01-01")
    )
    conn.commit()
    print("УСПЕХ: строка с status='pending' вставилась. CHECK не мешает валидному.")
    cursor.execute("DELETE FROM predictions WHERE prediction = ?", ("test_check_positive",))
    conn.commit()
    print("Тестовая строка удалена.")
except sqlite3.IntegrityError as e:
    print("ПРОВАЛ: 'pending' не вставился:", e)

conn.close()