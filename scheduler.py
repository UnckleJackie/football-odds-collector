import schedule
import time
from collect import run_collection
from results_updater import update_results

def main():
    """Точка входа планировщика.

    Регистрирует задачи (collect — 3ч, results — 6ч), делает первый
    запуск сразу, затем крутит цикл с run_pending() раз в минуту.
    """
    schedule.every(3).hours.do(run_collection)
    schedule.every(6).hours.do(update_results)

    print("Планировщик запущен. Первый сбор - сейчас, дальше каждые 3 часа.")
    print("Обновление результатов - каждые 6 часов.")
    print("Чтобы остановить - нажми Ctrl+C в терминале.\n")

    # Сразу запустить один раз, не ждать 3 часа
    run_collection()
    update_results()

    # Бесконечный цикл: проверить, не пора ли запускать задачу
    while True:
        try:
            schedule.run_pending()
        except Exception as e:
            print(f"Ошибка планировщика: {e}")
        time.sleep(60) # проверяем раз в минуту


if __name__ == "__main__":
    main()