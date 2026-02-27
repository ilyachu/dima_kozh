from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path
from zoneinfo import ZoneInfo

from dotenv import load_dotenv


@dataclass(frozen=True)
class AppConfig:
    telegram_api_key: str
    city: str = "Астана"
    rooms: int = 4
    min_square: float = 95.0
    max_price_per_square: int = 600_000
    max_total_price: int = 65_000_000
    days_to_search: int = 1
    date_filter_mode: str = "rolling"
    use_detail_created_at: bool = True
    send_hour: int = 9
    send_minute: int = 0
    timezone: str = "Asia/Almaty"
    save_to_db: bool = True
    db_path: Path = Path("./data/listings.db")
    user_agent: str = (
        "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/122.0.0.0 Safari/537.36"
    )
    request_timeout_sec: int = 20
    max_pages: int = 3
    full_scan_max_pages: int = 100
    export_xlsx_path: Path = Path("./exports/krisha_catalog.xlsx")
    auto_export_on_update: bool = True
    log_level: str = "INFO"
    log_to_file: bool = True
    log_file_path: Path = Path("./logs/bot.log")
    alert_on_parse_failure: bool = True
    alert_on_empty_pages: bool = True
    source_retry_attempts: int = 3
    source_retry_delay_sec: int = 300

    @property
    def tzinfo(self) -> ZoneInfo:
        return ZoneInfo(self.timezone)



def _as_bool(value: str | None, default: bool) -> bool:
    if value is None:
        return default
    return value.strip().lower() in {"1", "true", "yes", "on"}



def load_config() -> AppConfig:
    load_dotenv()

    token = os.getenv("TELEGRAM_API_KEY", "").strip()
    if not token:
        raise ValueError("TELEGRAM_API_KEY is required")

    cfg = AppConfig(
        telegram_api_key=token,
        city=os.getenv("CITY", "Астана").strip() or "Астана",
        rooms=int(os.getenv("ROOMS", "4")),
        min_square=float(os.getenv("MIN_SQUARE", "95")),
        max_price_per_square=int(os.getenv("MAX_PRICE_PER_SQUARE", "600000")),
        max_total_price=max(int(os.getenv("MAX_TOTAL_PRICE", "65000000")), 1),
        days_to_search=max(int(os.getenv("DAYS_TO_SEARCH", "1")), 1),
        date_filter_mode=os.getenv("DATE_FILTER_MODE", "rolling").strip().lower() or "rolling",
        use_detail_created_at=_as_bool(os.getenv("USE_DETAIL_CREATED_AT"), True),
        send_hour=int(os.getenv("SEND_HOUR", "9")),
        send_minute=int(os.getenv("SEND_MINUTE", "0")),
        timezone=os.getenv("TIMEZONE", "Asia/Almaty"),
        save_to_db=_as_bool(os.getenv("SAVE_TO_DB"), True),
        db_path=Path(os.getenv("DB_PATH", "./data/listings.db")),
        user_agent=os.getenv(
            "USER_AGENT",
            (
                "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
                "AppleWebKit/537.36 (KHTML, like Gecko) "
                "Chrome/122.0.0.0 Safari/537.36"
            ),
        ),
        request_timeout_sec=max(int(os.getenv("REQUEST_TIMEOUT_SEC", "20")), 1),
        max_pages=max(int(os.getenv("MAX_PAGES", "3")), 1),
        full_scan_max_pages=max(int(os.getenv("FULL_SCAN_MAX_PAGES", "100")), 1),
        export_xlsx_path=Path(os.getenv("EXPORT_XLSX_PATH", "./exports/krisha_catalog.xlsx")),
        auto_export_on_update=_as_bool(os.getenv("AUTO_EXPORT_ON_UPDATE"), True),
        log_level=os.getenv("LOG_LEVEL", "INFO").upper(),
        log_to_file=_as_bool(os.getenv("LOG_TO_FILE"), True),
        log_file_path=Path(os.getenv("LOG_FILE_PATH", "./logs/bot.log")),
        alert_on_parse_failure=_as_bool(os.getenv("ALERT_ON_PARSE_FAILURE"), True),
        alert_on_empty_pages=_as_bool(os.getenv("ALERT_ON_EMPTY_PAGES"), True),
        source_retry_attempts=max(int(os.getenv("SOURCE_RETRY_ATTEMPTS", "3")), 1),
        source_retry_delay_sec=max(int(os.getenv("SOURCE_RETRY_DELAY_SEC", "300")), 60),
    )

    cfg.db_path.parent.mkdir(parents=True, exist_ok=True)
    cfg.log_file_path.parent.mkdir(parents=True, exist_ok=True)
    cfg.export_xlsx_path.parent.mkdir(parents=True, exist_ok=True)
    return cfg
