from __future__ import annotations

import html

from src.models import Listing

MAX_TELEGRAM_MESSAGE = 4096
MAX_DESCRIPTION_HARD_LIMIT = 1600



def _fmt_int(value: int | None) -> str:
    if value is None:
        return "-"
    return f"{value:,}".replace(",", " ")



def _escape(value: str | None) -> str:
    return html.escape(value or "", quote=True)



def _truncate_soft(text: str, max_chars: int) -> str:
    if len(text) <= max_chars:
        return text
    candidate = text[:max_chars].rstrip()
    split_at = candidate.rfind(" ")
    if split_at > max_chars * 0.7:
        candidate = candidate[:split_at]
    return candidate.rstrip(" .,;:-") + "…"



def _format_listing_block(index: int, listing: Listing, max_len: int) -> str:
    safe_title = _escape(listing.title)
    safe_url = _escape(listing.url)
    description = listing.description or "Без описания"

    base = (
        f"<b>{index}) {safe_title}</b>\n"
        f"📐 {_fmt_int(int(listing.area_m2 or 0))} м² | "
        f"💰 {_fmt_int(listing.price_total_kzt)} ₸ | "
        f"{_fmt_int(listing.price_per_m2_kzt)} ₸/м²\n"
        f"📝 {{desc}}\n"
        f"🔗 <a href=\"{safe_url}\">Открыть объявление</a>\n"
    )

    block = base.format(desc=_escape(description))
    if len(block) <= max_len:
        return block

    for limit in (1200, 900, 600, 400, 250, 120):
        shortened = _truncate_soft(description, min(limit, MAX_DESCRIPTION_HARD_LIMIT))
        block = base.format(desc=_escape(shortened))
        if len(block) <= max_len:
            return block

    return base.format(desc="Описание сокращено из-за лимита Telegram.")



def build_digest_messages(
    listings: list[Listing],
    days_to_search: int,
    last_successful_parse_label: str | None = None,
) -> list[str]:
    if not listings:
        return ["<b>Сегодня новых объявлений по вашим фильтрам не найдено.</b>"]

    header = f"🏠 <b>Новые объявления на krisha.kz за последние {days_to_search} дн.: {len(listings)} шт.</b>\n"
    if last_successful_parse_label:
        header += f"🕒 Последний успешный парсинг: <b>{_escape(last_successful_parse_label)}</b>\n"

    blocks: list[str] = [header]
    for i, listing in enumerate(listings, start=1):
        blocks.append(_format_listing_block(i, listing, MAX_TELEGRAM_MESSAGE))

    return _chunk_blocks(blocks, MAX_TELEGRAM_MESSAGE)



def _chunk_blocks(blocks: list[str], max_len: int) -> list[str]:
    chunks: list[str] = []
    current = ""
    for block in blocks:
        candidate = f"{current}{block}\n" if current else f"{block}\n"
        if len(candidate) <= max_len:
            current = candidate
            continue
        if current:
            chunks.append(current.strip())
        current = f"{block}\n"
    if current:
        chunks.append(current.strip())
    return chunks
