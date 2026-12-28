import os
import json
import sqlite3
from dotenv import load_dotenv
from fastapi import FastAPI, Request, Form
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.templating import Jinja2Templates
from evaluation import evaluate_structured

load_dotenv()   # ← обязательно, иначе health_json не увидит ключи из .env

app = FastAPI()
templates = Jinja2Templates(directory="templates")

SORT_COLUMNS = {
    "match_date": "f.match_date",
    "league": "f.league_name",
    "home": "f.home_team",
    "away": "f.away_team",
    "bookmaker": "o.bookmaker",
    "market": "o.market",
    "value": "o.value_name",
    "opening": "opening",
    "current": "current",
    "snapshots": "snapshots",
}

def get_db():
    conn = sqlite3.connect("football.db")
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn

@app.get("/")
def index():
    """Главная: редирект на список прогнозов (по умолчанию)."""
    return RedirectResponse(url="/predictions", status_code=303)


@app.get("/health", response_class=HTMLResponse)
def health():
    """Проверка, что сервер жив. Возвращает простой HTML."""
    return "<h1>OK</h1><p>Сервер работает.</p>"


@app.get("/health/json")
def health_json():
    """JSON-статус для индикатора в шапке."""
    checks = {}
    ok = True
    last_collect = None
    try:
        conn = get_db()
        cur = conn.cursor()
        cur.execute("SELECT COUNT(*), MAX(created_at) FROM odds_snapshots")
        odds_count, last_collect = cur.fetchone()
        conn.close()
        checks["db"] = "ok"
        checks["odds_count"] = odds_count
        checks["last_collect"] = last_collect
    except Exception as e:
        ok = False
        checks["db"] = f"error: {e}"

    if not os.getenv("API_SPORTS_KEY"):
        ok = False
        checks["api_key"] = "missing"
    if not (os.getenv("TELEGRAM_TOKEN") and os.getenv("TELEGRAM_CHAT_ID")):
        ok = False
        checks["telegram"] = "missing"
    if last_collect is None:
        ok = False
        checks["collect"] = "no odds collected yet"

    reasons = []
    if checks.get("db") != "ok":
        reasons.append(str(checks.get("db")))
    if checks.get("api_key") == "missing":
        reasons.append("API_SPORTS_KEY missing")
    if checks.get("telegram") == "missing":
        reasons.append("TELEGRAM_TOKEN/CHAT_ID missing")
    if checks.get("collect"):
        reasons.append("no odds collected yet")
    return {"ok": ok, "reason": "; ".join(reasons) if reasons else "OK", "checks": checks}


