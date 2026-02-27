from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

from src.config import AppConfig
from src.models import Listing
from src.services.filtering import apply_business_rules



def _listing(**kwargs):
    now = datetime.now(ZoneInfo("Asia/Almaty"))
    data = {
        "id": "1",
        "title": "4-комн. квартира, 100 м²",
        "url": "https://krisha.kz/a/show/1",
        "description": "desc",
        "city": "Астана",
        "rooms": 4,
        "area_m2": 100.0,
        "price_total_kzt": 50_000_000,
        "price_per_m2_kzt": 500_000,
        "published_at": now,
        "parsed_at": now,
    }
    data.update(kwargs)
    return Listing(**data)



def test_apply_business_rules_happy_path():
    cfg = AppConfig(telegram_api_key="x")
    listings = [_listing()]
    result = apply_business_rules(listings, cfg)
    assert len(result) == 1



def test_apply_business_rules_filters_old_and_expensive():
    cfg = AppConfig(telegram_api_key="x")
    old = _listing(id="2", published_at=datetime.now(ZoneInfo("Asia/Almaty")) - timedelta(days=7))
    expensive = _listing(id="3", price_per_m2_kzt=900_000)
    result = apply_business_rules([old, expensive], cfg)
    assert result == []


def test_apply_business_rules_calendar_yesterday_mode():
    tz = ZoneInfo("Asia/Almaty")
    now = datetime(2026, 2, 27, 12, 0, tzinfo=tz)
    cfg = AppConfig(telegram_api_key="x", date_filter_mode="calendar_yesterday")

    in_yesterday = _listing(id="10", published_at=datetime(2026, 2, 26, 14, 0, tzinfo=tz))
    in_today = _listing(id="11", published_at=datetime(2026, 2, 27, 9, 0, tzinfo=tz))
    in_two_days_ago = _listing(id="12", published_at=datetime(2026, 2, 25, 20, 0, tzinfo=tz))

    result = apply_business_rules([in_yesterday, in_today, in_two_days_ago], cfg, now=now)
    assert [x.id for x in result] == ["10"]


def test_apply_business_rules_filters_by_max_total_price():
    cfg = AppConfig(telegram_api_key="x", max_total_price=65_000_000)
    ok_item = _listing(id="20", price_total_kzt=60_000_000)
    expensive = _listing(id="21", price_total_kzt=80_000_000)
    result = apply_business_rules([ok_item, expensive], cfg)
    assert [x.id for x in result] == ["20"]


def test_apply_business_rules_can_skip_date_window():
    tz = ZoneInfo("Asia/Almaty")
    now = datetime(2026, 2, 27, 12, 0, tzinfo=tz)
    cfg = AppConfig(telegram_api_key="x", date_filter_mode="calendar_yesterday")
    today_item = _listing(id="30", published_at=datetime(2026, 2, 27, 8, 0, tzinfo=tz))

    result = apply_business_rules([today_item], cfg, now=now, enforce_date_window=False)
    assert [x.id for x in result] == ["30"]
