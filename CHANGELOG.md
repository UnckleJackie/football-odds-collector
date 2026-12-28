# Changelog

Все значимые изменения проекта. Формат — [Keep a Changelog](https://keepachangelog.com/ru/1.1.0/),
версионирование — [Semantic Versioning](https://semver.org/lang/ru/).

## [0.2.0] - 2026-12-28
### Added
- Индикатор здоровья в шапке (зелёный/красный + tooltip) (#6)
- Сортировка в `/matches` (стрелки, whitelist) (#1)
- Фильтр по команде в `/matches` (#4)
- Динамические фильтры + overlay «Подождите...» (#2)
- Редирект `/` → `/predictions` (#7)
- Пагинация `/predictions` (20/50/100/500) (#7)
- Сводная таблица `/matches/winner` (Match Winner: Home/Draw/Away в одну строку) (#3)
- Подсветка зашедшего кэфа в завершённых матчах (flat + pivot) (#5)
- Поля `fixtures.home_goals`, `fixtures.away_goals` (миграция + сохранение в `results_updater`) (#5)
- Модуль `evaluation.py` (вынос `evaluate_prediction`/`evaluate_structured`)

### Changed
- `/matches`: фильтры применяются автоматически (кнопка «Применить» — для Enter)

### Performance
- Индексы `predictions(created_at)`, `predictions(result)` (#7)

## [0.1.0] - 2026-12-25
### Added
- Индикатор здоровья в шапке (зелёный/красный + tooltip с причиной) (#6)
- Сортировка в `/matches` (стрелки в заголовках, whitelist колонок) (#1)
- Фильтр по команде в `/matches` (#4)
- Динамические фильтры (авто-применение при выборе) + overlay «Подождите...» (#2)
- Редирект `/` → `/predictions` (#7, частично)

### Added
- Пагинация `/predictions` (20/50/100/500), COUNT для total, LIMIT/OFFSET (#7)

### Performance
- Индексы `predictions(created_at)`, `predictions(result)` — ускорение `/predictions` и `/stats` (#7)

### Changed
- `/matches`: фильтры применяются автоматически, кнопка «Применить» остаётся для Enter

## [0.1.0] - 2026-12-25
### Added
- Сбор коэффициентов из API-Sports (раз в 3 часа, фильтр по статусу NS, букмекерам, рынкам, лигам).
- SQLite: `fixtures`, `odds_snapshots`, `predictions` (CHECK, FK, индексы, WAL).
- Сайт FastAPI: `/matches` (фильтры: букмекер, рынок, лига, дата; пагинация 20/50/100/500), `/prediction/new` (структурированная форма с зависимыми списками), `/predictions`, `/stats`.
- Telegram-бот: очередь на БД (`pending` → `sent`), `notifier.py`.
- `results_updater.py`: определение результатов (Match Winner, Double Chance, Over/Under, Asian Handicap) + fallback на эвристику.
- Чекбоксы в `/matches` → «Отправить в бот» (пакетное создание прогнозов).
- Документация: README, `docs/ARCHITECTURE.md`, Google-style docstrings.
- Git/GitHub: `.gitignore`, `.env.example`, скриншоты в README.
- Миграции БД: CHECK на `status`/`result`, структурированные прогнозы (без потери данных).
- Демо через CloudPub (туннель, работает из РФ).

### Fixed
- Медленная загрузка `/matches` (LIMIT, индексы, очистка старых данных).
- «? — ?» вместо команд (upsert в `save_fixture`).
- Asian Handicap для целых гандикапов (`Home -1` → void при 1:0).