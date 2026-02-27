from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime


@dataclass(slots=True)
class Listing:
    id: str
    title: str
    url: str
    description: str | None
    city: str
    rooms: int | None
    area_m2: float | None
    price_total_kzt: int | None
    price_per_m2_kzt: int | None
    published_at: datetime | None
    parsed_at: datetime
    district: str | None = None
