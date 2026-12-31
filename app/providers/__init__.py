"""Puerto único de proveedores; los módulos legacy se mantienen intactos.

Las factories se resuelven al invocar, no al importar: facilita dobles de prueba
sin cambiar el comportamiento predeterminado ni sus resultados.
"""
from importlib import import_module
from typing import Any

from app.providers.config import adapter_name

# Registro cerrado: nunca se importan rutas de módulos recibidas del entorno.
# Un proveedor autorizado se incorpora aquí tras implementar el contrato.
LEGACY = {
    "espn": ("app.scrapers.espn_requests_scraper", "ESPNRequestsScraper"),
    "365scores": ("app.scrapers.scores365_scraper", "Scores365Scraper"),
    "sofascore": ("app.scrapers.sofascore_scraper", None),
    "extras": ("app.scrapers.extras_scraper", None),
    "news": ("app.scrapers.news_scraper", None),
}


REGISTRY = {role: {"legacy": entry} for role, entry in LEGACY.items()}


def get_provider(role: str) -> Any:
    name = adapter_name(role)
    if name == "synthetic":
        from app.providers.synthetic import ADAPTERS
        return ADAPTERS[role]()
    if name not in REGISTRY[role]:
        raise ValueError(f"Adaptador no registrado para {role}: {name}")
    module, constructor = REGISTRY[role][name]
    backend = import_module(module)
    return getattr(backend, constructor)() if constructor else backend


def ESPNRequestsScraper() -> Any:
    """Compatibilidad de nombre para los consumidores existentes."""
    return get_provider("espn")


def Scores365Scraper() -> Any:
    return get_provider("365scores")


from app.providers import extras as extras_scraper  # noqa: E402,F401

def fetch_news(*args, **kwargs):
    return get_provider("news").fetch_news(*args, **kwargs)


def get_sofascore_events(*args, **kwargs):
    return get_provider("sofascore").get_events(*args, **kwargs)


def get_match_details(*args, **kwargs):
    return get_provider("sofascore").get_match_details(*args, **kwargs)


def aggregate_snapshot(provider, event_id):
    """Puerto de agregados: compatibilidad exacta para legacy, extensión explícita.

    El servicio no conoce URLs ni transporte. Una futura fuente autorizada
    implementa get_aggregate_snapshot y traduce sus datos al snapshot validado
    por sync_all_stats, sin ejecutar una petición ESPN.
    """
    if hasattr(provider, "get_aggregate_snapshot"):
        return provider.get_aggregate_snapshot(event_id)
    return provider._get_json(
        f"https://site.api.espn.com/apis/site/v2/sports/soccer/mex.1/summary?event={event_id}"
    )
