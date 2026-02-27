from __future__ import annotations

import logging
from dataclasses import dataclass
from datetime import datetime, time, timedelta

from telegram.constants import ParseMode
from telegram.ext import ContextTypes

from src.bot.messages import build_digest_messages
from src.config import AppConfig
from src.parser.krisha_scraper import KrishaScraper
from src.services.dedup import DedupService
from src.services.excel_export import export_catalog_to_xlsx
from src.services.filtering import apply_business_rules
from src.storage.sqlite_repo import SqliteRepository

logger = logging.getLogger(__name__)

BOT_STATE_CHAT_ID = "subscribed_chat_id"
BOT_STATE_IS_ACTIVE = "is_active"
BOT_STATE_LAST_SUCCESS_AT = "last_successful_parse_at"

JOB_NAME_DAILY_DIGEST = "daily-digest"
JOB_NAME_DIGEST_RETRY = "daily-digest-retry"


@dataclass
class SchedulerServices:
    config: AppConfig
    scraper: KrishaScraper
    dedup: DedupService
    repo: SqliteRepository | None
    subscribed_chat_id: int | None = None
    is_active: bool = False


async def run_daily_digest(context: ContextTypes.DEFAULT_TYPE) -> None:
    services: SchedulerServices = context.application.bot_data["services"]

    if services.repo:
        chat_id = services.repo.get_state(BOT_STATE_CHAT_ID)
        is_active = services.repo.get_state(BOT_STATE_IS_ACTIVE) == "true"
    else:
        chat_id = str(services.subscribed_chat_id) if services.subscribed_chat_id else None
        is_active = services.is_active

    if not chat_id or not is_active:
        logger.info("Digest skipped: chat_id or active flag missing")
        return

    retry_count = _extract_retry_count(context)

    try:
        html_pages = services.scraper.fetch_raw_pages()
        if not html_pages:
            await _handle_source_unavailable(context, services, int(chat_id), retry_count)
            return

        _clear_retry_jobs(context)

        listings, stats = services.scraper.parse_listings(html_pages)
        filtered = apply_business_rules(listings, services.config)
        new_items = services.dedup.get_new_listings(filtered)
        catalog_inserted = 0
        if services.repo:
            catalog_inserted = services.repo.upsert_catalog_listings(filtered)
            if services.config.auto_export_on_update and catalog_inserted > 0:
                export_catalog_to_xlsx(
                    services.config.export_xlsx_path,
                    services.repo.get_catalog_listings(),
                )

        logger.info(
            "Digest metrics pages=%s parsed=%s filtered=%s new=%s retry_count=%s",
            stats.pages_fetched,
            stats.listings_parsed,
            len(filtered),
            len(new_items),
            retry_count,
        )
        logger.info("Catalog update inserted=%s", catalog_inserted)

        success_dt = datetime.now(services.config.tzinfo)
        if services.repo:
            services.repo.set_state(BOT_STATE_LAST_SUCCESS_AT, success_dt.isoformat())

        messages = build_digest_messages(
            new_items,
            services.config.days_to_search,
            last_successful_parse_label=_format_dt(success_dt),
        )
        for message in messages:
            await context.bot.send_message(
                chat_id=int(chat_id),
                text=message,
                parse_mode=ParseMode.HTML,
                disable_web_page_preview=True,
            )
    except Exception:
        logger.exception("Failed to run daily digest")
        if services.config.alert_on_parse_failure and chat_id:
            await _send_alert(
                context,
                int(chat_id),
                "Ошибка при формировании дайджеста. Проверьте логи бота.",
            )


async def _handle_source_unavailable(
    context: ContextTypes.DEFAULT_TYPE,
    services: SchedulerServices,
    chat_id: int,
    retry_count: int,
) -> None:
    max_attempts = services.config.source_retry_attempts
    delay_sec = services.config.source_retry_delay_sec

    if services.config.alert_on_empty_pages:
        if retry_count + 1 < max_attempts:
            await _send_alert(
                context,
                chat_id,
                (
                    "Источник krisha.kz временно недоступен. "
                    f"Повторю через {delay_sec // 60} мин "
                    f"(попытка {retry_count + 1}/{max_attempts})."
                ),
            )
        else:
            await _send_alert(
                context,
                chat_id,
                (
                    "Источник krisha.kz недоступен после повторных попыток. "
                    "Ожидаю следующий плановый запуск."
                ),
            )

    if retry_count + 1 < max_attempts:
        _schedule_retry(context, delay_sec, retry_count + 1)


def _schedule_retry(
    context: ContextTypes.DEFAULT_TYPE,
    delay_sec: int,
    retry_count: int,
) -> None:
    _clear_retry_jobs(context)
    run_at = datetime.now() + timedelta(seconds=delay_sec)
    context.application.job_queue.run_once(
        run_daily_digest,
        when=run_at,
        name=JOB_NAME_DIGEST_RETRY,
        data={"retry_count": retry_count},
    )
    logger.warning("Scheduled retry job in %s sec (retry_count=%s)", delay_sec, retry_count)


def _clear_retry_jobs(context: ContextTypes.DEFAULT_TYPE) -> None:
    for job in context.application.job_queue.get_jobs_by_name(JOB_NAME_DIGEST_RETRY):
        job.schedule_removal()


def _extract_retry_count(context: ContextTypes.DEFAULT_TYPE) -> int:
    job = getattr(context, "job", None)
    if not job or not isinstance(job.data, dict):
        return 0
    value = job.data.get("retry_count", 0)
    if isinstance(value, int) and value >= 0:
        return value
    return 0


def _format_dt(value: datetime) -> str:
    return value.strftime("%Y-%m-%d %H:%M %Z")


async def _send_alert(
    context: ContextTypes.DEFAULT_TYPE, chat_id: int, message: str
) -> None:
    await context.bot.send_message(
        chat_id=chat_id,
        text=f"⚠️ <b>ALERT</b>: {message}",
        parse_mode=ParseMode.HTML,
    )



def ensure_daily_job(application, config: AppConfig) -> None:
    for job in application.job_queue.get_jobs_by_name(JOB_NAME_DAILY_DIGEST):
        job.schedule_removal()

    application.job_queue.run_daily(
        run_daily_digest,
        time=time(hour=config.send_hour, minute=config.send_minute, tzinfo=config.tzinfo),
        name=JOB_NAME_DAILY_DIGEST,
    )
