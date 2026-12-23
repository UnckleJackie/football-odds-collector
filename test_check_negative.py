import sqlite3

conn = sqlite3.connect("football.db")
conn.execute("PRAGMA foreign_keys = ON")
cursor = conn.cursor()

# Нужен существующий fixture_id — иначе INSERT упадёт на FK, а не на CHECK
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
        (fid, "test_check_negative", "pnding", "2026-01-01")
    )
    conn.commit()
    print("ПРОВАЛ: строка с status='pnding' вставилась. CHECK не работает!")
    cursor.execute("DELETE FROM predictions WHERE prediction = ?", ("test_check_negative",))
    conn.commit()
except sqlite3.IntegrityError as e:
    msg = str(e)
    if "CHECK" in msg:
        print("УСПЕХ: CHECK сработал:", msg)
    else:
        print("IntegrityError, но не CHECK:", msg)

conn.close()