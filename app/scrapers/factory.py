from app.scrapers.demo_scraper import DemoScraper
from app.scrapers.espn_requests_scraper import ESPNRequestsScraper
from app.scrapers.scores365_scraper import Scores365Scraper
SCRAPERS = {"demo": DemoScraper, "espn": ESPNRequestsScraper, "365scores": Scores365Scraper}
def get_scraper(source: str = "demo"):
    from app.providers.config import synthetic_mode
    if synthetic_mode():
        if source not in {*SCRAPERS, "synthetic"}:
            raise ValueError(f"Fuente no soportada: {source}")
        from app.providers import get_provider
        return get_provider("espn")
    if source not in SCRAPERS:
        raise ValueError(f"Fuente no soportada: {source}. Disponibles: {list(SCRAPERS.keys())}")
    if source != "demo":
        from app.providers import get_provider
        return get_provider(source)
    return SCRAPERS[source]()  # type: ignore[abstract]
