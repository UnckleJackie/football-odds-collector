# Football Odds Collector

Сбор коэффициентов букмекеров через API-Sports, отображение на сайте, отправка прогнозов в Telegram.

## Стек
 - Python 3.x
 - FastAPI + Jinja2 (веб)
 - SQLite (база)
 - requests (HTTP)
 - python-telegram-bot / requests (Telegram)
 - schedule (планировщик)

 ## Установка
 1. 'python -m venv venv'
 2. 'venv\Scripts\Activate.ps1'
 3. 'pip install -r requirements.txt'
 4. Создать '.env' с ключами (см. '.env.example')

 ## Запуск
 - 'python db_init.py' - создать таблицы
 - 'python collect.py' - собрать данные
 - 'uvicorn app:app --reload' - веб-сервер
 - 'python notifier.py' - отправка прогнозов в Telegram
 - 'python results_updater.py' - обновить результаты
 - 'python scheduler.py' - все по расписанию