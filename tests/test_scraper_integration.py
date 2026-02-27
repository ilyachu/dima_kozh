from src.config import AppConfig
from src.parser.krisha_scraper import KrishaScraper



def test_parse_listings_from_html_page():
    html = """
    <html>
      <body>
        <div class="a-card" data-id="123456">
          <a class="a-card__title" href="/a/show/123456">4-комн. квартира, 120 м²</a>
          <div class="a-card__price">55 000 000 ₸</div>
          <span class="a-card__price-per-m2">458 333 ₸/м²</span>
          <div class="a-card__text-preview">Отличная квартира в центре</div>
          <div class="a-card__subtitle">сегодня, 12:10</div>
        </div>
      </body>
    </html>
    """

    cfg = AppConfig(telegram_api_key="x", use_detail_created_at=False)
    scraper = KrishaScraper(cfg)
    listings, stats = scraper.parse_listings([html])

    assert stats.pages_fetched == 1
    assert stats.listings_parsed == 1
    assert len(listings) == 1
    item = listings[0]
    assert item.id == "123456"
    assert item.rooms == 4
    assert item.area_m2 == 120.0
    assert item.price_total_kzt == 55000000
    assert item.price_per_m2_kzt == 458333
