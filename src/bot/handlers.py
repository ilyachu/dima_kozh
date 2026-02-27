from __future__ import annotations

from telegram import Update
from telegram.ext import ContextTypes

from src.bot.messages import build_digest_messages
from src.bot.scheduler import BOT_STATE_CHAT_ID, BOT_STATE_IS_ACTIVE, run_daily_digest
from src.services.excel_export import export_catalog_to_xlsx
from src.services.filtering import apply_business_rules


async def start_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    services = context.application.bot_data["services"]
    chat_id = str(update.effective_chat.id)
    services.subscribed_chat_id = int(chat_id)
    services.is_active = True

    if services.repo:
        services.repo.set_state(BOT_STATE_CHAT_ID, chat_id)
        services.repo.set_state(BOT_STATE_IS_ACTIVE, "true")

    await update.message.reply_text(
        "Бот активирован. Я буду отправлять ежедневную сводку.\n"
        "Команды: /help, /stop, /run_now"
    )


async def help_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    cfg = context.application.bot_data["services"].config
    await update.message.reply_text(
        "Команды:\n"
        "/start — включить ежедневные сводки\n"
        "/stop — отключить сводки\n"
        "/run_now — запустить проверку прямо сейчас\n"
        "/report_all — полный отчет по всем страницам\n"
        "/help — показать это сообщение\n\n"
        f"Текущие фильтры: {cfg.city}, {cfg.rooms} комн, от {cfg.min_square} м², "
        f"до {cfg.max_price_per_square} ₸/м², общая цена до {cfg.max_total_price} ₸, "
        f"режим дат: {cfg.date_filter_mode}."
    )


async def stop_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    services = context.application.bot_data["services"]
    services.is_active = False
    if services.repo:
        services.repo.set_state(BOT_STATE_IS_ACTIVE, "false")
    await update.message.reply_text("Ежедневные сводки отключены. Для включения используйте /start")


async def run_now_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    await update.message.reply_text("Запускаю проверку объявлений...")
    await run_daily_digest(context)


async def report_all_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    services = context.application.bot_data["services"]
    cfg = services.config
    await update.message.reply_text(
        f"Запускаю полный отчет по всем страницам (до {cfg.full_scan_max_pages})..."
    )

    html_pages = services.scraper.fetch_raw_pages(
        max_pages=cfg.full_scan_max_pages,
        stop_on_no_cards=True,
    )
    listings, stats = services.scraper.parse_listings(html_pages)
    filtered = apply_business_rules(listings, cfg, enforce_date_window=False)
    inserted = 0
    if services.repo:
        inserted = services.repo.upsert_catalog_listings(filtered)
        catalog = services.repo.get_catalog_listings()
    else:
        catalog = filtered

    xlsx_path = export_catalog_to_xlsx(cfg.export_xlsx_path, catalog)

    messages = build_digest_messages(filtered, days_to_search=cfg.days_to_search)
    for msg in messages:
        await context.bot.send_message(
            chat_id=update.effective_chat.id,
            text=msg,
            parse_mode="HTML",
            disable_web_page_preview=True,
        )
    with open(xlsx_path, "rb") as doc:
        await context.bot.send_document(
            chat_id=update.effective_chat.id,
            document=doc,
            filename=xlsx_path.name,
            caption="Полная выгрузка по фильтрам (Excel).",
        )

    await update.message.reply_text(
        f"Готово: страниц {stats.pages_fetched}, объявлений {stats.listings_parsed}, "
        f"под фильтры попало {len(filtered)}, новых в каталог добавлено {inserted}."
    )
