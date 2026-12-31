"""Fachada de módulo: conserva monkeypatches sin capturar métodos de terceros."""
from app.providers import get_provider


def get_highlights():
    return get_provider("extras").get_highlights()


def get_upcoming_events():
    return get_provider("extras").get_upcoming_events()


def get_team_assets():
    return get_provider("extras").get_team_assets()


def get_team_assets_by_espn(espn_team_id):
    return get_provider("extras").get_team_assets_by_espn(espn_team_id)
