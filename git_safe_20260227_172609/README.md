# Krisha.kz Telegram Bot (MVP)

Telegram-бот для ежедневной отправки новых объявлений по фильтрам из `.env`.

## Что умеет

- Парсит `krisha.kz` через `requests + BeautifulSoup`
- Фильтрует объявления по:
  - `CITY`
  - `ROOMS`
  - `MIN_SQUARE`
  - `MAX_PRICE_PER_SQUARE`
  - `DAYS_TO_SEARCH`
- Удаляет дубликаты через SQLite (`SAVE_TO_DB=true`)
- Отправляет ежедневный дайджест в `SEND_HOUR:SEND_MINUTE` (`TIMEZONE`)
- Форматирует сообщения в HTML (`<b>`, кликабельные ссылки)
- Делит длинные дайджесты на несколько сообщений (лимит Telegram 4096)
- Отправляет ALERT в Telegram при сбое парсинга/пустых страницах (опционально)
- Команды: `/start`, `/help`, `/stop`, `/run_now`, `/report_all`

## Установка

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
```

Заполните `TELEGRAM_API_KEY` в `.env`.

## Запуск

```bash
python -m src.main
```

## Тесты

```bash
pytest -q
```

## Деплой (systemd)

1. Создайте сервис с `Restart=always`
2. Рабочая директория: репозиторий проекта
3. Команда запуска: `python -m src.main`
4. Убедитесь, что `.env` заполнен и доступна запись в `DB_PATH`

## Важные замечания

- MVP рассчитан на одного владельца (single-owner).
- Если `SAVE_TO_DB=false`, дедуп работает только в памяти процесса.
- Если `published_at` не удалось распарсить, используется время парсинга.
- Логи пишутся в stdout и (по умолчанию) в `./logs/bot.log`.


## Новые параметры

- `MAX_TOTAL_PRICE` — максимум общей цены (по умолчанию `65000000`)
- `MAX_PAGES` — лимит страниц для ежедневного режима
- `FULL_SCAN_MAX_PAGES` — лимит страниц для `/report_all`

`/run_now` использует ежедневный режим (с фильтром по дате), `/report_all` собирает все подходящие по страницам без ограничения по дате.
