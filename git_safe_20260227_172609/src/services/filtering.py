from __future__ import annotations

from datetime import datetime, timedelta

from src.config import AppConfig
from src.models import Listing



def _is_in_window(candidate_dt: datetime, config: AppConfig, now: datetime) -> bool:
    if config.date_filter_mode == "calendar_yesterday":
        today_start = now.replace(hour=0, minute=0, second=0, microsecond=0)
        yesterday_start = today_start - timedelta(days=1)
        return yesterday_start <= candidate_dt < today_start

    min_publish_dt = now - timedelta(days=config.days_to_search)
    return candidate_dt >= min_publish_dt



def apply_business_rules(
    listings: list[Listing],
    config: AppConfig,
    now: datetime | None = None,
    enforce_date_window: bool = True,
) -> list[Listing]:
    if now is None:
        now = datetime.now(config.tzinfo)

    filtered: list[Listing] = []
    for listing in listings:
        if listing.rooms is not None and listing.rooms != config.rooms:
            continue
        if listing.area_m2 is None or listing.area_m2 < config.min_square:
            continue
        if (
            listing.price_per_m2_kzt is None
            or listing.price_per_m2_kzt > config.max_price_per_square
        ):
            continue
        if (
            listing.price_total_kzt is None
            or listing.price_total_kzt > config.max_total_price
        ):
            continue

        candidate_dt = listing.published_at
        if candidate_dt is None:
            candidate_dt = listing.parsed_at.astimezone(config.tzinfo)
        elif candidate_dt.tzinfo is None:
            candidate_dt = candidate_dt.replace(tzinfo=config.tzinfo)
        else:
            candidate_dt = candidate_dt.astimezone(config.tzinfo)

        if enforce_date_window and not _is_in_window(candidate_dt, config, now):
            continue

        filtered.append(listing)

    return filtered
