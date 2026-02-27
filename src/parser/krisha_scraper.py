from __future__ import annotations

import logging
import re
import time
from hashlib import md5
from dataclasses import dataclass
from datetime import datetime, timedelta
from urllib.parse import urljoin

import requests
from bs4 import BeautifulSoup

from src.config import AppConfig
from src.models import Listing

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class ParseStats:
    pages_fetched: int
    listings_parsed: int


class KrishaScraper:
    BASE_URL = "https://krisha.kz"
    SEARCH_PATH = "/prodazha/kvartiry/"

    def __init__(self, config: AppConfig):
        self.config = config
        self.session = requests.Session()
        self.session.headers.update({"User-Agent": config.user_agent})
        self._created_at_cache: dict[str, datetime | None] = {}

    def build_search_params(self, page: int) -> dict[str, str | int]:
        return {
            "das[live.rooms]": self.config.rooms,
            "das[flat.to]": int(self.config.min_square),
            "das[price_m2.to]": self.config.max_price_per_square,
            "sort_by": "date-desc",
            "page": page,
        }

    def fetch_raw_pages(
        self,
        max_pages: int | None = None,
        stop_on_no_cards: bool = False,
    ) -> list[str]:
        page_limit = max_pages or self.config.max_pages
        pages: list[str] = []
        for url in self._build_search_urls():
            pages = []
            seen_signatures: set[str] = set()
            for page in range(1, page_limit + 1):
                params = self.build_search_params(page)
                html = self._get_with_retry(url, params=params)
                if not html:
                    break
                signature = md5(html.encode("utf-8", errors="ignore")).hexdigest()
                if signature in seen_signatures:
                    break
                seen_signatures.add(signature)
                if stop_on_no_cards and not _has_listing_cards(html):
                    break
                pages.append(html)
            if pages:
                return pages
        return pages

    def _build_search_urls(self) -> list[str]:
        city_slug = city_to_slug(self.config.city)
        urls = []
        if city_slug:
            urls.append(f"{self.BASE_URL}{self.SEARCH_PATH}{city_slug}/")
        urls.append(f"{self.BASE_URL}{self.SEARCH_PATH}")
        return urls

    def parse_listings(self, html_pages: list[str]) -> tuple[list[Listing], ParseStats]:
        listings: list[Listing] = []

        for html in html_pages:
            soup = BeautifulSoup(html, "html.parser")
            cards = soup.select("div.a-card")
            if not cards:
                cards = soup.select("div[data-id]")

            for card in cards:
                listing = self._parse_card(card)
                if listing:
                    if self.config.use_detail_created_at and self._matches_non_date_filters(listing):
                        created_at = self._resolve_created_at(listing.url)
                        if created_at is not None:
                            listing.published_at = created_at
                    listings.append(listing)

        stats = ParseStats(pages_fetched=len(html_pages), listings_parsed=len(listings))
        return listings, stats

    def _get_with_retry(self, url: str, params: dict[str, str | int]) -> str | None:
        delays = [1, 2, 4]
        for attempt, delay in enumerate(delays, start=1):
            try:
                response = self.session.get(
                    url,
                    params=params,
                    timeout=self.config.request_timeout_sec,
                )
                if response.status_code == 200 and response.text.strip():
                    return response.text
                logger.warning("Unexpected response status=%s", response.status_code)
            except requests.RequestException as exc:
                logger.warning("Request failed attempt=%s error=%s", attempt, exc)

            if attempt < len(delays):
                time.sleep(delay)

        return None

    def _resolve_created_at(self, url: str) -> datetime | None:
        if url in self._created_at_cache:
            return self._created_at_cache[url]

        delays = [0, 0.5, 1]
        created_at: datetime | None = None
        timeout = min(10, self.config.request_timeout_sec)

        for delay in delays:
            if delay:
                time.sleep(delay)
            try:
                response = self.session.get(url, timeout=timeout)
                if response.status_code != 200:
                    continue
                match = re.search(r'"createdAt"\s*:\s*"([0-9]{4}-[0-9]{2}-[0-9]{2})"', response.text)
                if not match:
                    break
                created_at = datetime.strptime(match.group(1), "%Y-%m-%d").replace(
                    tzinfo=self.config.tzinfo
                )
                break
            except requests.RequestException:
                continue

        self._created_at_cache[url] = created_at
        return created_at

    def _matches_non_date_filters(self, listing: Listing) -> bool:
        if listing.rooms is not None and listing.rooms != self.config.rooms:
            return False
        if listing.area_m2 is None or listing.area_m2 < self.config.min_square:
            return False
        if (
            listing.price_per_m2_kzt is None
            or listing.price_per_m2_kzt > self.config.max_price_per_square
        ):
            return False
        if (
            listing.price_total_kzt is None
            or listing.price_total_kzt > self.config.max_total_price
        ):
            return False
        return True

    def _parse_card(self, card) -> Listing | None:
        link_tag = card.select_one("a.a-card__title") or card.select_one("a[href*='/a/show/']")
        if not link_tag:
            return None

        raw_href = link_tag.get("href", "").strip()
        if not raw_href:
            return None

        url = urljoin(self.BASE_URL, raw_href)
        listing_id = extract_listing_id(url) or card.get("data-id")
        if not listing_id:
            return None

        title = normalize_whitespace(link_tag.get_text(" ", strip=True))

        desc_tag = card.select_one("div.a-card__text-preview") or card.select_one("p")
        description = normalize_whitespace(desc_tag.get_text(" ", strip=True)) if desc_tag else None
        subtitle_tag = card.select_one("div.a-card__subtitle")
        subtitle_text = normalize_whitespace(subtitle_tag.get_text(" ", strip=True)) if subtitle_tag else ""

        city = self.config.city
        district = extract_district(subtitle_text)

        rooms, area_m2 = parse_title_metrics(title)

        price_tag = card.select_one("div.a-card__price") or card.select_one("span.price")
        price_total_kzt = parse_price(price_tag.get_text(" ", strip=True) if price_tag else None)

        price_per_tag = (
            card.select_one("div.a-card__price span.a-card__price-per-m2")
            or card.select_one("span.price-per-sqm")
        )
        price_per_m2 = parse_price(price_per_tag.get_text(" ", strip=True) if price_per_tag else None)
        if price_per_m2 is None and price_total_kzt and area_m2:
            price_per_m2 = int(price_total_kzt / area_m2)

        published_at = extract_published_at_from_card(card, self.config.tzinfo)

        parsed_at = datetime.now(self.config.tzinfo)

        if not area_m2 or not price_total_kzt:
            logger.warning("Skipping listing id=%s due to invalid area/price", listing_id)
            return None

        return Listing(
            id=str(listing_id),
            title=title,
            url=url,
            description=description,
            city=city,
            rooms=rooms,
            area_m2=area_m2,
            price_total_kzt=price_total_kzt,
            price_per_m2_kzt=price_per_m2,
            published_at=published_at,
            parsed_at=parsed_at,
            district=district,
        )



