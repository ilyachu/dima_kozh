from datetime import datetime
from zoneinfo import ZoneInfo

from src.parser.krisha_scraper import (
    extract_listing_id,
    parse_krisha_date,
    parse_price,
    parse_title_metrics,
)



def test_parse_price():
    assert parse_price("55 000 000 ₸") == 55000000
    assert parse_price("600 000 ₸/м²") == 600000
    assert parse_price(None) is None



def test_parse_title_metrics():
    rooms, area = parse_title_metrics("4-комн. квартира, 120 м²")
    assert rooms == 4
    assert area == 120.0



def test_extract_listing_id():
    assert extract_listing_id("https://krisha.kz/a/show/123456") == "123456"



def test_parse_krisha_date_relative():
    tz = ZoneInfo("Asia/Almaty")
    value = parse_krisha_date("сегодня, 12:00", tz)
    assert isinstance(value, datetime)


def test_parse_krisha_date_stats_format():
    tz = ZoneInfo("Asia/Almaty")
    value = parse_krisha_date("Астана 27 февр.", tz)
    assert isinstance(value, datetime)
    assert value.day == 27
    assert value.month == 2


def test_city_to_slug():
    from src.parser.krisha_scraper import city_to_slug

    assert city_to_slug('Астана') == 'astana'
    assert city_to_slug('Almaty') == 'almaty'
