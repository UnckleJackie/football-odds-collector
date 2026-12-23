from fastapi import FastAPI, Request, Form
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.templating import Jinja2Templates
import sqlite3

app = FastAPI()
templates = Jinja2Templates(directory="templates")

def get_db():
    conn = sqlite3.connect("football.db")
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn

@app.get("/", response_class=HTMLResponse)
def index(request: Request):
    """Главная страница - приветствие."""
    return templates.TemplateResponse(
        request=request,
        name="index.html",
        context={"title": "Футбольный сборщик", "message": "Сервер работает!"}
    )

@app.get("/health", response_class=HTMLResponse)
def health():
    """Проверка, что сервер жив."""
    return "<h1>OK</h1><p>Сервер работает.</p>"

@app.get("/matches", response_class=HTMLResponse)
def matches(request: Request):
    """Страница со списком матчей и коэффициенты."""
    conn = get_db()
    try:
        cursor = conn.cursor()
        
        cursor.execute("""
        SELECT
            f.id AS fixture_id,
            f.home_team,
            f.away_team,
            f.match_date,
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
        GROUP BY o.fixture_id, o.bookmaker, o.market, o.value_name
        ORDER BY f.match_date, o.bookmaker, o.market, o.value_name
        """)
    
        rows = [dict(r) for r in cursor.fetchall()]
    finally:
        conn.close()

    return templates.TemplateResponse(
        request=request,
        name="matches.html",
        context={"rows": rows, "total": len(rows)}
    )

@app.get("/prediction/new", response_class=HTMLResponse)
def prediction_new(request: Request):
    """Страница с формой создания прогноза."""
    conn = get_db()
    try:
        cursor = conn.cursor()
        cursor.execute("""
            SELECT id, home_team, away_team, match_date
            FROM fixtures
            WHERE home_team IS NOT NULL
                AND status = 'NS'
            ORDER BY match_date ASC
            LIMIT 50
        """)
        fixtures = [dict(r) for r in cursor.fetchall()]
    finally:
        conn.close()
    return templates.TemplateResponse(
        request=request,
        name="prediction_new.html",
        context={"fixtures": fixtures}
    )


@app.post("/prediction/create")
def prediction_create(
    fixture_id: int = Form(...),
    prediction: str = Form(...)
):
    """Принять форму и сохранить прогноз."""
    if not prediction.strip():
        return RedirectResponse(url="/prediction/new", status_code=303)
    
    conn = get_db()
    try:
        cursor = conn.cursor()
        cursor.execute("""
            INSERT INTO predictions (fixture_id, prediction, status, created_at)
            VALUES (?, ?, 'pending', datetime('now'))
        """, (fixture_id, prediction))
        conn.commit()
    except sqlite3.IntegrityError:
        print(f"Прогноз на fixture_id={fixture_id} не создан: матча нет в БД")
        return RedirectResponse(url="/prediction/new", status_code=303)
    finally:
        conn.close()
    return RedirectResponse(url="/predictions", status_code=303)


@app.get("/predictions", response_class=HTMLResponse)
def predictions_list(request: Request):
    """Страница со списком всех прогнозов."""
    conn = get_db()
    try:
        cursor = conn.cursor()
        cursor.execute("""
            SELECT p.id, p.fixture_id, p.prediction, p.status, p.result, p.created_at, p.sent_at,
            f.home_team, f.away_team, f.match_date
            FROM predictions p
            LEFT JOIN fixtures f ON f.id = p.fixture_id
            ORDER BY p.created_at DESC
        """)
        rows = [dict(r) for r in cursor.fetchall()]
    finally:
        conn.close()
    return templates.TemplateResponse(
        request=request,
        name="predictions.html",
        context={"rows": rows}
    )

@app.get("/stats", response_class=HTMLResponse)
def stats(request: Request):
    """Статистика по прогнозам."""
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
