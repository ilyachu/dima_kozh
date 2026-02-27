from __future__ import annotations

import sqlite3
from datetime import datetime, timezone
from pathlib import Path

from src.models import Listing


class SqliteRepository:
    def __init__(self, db_path: Path):
        self.db_path = db_path

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        return conn

    def init_db(self) -> None:
        with self._connect() as conn:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS listings_seen (
                    listing_id TEXT PRIMARY KEY,
                    url TEXT NOT NULL,
                    first_seen_at TEXT NOT NULL,
                    last_seen_at TEXT NOT NULL,
                    published_at TEXT NULL
                )
                """
            )
            conn.execute(
                """
                CREATE INDEX IF NOT EXISTS idx_listings_seen_published_at
                ON listings_seen(published_at)
                """
            )
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS bot_state (
                    key TEXT PRIMARY KEY,
                    value TEXT NOT NULL
                )
                """
            )
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS listings_catalog (
                    listing_id TEXT PRIMARY KEY,
                    title TEXT NOT NULL,
                    url TEXT NOT NULL,
                    description TEXT NULL,
                    city TEXT NOT NULL,
                    district TEXT NULL,
                    rooms INTEGER NULL,
                    area_m2 REAL NULL,
                    price_total_kzt INTEGER NULL,
                    price_per_m2_kzt INTEGER NULL,
                    published_at TEXT NULL,
                    first_seen_at TEXT NOT NULL,
                    last_seen_at TEXT NOT NULL
                )
                """
            )
            conn.execute(
                """
                CREATE INDEX IF NOT EXISTS idx_catalog_published_at
                ON listings_catalog(published_at)
                """
            )

    def get_seen_ids(self, ids: list[str]) -> set[str]:
        if not ids:
            return set()
        placeholders = ",".join(["?"] * len(ids))
        query = f"SELECT listing_id FROM listings_seen WHERE listing_id IN ({placeholders})"
        with self._connect() as conn:
            rows = conn.execute(query, ids).fetchall()
        return {row["listing_id"] for row in rows}

    def upsert_listings(self, listings: list[Listing]) -> None:
        if not listings:
            return
        now = datetime.now(timezone.utc).isoformat()
        payload = [
            (
                listing.id,
                listing.url,
                now,
                now,
                listing.published_at.isoformat() if listing.published_at else None,
            )
            for listing in listings
        ]
        with self._connect() as conn:
            conn.executemany(
                """
                INSERT INTO listings_seen(listing_id, url, first_seen_at, last_seen_at, published_at)
                VALUES (?, ?, ?, ?, ?)
                ON CONFLICT(listing_id) DO UPDATE SET
                    url=excluded.url,
                    last_seen_at=excluded.last_seen_at,
                    published_at=excluded.published_at
                """,
                payload,
            )

    def upsert_catalog_listings(self, listings: list[Listing]) -> int:
        if not listings:
            return 0

        now = datetime.now(timezone.utc).isoformat()
        ids = [item.id for item in listings]
        placeholders = ",".join(["?"] * len(ids))
        with self._connect() as conn:
            existing_rows = conn.execute(
                f"SELECT listing_id FROM listings_catalog WHERE listing_id IN ({placeholders})",
                ids,
            ).fetchall()
        existing = {row["listing_id"] for row in existing_rows}
        inserted = sum(1 for item in listings if item.id not in existing)

        with self._connect() as conn:
            for item in listings:
                conn.execute(
                    """
                    INSERT INTO listings_catalog(
                        listing_id, title, url, description, city, district,
                        rooms, area_m2, price_total_kzt, price_per_m2_kzt,
                        published_at, first_seen_at, last_seen_at
                    )
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    ON CONFLICT(listing_id) DO UPDATE SET
                        title=excluded.title,
                        url=excluded.url,
                        description=excluded.description,
                        city=excluded.city,
                        district=excluded.district,
                        rooms=excluded.rooms,
                        area_m2=excluded.area_m2,
                        price_total_kzt=excluded.price_total_kzt,
                        price_per_m2_kzt=excluded.price_per_m2_kzt,
                        published_at=excluded.published_at,
                        last_seen_at=excluded.last_seen_at
                    """,
                    (
                        item.id,
                        item.title,
                        item.url,
                        item.description,
                        item.city,
                        item.district,
                        item.rooms,
                        item.area_m2,
                        item.price_total_kzt,
                        item.price_per_m2_kzt,
                        item.published_at.isoformat() if item.published_at else None,
                        now,
                        now,
                    ),
                )
        return inserted

    def get_catalog_listings(self) -> list[Listing]:
        with self._connect() as conn:
            rows = conn.execute(
                """
                SELECT listing_id, title, url, description, city, district,
                       rooms, area_m2, price_total_kzt, price_per_m2_kzt,
                       published_at, last_seen_at
                FROM listings_catalog
                ORDER BY COALESCE(published_at, last_seen_at) DESC
                """
            ).fetchall()

        result: list[Listing] = []
        for row in rows:
            published = (
                datetime.fromisoformat(row["published_at"])
                if row["published_at"]
                else None
            )
            parsed_at = datetime.fromisoformat(row["last_seen_at"])
            result.append(
                Listing(
                    id=row["listing_id"],
                    title=row["title"],
                    url=row["url"],
                    description=row["description"],
                    city=row["city"],
                    district=row["district"],
                    rooms=row["rooms"],
                    area_m2=row["area_m2"],
                    price_total_kzt=row["price_total_kzt"],
                    price_per_m2_kzt=row["price_per_m2_kzt"],
                    published_at=published,
                    parsed_at=parsed_at,
                )
            )
        return result

    def set_state(self, key: str, value: str) -> None:
        with self._connect() as conn:
            conn.execute(
                """
                INSERT INTO bot_state(key, value)
                VALUES (?, ?)
                ON CONFLICT(key) DO UPDATE SET value=excluded.value
                """,
                (key, value),
            )

    def get_state(self, key: str) -> str | None:
        with self._connect() as conn:
            row = conn.execute("SELECT value FROM bot_state WHERE key=?", (key,)).fetchone()
        return row["value"] if row else None
