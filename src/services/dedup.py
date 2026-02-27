from __future__ import annotations

from src.models import Listing
from src.storage.sqlite_repo import SqliteRepository


class DedupService:
    def __init__(self, save_to_db: bool, repo: SqliteRepository | None):
        self.save_to_db = save_to_db
        self.repo = repo
        self._memory_seen: set[str] = set()

    def get_new_listings(self, listings: list[Listing]) -> list[Listing]:
        if not listings:
            return []

        if self.save_to_db and self.repo:
            ids = [item.id for item in listings]
            seen = self.repo.get_seen_ids(ids)
            new_items = [item for item in listings if item.id not in seen]
            self.repo.upsert_listings(listings)
            return new_items

        new_items: list[Listing] = []
        for item in listings:
            if item.id in self._memory_seen:
                continue
            self._memory_seen.add(item.id)
            new_items.append(item)
        return new_items
