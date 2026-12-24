# Архитектура проекта

## Общая схема

    [API-Sports] <──(раз в 3ч)── [collect.py] ──► [SQLite football.db] ──► [app.py] ──► [Браузер]
                                                       │
                                                       ├──► [notifier.py] ──► [Telegram]
                                                       │
                                                       └──► [results_updater.py] ──► (обновляет result)

    [scheduler.py] — оркестратор: запускает collect (3ч) и results_updater (6ч).

## Компоненты

| Компонент | Роль |
|---|---|
| `collect.py` | Сбор коэффициентов из API-Sports, фильтр (NS, лиги, букмекеры, рынки, тоталы), запись в БД |
| `app.py` | FastAPI: маршруты `/`, `/matches`, `/prediction/new`, `/prediction/create`, `/predictions`, `/stats`, `/health` |
| `notifier.py` | Воркер: читает predictions со status='pending', отправляет в Telegram, обновляет статус |
| `results_updater.py` | Воркер: проверяет завершившиеся матчи, пишет result в predictions |
| `scheduler.py` | Оркестратор: расписание (collect — 3ч, results — 6ч) |
| `db_init.py` | Инициализация БД: таблицы, индексы, WAL |
| `migrate_add_check.py` | Миграция: добавить CHECK на status/result в predictions |
| `templates/*.html` | Jinja2-шаблоны |
| `tools/*.py` | Диагностика (bot_send_test, diagnose_odds) |

## Поток данных

1. **Сбор:** `collect.py` → `/fixtures?date=...` → фильтр NS + топ-лиги → `/odds?fixture=...` → фильтр букмекеров/рынков/тоталов → `INSERT` в `odds_snapshots` (история, не перезапись).
2. **Показ:** `/matches` → SQL с `GROUP BY` и коррелированными подзапросами → `opening` (первый снимок) и `current` (последний) → HTML-таблица со стрелкой Δ.
3. **Прогноз:** есть два способа:
   - `/prediction/new` — форма с выпадающими списками (структурированный прогноз).
   - Чекбоксы в `/matches` → `POST /prediction/create_selected` → пачка прогнозов одним действием.
4. **Уведомление:** `notifier.py` (раз в 60с) → `SELECT ... WHERE status='pending'` → `sendMessage` в Telegram → `UPDATE status='sent'`.
5. **Результат:** `results_updater.py` → для `sent`-прогнозов без `result` → `/fixtures?id=...` → если статус FT/AET/PEN → `evaluate_prediction` → `UPDATE result`.
6. **Статистика:** `/stats` → `GROUP BY result` + `COUNT(*)`.

## База данных (SQLite)

### fixtures
| Поле | Тип | Назначение |
|---|---|---|
| id | INTEGER PK | ID матча от API |
| league_id | INTEGER | ID лиги |
| league_name | TEXT | Название лиги |
| home_team, away_team | TEXT | Команды |
| match_date | TEXT (ISO) | Дата/время начала |
| status | TEXT | NS / 1H / 2H / FT / ... |
| created_at | TEXT (ISO) | Когда записали |

### odds_snapshots
| Поле | Тип | Назначение |
|---|---|---|
| id | INTEGER PK AUTOINCREMENT | ID снимка |
| fixture_id | INTEGER FK → fixtures.id | Матч |
| bookmaker | TEXT | Имя букмекера |
| market | TEXT | Match Winner / Double Chance / Goals Over/Under / Asian Handicap |
| value_name | TEXT | Home / Draw / Away / Over 2.5 / ... |
| odd | REAL | Коэффициент |
| created_at | TEXT (ISO) | Время снимка |

**Ключевая идея:** каждый сбор добавляет **новые строки**, старые не удаляются. «Открытие» = `MIN(created_at)`, «текущий» = `MAX(created_at)` для группы `(fixture_id, bookmaker, market, value_name)`.

### predictions
| Поле | Тип | Назначение |
|---|---|---|
| id | INTEGER PK AUTOINCREMENT | ID прогноза |
| fixture_id | INTEGER FK → fixtures.id | Матч |
| prediction | TEXT | Текст прогноза (П1, Over 2.5, ...) |
| status | TEXT CHECK ('pending','sent') | Статус отправки |
| result | TEXT CHECK (NULL, 'win','lose','void','unknown') | Результат |
| created_at | TEXT (ISO) | Когда создан |
| sent_at | TEXT (ISO) | Когда отправлен |

## Очередь уведомлений через БД

`app.py` и `notifier.py` **не знают друг о друге** — общаются через таблицу `predictions`:
- сайт пишет `status='pending'`,
- notifier читает `pending` и меняет на `sent`.

Это устойчиво: если notifier упал — прогнозы ждут в БД; если сайт недоступен — notifier просто не находит новых. Как очередь в ресторане: повар ставит на полку, официант забирает.

## Конфигурация и секреты

- `.env` (не в git): `API_SPORTS_KEY`, `TELEGRAM_TOKEN`, `TELEGRAM_CHAT_ID`.
- `.env.example` (в git): имена без значений.
- `.gitignore`: `.env`, `*.db*`, `venv/`, `__pycache__/`, `archive/`, `*.json`, `*.db-wal`, `*.db-shm`.

## Известные ограничения (MVP)

- `evaluate_prediction` — эвристика по тексту; не покрывает форы, двойной исход, точный счёт (→ `unknown`).
- Прогнозы — свободный текст; в планах: структурированные (`market` + `value_name` в `predictions`).
- `/matches` без пагинации (LIMIT 500); в планах: пагинация + фильтры на сайте.
- `BOOKMAKERS`, `TOP_LEAGUES`, `MAX_MATCHES` — константы в коде; в планах: вынести в `.env`.
- Демо-деплой через CloudPub (временная ссылка); в планах: VPS + systemd + nginx.