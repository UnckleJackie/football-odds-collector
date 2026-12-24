# Football Odds Collector

Сбор коэффициентов букмекеров через API-Sports, отображение на сайте (FastAPI + Jinja2),
отправка прогнозов в Telegram, обновление результатов по окончании матчей.

## Стек
- Python 3.12+
- FastAPI + Jinja2 (веб)
- SQLite (БД)
- requests (HTTP, Telegram Bot API)
- schedule (планировщик)
- python-dotenv (секреты)

## Возможности
- Сбор коэффициентов раз в 3 часа (фильтр по букмекерам, рынкам, лигам)
- Сайт: таблица матчей с открытием/текущим коэффициентом и стрелкой изменения
- Форма прогноза → отправка в Telegram
- Статистика по прогнозам
- Обновление результатов по окончании матчей (FT/AET/PEN)
- Очередь уведомлений через БД (status: pending → sent)
- Чекбоксы в таблице /matches: отметить строки → «Отправить в бот» → прогнозы создаются и уходят в Telegram

## Установка
    python -m venv venv
    venv\Scripts\Activate.ps1
    pip install -r requirements.txt
    copy .env.example .env  # заполнить ключи
    python db_init.py

## Запуск
- python collect.py — собрать данные
- uvicorn app:app --reload — веб-сервер (http://127.0.0.1:8000)
- python notifier.py — отправка прогнозов в Telegram
- python results_updater.py — обновить результаты
- python scheduler.py — всё по расписанию (collect — 3ч, results — 6ч)

## Переменные окружения (.env)
Скопируй .env.example в .env и заполни:
- API_SPORTS_KEY — ключ API-Sports (https://api-sports.io)
- TELEGRAM_TOKEN — токен бота от @BotFather
- TELEGRAM_CHAT_ID — ID чата/канала для уведомлений

## Деплой (демо)
Локальный сервер публикуется через CloudPub (туннель, работает из РФ):
1. uvicorn app:app --reload
2. в отдельном окне: CloudPub → HTTP → порт 8000

Для постоянного хостинга — VPS + systemd + nginx (в планах).

## Структура проекта
    learning-api/
    ├── app.py                # FastAPI: маршруты, шаблоны
    ├── collect.py            # сбор коэффициентов из API
    ├── notifier.py           # отправка прогнозов в Telegram
    ├── results_updater.py    # обновление результатов матчей
    ├── scheduler.py          # планировщик (schedule)
    ├── db_init.py            # инициализация БД (таблицы, индексы, WAL)
    ├── requirements.txt
    ├── .env.example
    ├── templates/            # Jinja2-шаблоны
    │   ├── index.html
    │   ├── matches.html
    │   ├── prediction_new.html
    │   ├── predictions.html
    │   └── stats.html
    ├── tools/                # диагностика (bot_send_test.py, diagnose_odds.py)
    ├── archive/              # учебные файлы (не в деплое)
    └── docs/                 # документация, скриншоты

## База данных (SQLite)
- fixtures — матчи (id, лига, команды, дата, статус)
- odds_snapshots — снимки коэффициентов (fixture_id, bookmaker, market, value_name, odd, created_at)
- predictions — прогнозы (fixture_id, prediction, status, result, created_at, sent_at)

## Скриншоты

### Матчи и коэффициенты (фильтры, пагинация, история)
![Матчи](docs/screenshots/Screen_matches_01.png)

### Форма прогноза (зависимые выпадающие списки)
![Новый прогноз](docs/screenshots/Screen_prediction_new_01.png)

### Список прогнозов со статусами и результатами
![Прогнозы](docs/screenshots/Screen_predictions_01.png)

### Уведомление в Telegram
![Telegram](docs/screenshots/Screen_bot_01.png)

## Лицензия
MIT