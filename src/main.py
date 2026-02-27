from __future__ import annotations

import logging
from logging.handlers import RotatingFileHandler

from telegram.ext import Application, CommandHandler

from src.bot.handlers import (
    help_command,
    report_all_command,
    run_now_command,
    start_command,
    stop_command,
)
from src.bot.scheduler import SchedulerServices, ensure_daily_job
from src.config import load_config
from src.parser.krisha_scraper import KrishaScraper
from src.services.dedup import DedupService
from src.storage.sqlite_repo import SqliteRepository



def setup_logging(level: str, log_to_file: bool, log_file_path: str) -> None:
    formatter = logging.Formatter("%(asctime)s %(levelname)s %(name)s %(message)s")
    root = logging.getLogger()
    root.setLevel(getattr(logging, level, logging.INFO))
    root.handlers.clear()

    stream_handler = logging.StreamHandler()
    stream_handler.setFormatter(formatter)
    root.addHandler(stream_handler)

    if log_to_file:
        file_handler = RotatingFileHandler(
            log_file_path,
            maxBytes=5 * 1024 * 1024,
            backupCount=3,
            encoding="utf-8",
        )
        file_handler.setFormatter(formatter)
        root.addHandler(file_handler)



def main() -> None:
    config = load_config()
    setup_logging(config.log_level, config.log_to_file, str(config.log_file_path))

    repo = SqliteRepository(config.db_path) if config.save_to_db else None
    if repo:
        repo.init_db()

    scraper = KrishaScraper(config)
    dedup = DedupService(save_to_db=config.save_to_db, repo=repo)

    app = Application.builder().token(config.telegram_api_key).build()
    app.bot_data["services"] = SchedulerServices(
        config=config,
        scraper=scraper,
        dedup=dedup,
        repo=repo,
    )

    app.add_handler(CommandHandler("start", start_command))
    app.add_handler(CommandHandler("help", help_command))
    app.add_handler(CommandHandler("stop", stop_command))
    app.add_handler(CommandHandler("run_now", run_now_command))
    app.add_handler(CommandHandler("report_all", report_all_command))

    ensure_daily_job(app, config)

    app.run_polling()


if __name__ == "__main__":
    main()
