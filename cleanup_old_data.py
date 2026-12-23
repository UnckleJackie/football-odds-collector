import sqlite3

conn = sqlite3.connect("football.db")
conn.execute("PRAGMA foreign_keys = ON")
cur = conn.cursor()

# 1. Удалить прогнозы, ссылающиеся на матчи без команд
cur.execute("""
DELETE FROM predictions
WHERE fixture_id IN (SELECT id FROM fixtures WHERE home_team IS NULL)
""")
print("Удалено predictions:", cur.rowcount)

# 2. Удалить коэффициенты по матчам без команд
cur.execute("""
DELETE FROM odds_snapshots
WHERE fixture_id IN (SELECT id FROM fixtures WHERE home_team IS NULL)
""")
print("Удалено odds по матчам без команд:", cur.rowcount)

# 3. Удалить сами матчи без команд
cur.execute("DELETE FROM fixtures WHERE home_team IS NULL")
print("Удалено fixtures без команд:", cur.rowcount)

# 4. Удалить коэффициенты по рынкам не из нашего списка
cur.execute("""
DELETE FROM odds_snapshots
WHERE market NOT IN ('Match Winner', 'Double Chance', 'Goals Over/Under', 'Asian Handicap')
""")
print("Удалено по лишним рынкам:", cur.rowcount)

# 5. Удалить коэффициенты по букмекерам не из нашего списка
cur.execute("""
DELETE FROM odds_snapshots
WHERE bookmaker NOT IN ('Betano', 'William Hill')
""")
print("Удалено по лишним букмекерам:", cur.rowcount)

# 6. Удалить лишние тоталы (не 2.5 и не 3.5)
cur.execute("""
DELETE FROM odds_snapshots
WHERE market = 'Goals Over/Under'
  AND value_name NOT IN ('Over 2.5', 'Under 2.5', 'Over 3.5', 'Under 3.5')
""")
print("Удалено лишних тоталов:", cur.rowcount)

conn.commit()
cur.execute("SELECT COUNT(*) FROM odds_snapshots")
print("Осталось odds_snapshots:", cur.fetchone()[0])
cur.execute("SELECT COUNT(*) FROM fixtures")
print("Осталось fixtures:", cur.fetchone()[0])
conn.close()