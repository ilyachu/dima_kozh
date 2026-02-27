from __future__ import annotations

from pathlib import Path

from openpyxl import Workbook
from openpyxl.utils import get_column_letter

from src.models import Listing


HEADERS = [
    "ID",
    "Квартира",
    "Описание",
    "Площадь (м²)",
    "Ссылка",
    "Район",
    "Цена за м² (₸)",
    "Общая цена (₸)",
    "Дата публикации",
    "Город",
]



def export_catalog_to_xlsx(path: Path, listings: list[Listing]) -> Path:
    wb = Workbook()
    ws = wb.active
    ws.title = "Krisha Catalog"

    ws.append(HEADERS)

    for item in listings:
        ws.append(
            [
                item.id,
                item.title,
                item.description or "",
                item.area_m2,
                item.url,
                item.district or "",
                item.price_per_m2_kzt,
                item.price_total_kzt,
                item.published_at.date().isoformat() if item.published_at else "",
                item.city,
            ]
        )

    widths = [14, 44, 80, 14, 52, 24, 18, 18, 18, 14]
    for idx, width in enumerate(widths, start=1):
        ws.column_dimensions[get_column_letter(idx)].width = width

    path.parent.mkdir(parents=True, exist_ok=True)
    wb.save(path)
    return path
