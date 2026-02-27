# Krisha.kz Telegram Bot

Telegram-бот для парсинга `krisha.kz`, фильтрации объявлений и отправки уведомлений в Telegram.

## Возможности

- Парсинг `krisha.kz` (`requests + BeautifulSoup`)
- Фильтры через `.env`:
  - `CITY`, `ROOMS`, `MIN_SQUARE`
  - `MAX_PRICE_PER_SQUARE`, `MAX_TOTAL_PRICE`
  - режим даты: `DATE_FILTER_MODE` (`rolling`/`calendar_yesterday`)
- Ежедневный дайджест в Telegram (JobQueue)
- Команды: `/start`, `/help`, `/stop`, `/run_now`, `/report_all`
- Дедуп новых объявлений (`listings_seen`)
- Каталог объявлений с накоплением (`listings_catalog`)
- Экспорт Excel/CSV
- ALERT + авто-ретраи при недоступности источника

## Локальный запуск

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
python -m src.main
```

## Docker запуск

```bash
cp .env.example .env
# заполните TELEGRAM_API_KEY и фильтры

docker compose up -d --build
```

Остановка:

```bash
docker compose down
```

## Важные env параметры

- `SEND_HOUR`, `SEND_MINUTE`, `TIMEZONE` — ежедневная отправка
- `MAX_PAGES` — лимит страниц daily режима
- `FULL_SCAN_MAX_PAGES` — лимит страниц для `/report_all`
- `MAX_TOTAL_PRICE` — фильтр по общей цене
- `EXPORT_XLSX_PATH` — путь итогового Excel
- `AUTO_EXPORT_ON_UPDATE` — автоэкспорт при пополнении каталога

## Передача заказчику

Чтобы передача прошла безопасно и понятно, используйте два отдельных архива.

Первый архив — с программой:
- исходный код
- инструкция по запуску
- настройки без секретных ключей

Второй архив — с данными:
- текущая база объявлений
- последние выгрузки таблиц

Рекомендуемый порядок:
1. Передать заказчику архив с программой.
2. Передать архив с данными отдельным защищенным способом.
3. После передачи обновить ключ Telegram-бота на новый.

## systemd (опционально)

Шаблон сервиса для Docker Compose:
- `deploy/krisha-bot.service`

