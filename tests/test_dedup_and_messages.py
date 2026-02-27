from datetime import datetime
from zoneinfo import ZoneInfo

from src.bot.messages import build_digest_messages
from src.models import Listing
from src.services.dedup import DedupService



def _listing(i: int):
    now = datetime.now(ZoneInfo("Asia/Almaty"))
    return Listing(
        id=str(i),
        title=f"4-комн. квартира, {95 + i} м²",
        url=f"https://krisha.kz/a/show/{i}",
        description="Просторная квартира",
        city="Астана",
        rooms=4,
        area_m2=100.0,
        price_total_kzt=50_000_000,
        price_per_m2_kzt=500_000,
        published_at=now,
        parsed_at=now,
    )



def test_memory_dedup():
    svc = DedupService(save_to_db=False, repo=None)
    data = [_listing(1), _listing(2)]
    assert len(svc.get_new_listings(data)) == 2
    assert len(svc.get_new_listings(data)) == 0



def test_message_chunking_and_content():
    listings = [_listing(i) for i in range(1, 20)]
    messages = build_digest_messages(listings, days_to_search=1)
    assert len(messages) >= 1
    assert messages[0].startswith("🏠")
    assert "<b>" in messages[0]
    assert "<a href=" in "".join(messages)
    assert all(len(m) <= 4096 for m in messages)


def test_description_not_cut_to_220_by_default():
    item = _listing(999)
    item.description = " ".join(["Описание"] * 80)  # noticeably longer than 220 chars
    messages = build_digest_messages([item], days_to_search=1)
    joined = "".join(messages)
    assert "Описание Описание Описание" in joined


def test_header_contains_last_successful_parse_label():
    item = _listing(1)
    messages = build_digest_messages(
        [item],
        days_to_search=1,
        last_successful_parse_label="2026-02-27 12:30 +05",
    )
    assert "Последний успешный парсинг" in messages[0]