def normalize_whitespace(value: str | None) -> str:
    if not value:
        return ""
    return re.sub(r"\s+", " ", value).strip()



def extract_listing_id(url: str) -> str | None:
    match = re.search(r"/a/show/(\d+)", url)
    if not match:
        return None
    return match.group(1)



def parse_price(value: str | None) -> int | None:
    if not value:
        return None
    cleaned = re.sub(r"[^0-9]", "", value)
    if not cleaned:
        return None
    return int(cleaned)



def parse_title_metrics(title: str) -> tuple[int | None, float | None]:
    rooms = None
    area = None

    room_match = re.search(r"(\d+)\s*-?\s*комн", title.lower())
    if room_match:
        rooms = int(room_match.group(1))

    area_match = re.search(r"(\d+[\.,]?\d*)\s*м²", title.lower())
    if area_match:
        area = float(area_match.group(1).replace(",", "."))

    return rooms, area



def parse_krisha_date(raw: str | None, tzinfo) -> datetime | None:
    if not raw:
        return None

    value = normalize_whitespace(raw).lower()
    now = datetime.now(tzinfo)

    if "сегодня" in value:
        return now
    if "вчера" in value:
        return now - timedelta(days=1)

    months = {
        "янв": 1,
        "январ": 1,
        "фев": 2,
        "февр": 2,
        "мар": 3,
        "март": 3,
        "апр": 4,
        "апрел": 4,
        "май": 5,
        "мая": 5,
        "июн": 6,
        "июн": 6,
        "июл": 7,
        "июл": 7,
        "авг": 8,
        "август": 8,
        "сен": 9,
        "сент": 9,
        "окт": 10,
        "октя": 10,
        "ноя": 11,
        "нояб": 11,
        "дек": 12,
        "дека": 12,
    }

    match = re.search(r"(\d{1,2})\s+([а-я]{3,6})\.?", value)
    if match:
        day = int(match.group(1))
        month_key = match.group(2).rstrip(".")
        month = months.get(month_key)
        if month:
            year = now.year
            candidate = datetime(year, month, day, tzinfo=tzinfo)
            if candidate > now + timedelta(days=1):
                candidate = datetime(year - 1, month, day, tzinfo=tzinfo)
            return candidate

    return None


def extract_published_at_from_card(card, tzinfo) -> datetime | None:
    selectors = [
        "div.a-card__stats-item",
        "div.a-card__card-info",
        "div.a-card__footer",
        "div.a-card__subtitle",
    ]
    for selector in selectors:
        nodes = card.select(selector)
        for node in nodes:
            value = normalize_whitespace(node.get_text(" ", strip=True))
            parsed = parse_krisha_date(value, tzinfo)
            if parsed:
                return parsed
    return None


def city_to_slug(city: str) -> str:
    city_map = {
        "астана": "astana",
        "нур-султан": "astana",
        "astana": "astana",
        "алматы": "almaty",
        "almaty": "almaty",
        "шымкент": "shymkent",
        "shymkent": "shymkent",
    }
    key = normalize_whitespace(city).lower()
    if key in city_map:
        return city_map[key]
    return re.sub(r"[^a-z0-9-]", "", key.replace(" ", "-"))


def _has_listing_cards(html: str) -> bool:
    soup = BeautifulSoup(html, "html.parser")
    return bool(soup.select_one("div.a-card") or soup.select_one("div[data-id]"))


def extract_district(subtitle: str) -> str | None:
    if not subtitle:
        return None
    # Common format: "Есильский р-н, Кабанбай батыра ..."
    head = subtitle.split(",")[0].strip()
    if "р-н" in head or "район" in head.lower():
        return head
    return None
