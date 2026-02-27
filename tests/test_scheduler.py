from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from zoneinfo import ZoneInfo

import pytest

from src.bot.scheduler import SchedulerServices, run_daily_digest
from src.config import AppConfig
from src.models import Listing


@dataclass
class DummyStats:
    pages_fetched: int
    listings_parsed: int


class DummyScraper:
    def fetch_raw_pages(self):
        return ["<html></html>"]

    def parse_listings(self, html_pages):
        now = datetime.now(ZoneInfo("Asia/Almaty"))
        listing = Listing(
            id="1",
            title="4-комн. квартира, 100 м²",
            url="https://krisha.kz/a/show/1",
            description="desc",
            city="Астана",
            rooms=4,
            area_m2=100.0,
            price_total_kzt=50_000_000,
            price_per_m2_kzt=500_000,
            published_at=now,
            parsed_at=now,
        )
        return [listing], DummyStats(1, 1)


class DummyDedup:
    def get_new_listings(self, listings):
        return listings


class DummyBot:
    def __init__(self):
        self.sent = []

    async def send_message(self, chat_id, text, **kwargs):
        self.sent.append((chat_id, text, kwargs))


class DummyJob:
    def __init__(self):
        self.removed = False

    def schedule_removal(self):
        self.removed = True


class DummyJobQueue:
    def __init__(self):
        self.jobs = {"daily-digest-retry": []}
        self.once_calls = []

    def get_jobs_by_name(self, name):
        return self.jobs.get(name, [])

    def run_once(self, callback, when, name, data):
        self.once_calls.append((callback, when, name, data))
        self.jobs.setdefault(name, []).append(DummyJob())


class DummyApplication:
    def __init__(self, services):
        self.bot_data = {"services": services}
        self.job_queue = DummyJobQueue()


class DummyContext:
    def __init__(self, services):
        self.application = DummyApplication(services)
        self.bot = DummyBot()


@pytest.mark.asyncio
async def test_run_daily_digest_without_repo_uses_in_memory_state():
    cfg = AppConfig(telegram_api_key="x")
    services = SchedulerServices(
        config=cfg,
        scraper=DummyScraper(),
        dedup=DummyDedup(),
        repo=None,
        subscribed_chat_id=123,
        is_active=True,
    )

    ctx = DummyContext(services)
    await run_daily_digest(ctx)

    assert len(ctx.bot.sent) >= 1
    assert ctx.bot.sent[0][0] == 123
