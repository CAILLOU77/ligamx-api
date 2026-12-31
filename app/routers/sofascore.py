from fastapi import APIRouter, Query
from app.providers import get_provider


def get_events(*args, **kwargs):
    return get_provider("sofascore").get_events(*args, **kwargs)


def get_player_stats(*args, **kwargs):
    return get_provider("sofascore").get_player_stats(*args, **kwargs)


def get_match_details(*args, **kwargs):
    return get_provider("sofascore").get_match_details(*args, **kwargs)


def get_match_incidents(*args, **kwargs):
    return get_provider("sofascore").get_match_incidents(*args, **kwargs)


def get_lineups(*args, **kwargs):
    return get_provider("sofascore").get_lineups(*args, **kwargs)


router = APIRouter()

@router.get("/sofascore/matches")
def get_sofascore_matches():
    return get_events()

@router.get("/sofascore/player-stats")
def get_sofascore_player_stats(limit: int = Query(20, ge=1, le=500)):
    return get_player_stats(limit=limit)

@router.get("/sofascore/matches/{event_id}")
def get_sofascore_match(event_id: int):
    return get_match_details(event_id)

@router.get("/sofascore/matches/{event_id}/incidents")
def get_sofascore_incidents(event_id: int):
    return get_match_incidents(event_id)

@router.get("/sofascore/matches/{event_id}/lineups")
def get_sofascore_lineups(event_id: int):
    return get_lineups(event_id)