@app.get("/matches", response_class=HTMLResponse)
def matches(
    request: Request,
    bookmaker: str = "",
    market: str = "",
    league_id: str = "",
    team: str = "",
    date_from: str = "",
    date_to: str = "",
    sort: str = "match_date",
    order: str = "desc",
    page: int = 1,
    page_size: int = 50,
):
    """Страница матчей: фильтры (букмекер, рынок, лига, команда, даты),
    сортировка (whitelist), пагинация."""
    if page_size not in (20, 50, 100, 500):
        page_size = 50
    if page < 1:
        page = 1
    if sort not in SORT_COLUMNS:
        sort = "match_date"
    if order.lower() not in ("asc", "desc"):
        order = "desc"
    sort_col = SORT_COLUMNS[sort]
    order_sql = "ASC" if order.lower() == "asc" else "DESC"

    conn = get_db()
    try:
        cursor = conn.cursor()

        cursor.execute("SELECT DISTINCT bookmaker FROM odds_snapshots ORDER BY bookmaker")
        bookmakers = [r["bookmaker"] for r in cursor.fetchall()]
        cursor.execute("SELECT DISTINCT market FROM odds_snapshots ORDER BY market")
        markets = [r["market"] for r in cursor.fetchall()]
        cursor.execute("""
            SELECT DISTINCT f.league_id, f.league_name
            FROM fixtures f
            WHERE f.league_id IS NOT NULL
            ORDER BY f.league_name
        """)
        leagues = [dict(r) for r in cursor.fetchall()]

        where = "WHERE f.home_team IS NOT NULL"
        params = []
        if bookmaker:
            where += " AND o.bookmaker = ?"
            params.append(bookmaker)
        if market:
            where += " AND o.market = ?"
            params.append(market)
        if league_id:
            where += " AND f.league_id = ?"
            params.append(league_id)
        if team:
            where += " AND (f.home_team LIKE ? OR f.away_team LIKE ?)"
            like = f"%{team}%"
            params.append(like)
            params.append(like)
        if date_from:
            where += " AND substr(f.match_date, 1, 10) >= ?"
            params.append(date_from)
        if date_to:
            where += " AND substr(f.match_date, 1, 10) <= ?"
            params.append(date_to)

        cursor.execute(f"""
            SELECT COUNT(*) FROM (
                SELECT 1
                FROM odds_snapshots o
                LEFT JOIN fixtures f ON f.id = o.fixture_id
                {where}
                GROUP BY o.fixture_id, o.bookmaker, o.market, o.value_name
            )
        """, params)
        total = cursor.fetchone()[0]

        total_pages = max(1, (total + page_size - 1) // page_size)
        if page > total_pages:
            page = total_pages
        offset = (page - 1) * page_size

        cursor.execute(f"""
            SELECT
                f.id AS fixture_id,
                f.home_team,
                f.away_team,
                f.league_name,
                f.match_date,
                f.status,
                f.home_goals,
                f.away_goals,
                o.bookmaker,
                o.market,
                o.value_name,
                (SELECT odd FROM odds_snapshots o2
                 WHERE o2.fixture_id = o.fixture_id
                   AND o2.bookmaker = o.bookmaker
                   AND o2.market = o.market
                   AND o2.value_name = o.value_name
                 ORDER BY o2.created_at ASC LIMIT 1) AS opening,
                (SELECT odd FROM odds_snapshots o2
                 WHERE o2.fixture_id = o.fixture_id
                   AND o2.bookmaker = o.bookmaker
                   AND o2.market = o.market
                   AND o2.value_name = o.value_name
                 ORDER BY o2.created_at DESC LIMIT 1) AS current,
                COUNT(*) AS snapshots
            FROM odds_snapshots o
            LEFT JOIN fixtures f ON f.id = o.fixture_id
            {where}
            GROUP BY o.fixture_id, o.bookmaker, o.market, o.value_name
            ORDER BY {sort_col} {order_sql}, o.bookmaker, o.market, o.value_name
            LIMIT ? OFFSET ?
        """, params + [page_size, offset])

        rows = [dict(r) for r in cursor.fetchall()]
        FINISHED = {"FT", "AET", "PEN"}
        for row in rows:
            row["won"] = False
            if (row.get("status") in FINISHED
                    and row.get("home_goals") is not None
                    and row.get("away_goals") is not None):
                res = evaluate_structured(row["market"], row["value_name"], row["home_goals"], row["away_goals"])
                row["won"] = (res == "win")
    finally:
        conn.close()

    return templates.TemplateResponse(
        request=request,
        name="matches.html",
        context={
            "rows": rows,
            "total": total,
            "bookmakers": bookmakers,
            "markets": markets,
            "leagues": leagues,
            "current_bookmaker": bookmaker,
            "current_market": market,
            "current_league_id": league_id,
            "current_team": team,
            "date_from": date_from,
            "date_to": date_to,
            "sort": sort,
            "order": order,
            "page": page,
            "page_size": page_size,
            "total_pages": total_pages,
        }
    )


@app.get("/matches/winner", response_class=HTMLResponse)
def matches_winner(
    request: Request,
    bookmaker: str = "",
    league_id: str = "",
    team: str = "",
    date_from: str = "",
    date_to: str = "",
    page: int = 1,
    page_size: int = 50,
):
    """Сводная таблица Match Winner: одна строка = матч + букмекер.

    Колонки: Home opening/current, Draw opening/current, Away opening/current.
    Фильтры: bookmaker, league_id, team, date_from, date_to.
    """
    if page_size not in (20, 50, 100, 500):
        page_size = 50
    if page < 1:
        page = 1

    conn = get_db()
    try:
        cursor = conn.cursor()

        cursor.execute("SELECT DISTINCT bookmaker FROM odds_snapshots ORDER BY bookmaker")
        bookmakers = [r["bookmaker"] for r in cursor.fetchall()]
        cursor.execute("""
            SELECT DISTINCT f.league_id, f.league_name
            FROM fixtures f WHERE f.league_id IS NOT NULL
            ORDER BY f.league_name
        """)
        leagues = [dict(r) for r in cursor.fetchall()]

        where = "WHERE o.market = 'Match Winner' AND f.home_team IS NOT NULL"
        params = []
        if bookmaker:
            where += " AND o.bookmaker = ?"
            params.append(bookmaker)
        if league_id:
            where += " AND f.league_id = ?"
            params.append(league_id)
        if team:
            where += " AND (f.home_team LIKE ? OR f.away_team LIKE ?)"
            like = f"%{team}%"
            params.append(like)
            params.append(like)
        if date_from:
            where += " AND substr(f.match_date, 1, 10) >= ?"
            params.append(date_from)
        if date_to:
            where += " AND substr(f.match_date, 1, 10) <= ?"
            params.append(date_to)

        cursor.execute(f"""
            SELECT COUNT(*) FROM (
                SELECT 1 FROM odds_snapshots o
                LEFT JOIN fixtures f ON f.id = o.fixture_id
                {where}
                GROUP BY o.fixture_id, o.bookmaker
            )
        """, params)
        total = cursor.fetchone()[0]

        total_pages = max(1, (total + page_size - 1) // page_size)
        if page > total_pages:
            page = total_pages
        offset = (page - 1) * page_size

        cursor.execute(f"""
            SELECT
                f.id AS fixture_id,
                f.home_team, f.away_team, f.league_name, f.match_date,
                f.status, f.home_goals, f.away_goals,
                o.bookmaker,
                (SELECT odd FROM odds_snapshots o2
                 WHERE o2.fixture_id = o.fixture_id AND o2.bookmaker = o.bookmaker
                   AND o2.market = 'Match Winner' AND o2.value_name = 'Home'
                 ORDER BY o2.created_at ASC LIMIT 1) AS home_opening,
                (SELECT odd FROM odds_snapshots o2
                 WHERE o2.fixture_id = o.fixture_id AND o2.bookmaker = o.bookmaker
                   AND o2.market = 'Match Winner' AND o2.value_name = 'Home'
                 ORDER BY o2.created_at DESC LIMIT 1) AS home_current,
                (SELECT odd FROM odds_snapshots o2
                 WHERE o2.fixture_id = o.fixture_id AND o2.bookmaker = o.bookmaker
                   AND o2.market = 'Match Winner' AND o2.value_name = 'Draw'
                 ORDER BY o2.created_at ASC LIMIT 1) AS draw_opening,
                (SELECT odd FROM odds_snapshots o2
                 WHERE o2.fixture_id = o.fixture_id AND o2.bookmaker = o.bookmaker
                   AND o2.market = 'Match Winner' AND o2.value_name = 'Draw'
                 ORDER BY o2.created_at DESC LIMIT 1) AS draw_current,
                (SELECT odd FROM odds_snapshots o2
                 WHERE o2.fixture_id = o.fixture_id AND o2.bookmaker = o.bookmaker
                   AND o2.market = 'Match Winner' AND o2.value_name = 'Away'
                 ORDER BY o2.created_at ASC LIMIT 1) AS away_opening,
                (SELECT odd FROM odds_snapshots o2
                 WHERE o2.fixture_id = o.fixture_id AND o2.bookmaker = o.bookmaker
                   AND o2.market = 'Match Winner' AND o2.value_name = 'Away'
                 ORDER BY o2.created_at DESC LIMIT 1) AS away_current
            FROM odds_snapshots o
            LEFT JOIN fixtures f ON f.id = o.fixture_id
            {where}
            GROUP BY o.fixture_id, o.bookmaker
            ORDER BY f.match_date DESC, o.bookmaker
            LIMIT ? OFFSET ?
        """, params + [page_size, offset])

        rows = [dict(r) for r in cursor.fetchall()]
        FINISHED = {"FT", "AET", "PEN"}
        for row in rows:
            row["home_won"] = False
            row["draw_won"] = False
            row["away_won"] = False
            if (row.get("status") in FINISHED
                    and row.get("home_goals") is not None
                    and row.get("away_goals") is not None):
                row["home_won"] = (evaluate_structured("Match Winner", "Home", row["home_goals"], row["away_goals"]) == "win")
                row["draw_won"] = (evaluate_structured("Match Winner", "Draw", row["home_goals"], row["away_goals"]) == "win")
                row["away_won"] = (evaluate_structured("Match Winner", "Away", row["home_goals"], row["away_goals"]) == "win")
    finally:
        conn.close()

    return templates.TemplateResponse(
        request=request,
        name="matches_winner.html",
        context={
            "rows": rows, "total": total,
            "bookmakers": bookmakers, "leagues": leagues,
            "current_bookmaker": bookmaker, "current_league_id": league_id,
            "current_team": team, "date_from": date_from, "date_to": date_to,
            "page": page, "page_size": page_size, "total_pages": total_pages,
        }
    )


@app.get("/prediction/new", response_class=HTMLResponse)
def prediction_new(request: Request):
    """Страница с формой создания прогноза (структурированная).

    Отдаёт справочники: fixtures (NS), bookmakers, markets, values_by_market (JSON).
    """
    conn = get_db()
    try:
        cursor = conn.cursor()

        cursor.execute("""
            SELECT id, home_team, away_team, match_date, league_name
            FROM fixtures
            WHERE home_team IS NOT NULL AND status = 'NS'
            ORDER BY match_date ASC
            LIMIT 100
        """)
        fixtures = [dict(r) for r in cursor.fetchall()]

        cursor.execute("SELECT DISTINCT bookmaker FROM odds_snapshots ORDER BY bookmaker")
        bookmakers = [r["bookmaker"] for r in cursor.fetchall()]

        cursor.execute("SELECT DISTINCT market FROM odds_snapshots ORDER BY market")
        markets = [r["market"] for r in cursor.fetchall()]

        cursor.execute("SELECT DISTINCT market, value_name FROM odds_snapshots ORDER BY market, value_name")
        values_by_market = {}
        for r in cursor.fetchall():
            values_by_market.setdefault(r["market"], []).append(r["value_name"])
    finally:
        conn.close()

    return templates.TemplateResponse(
        request=request,
        name="prediction_new.html",
        context={
            "fixtures": fixtures,
            "bookmakers": bookmakers,
            "markets": markets,
            "values_by_market_json": json.dumps(values_by_market, ensure_ascii=False),
        }
    )


@app.post("/prediction/create")
def prediction_create(
    fixture_id: int = Form(...),
    bookmaker: str = Form(""),
    market: str = Form(""),
    value_name: str = Form(""),
    prediction: str = Form(""),
):
    """Принять форму и сохранить прогноз.

    Структурированный (market + value_name) — приоритетный режим.
    Если не заполнен — fallback на текстовый prediction (старая логика).
    Коэффициент на момент прогноза (odd_at_prediction) подтягивается из БД.
    """
    if not (market and value_name) and not prediction.strip():
        return RedirectResponse(url="/prediction/new", status_code=303)

    conn = get_db()
    try:
        cursor = conn.cursor()

        odd_at_prediction = None
        if bookmaker and market and value_name:
            cursor.execute("""
                SELECT odd FROM odds_snapshots
                WHERE fixture_id = ? AND bookmaker = ? AND market = ? AND value_name = ?
                ORDER BY created_at DESC LIMIT 1
            """, (fixture_id, bookmaker, market, value_name))
            row = cursor.fetchone()
            if row:
                odd_at_prediction = row["odd"]

        cursor.execute("""
            INSERT INTO predictions
                (fixture_id, bookmaker, market, value_name, odd_at_prediction, prediction, status, created_at)
            VALUES (?, ?, ?, ?, ?, ?, 'pending', datetime('now'))
        """, (
            fixture_id,
            bookmaker or None,
            market or None,
            value_name or None,
            odd_at_prediction,
            prediction.strip() or None,
        ))
        conn.commit()
    except sqlite3.IntegrityError:
        print(f"Прогноз не создан: fixture_id={fixture_id} не существует")
        return RedirectResponse(url="/prediction/new", status_code=303)
    finally:
        conn.close()
    return RedirectResponse(url="/predictions", status_code=303)


@app.get("/predictions", response_class=HTMLResponse)
def predictions_list(
    request: Request,
    page: int = 1,
    page_size: int = 50,
):
    """Страница со списком всех прогнозов (с пагинацией).

    Query-параметры: page (>=1), page_size (20/50/100/500).
    """
    if page_size not in (20, 50, 100, 500):
        page_size = 50
    if page < 1:
        page = 1

    conn = get_db()
    try:
        cursor = conn.cursor()

        cursor.execute("SELECT COUNT(*) FROM predictions")
        total = cursor.fetchone()[0]

        total_pages = max(1, (total + page_size - 1) // page_size)
        if page > total_pages:
            page = total_pages
        offset = (page - 1) * page_size

        cursor.execute("""
            SELECT p.id, p.fixture_id, p.bookmaker, p.market, p.value_name, p.odd_at_prediction,
                   p.prediction, p.status, p.result, p.created_at, p.sent_at,
                   f.home_team, f.away_team, f.match_date
            FROM predictions p
            LEFT JOIN fixtures f ON f.id = p.fixture_id
            ORDER BY p.created_at DESC
            LIMIT ? OFFSET ?
        """, (page_size, offset))
        rows = [dict(r) for r in cursor.fetchall()]
    finally:
        conn.close()

    return templates.TemplateResponse(
        request=request,
        name="predictions.html",
        context={
            "rows": rows,
            "total": total,
            "page": page,
            "page_size": page_size,
            "total_pages": total_pages,
        }
    )

@app.get("/stats", response_class=HTMLResponse)
def stats(request: Request):
    """Статистика по прогнозам.

    GROUP BY result — сколько win/lose/unknown/void.
    Плюс общее число прогнозов (включая pending).
    """
    conn = get_db()
    try:
        cursor = conn.cursor()

        cursor.execute(
            """SELECT result, COUNT(*) as cnt
            FROM predictions
            WHERE result IS NOT NULL AND result != ''
            GROUP BY result
            """
        )
        by_result = {row["result"]: row["cnt"] for row in cursor.fetchall()}

        cursor.execute("SELECT COUNT(*) FROM predictions")
        total = cursor.fetchone()[0]
    finally:
        conn.close()
    return templates.TemplateResponse(
        request=request,
        name="stats.html",
        context={"by_result": by_result, "total": total}
    )

@app.post("/prediction/create_selected")
def prediction_create_selected(
    selected: list[str] = Form(default=[]),
    comment: str = Form(""),
):
    """Создать прогнозы для отмеченных галочками строк /matches.

    Каждый элемент selected — строка 'fixture_id|bookmaker|market|value_name'.
    Кэф (odd_at_prediction) подтягивается из odds_snapshots как самый свежий.
    comment — необязательный общий комментарий для всех выбранных.
    """
    if not selected:
        return RedirectResponse(url="/matches", status_code=303)

    comment_clean = comment.strip() or None
    conn = get_db()
    created = 0
    try:
        cursor = conn.cursor()
        for item in selected:
            parts = item.split("|")
            if len(parts) != 4:
                continue
            fid_s, bookmaker, market, value_name = parts
            try:
                fixture_id = int(fid_s)
            except ValueError:
                continue

            cursor.execute("""
                SELECT odd FROM odds_snapshots
                WHERE fixture_id = ? AND bookmaker = ? AND market = ? AND value_name = ?
                ORDER BY created_at DESC LIMIT 1
            """, (fixture_id, bookmaker, market, value_name))
            row = cursor.fetchone()
            odd_at_prediction = row["odd"] if row else None

            cursor.execute("""
                INSERT INTO predictions
                    (fixture_id, bookmaker, market, value_name, odd_at_prediction, prediction, status, created_at)
                VALUES (?, ?, ?, ?, ?, ?, 'pending', datetime('now'))
            """, (fixture_id, bookmaker, market, value_name, odd_at_prediction, comment_clean))
            created += 1
        conn.commit()
    except sqlite3.IntegrityError as e:
        print("Ошибка вставки прогноза:", e)
    finally:
        conn.close()

    print(f"Создано прогнозов: {created}")
    return RedirectResponse(url="/predictions", status_code=303)