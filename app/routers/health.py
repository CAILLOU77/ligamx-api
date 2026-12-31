from datetime import datetime, timezone
from fastapi import APIRouter, Depends
from fastapi.responses import JSONResponse
from sqlalchemy import text
from sqlalchemy.orm import Session
from app.database import get_db
from app import models, cache, schemas
from app.season import current_tournament, to_naive_utc
from app.dependencies import latest_season
from app.metrics import metrics
from app.cache import cache_stats

router = APIRouter()

@router.get("/")
def read_root():
    return {"message": "API Liga MX", "version": "1.0", "status": "running"}

@router.get("/health")
def health_check():
    result: dict = {"status": "ok", "timestamp": schemas.utc_isoformat(datetime.now(timezone.utc))}
    from app.providers.config import synthetic_mode
    if synthetic_mode():
        result.update(data_source="synthetic", dataset="liga-imaginaria-v1", fictional=True)
    return result


@router.get("/health/ready")
def readiness(db: Session = Depends(get_db)):
    """Readiness: verifica conexión a BD y a Redis. Devuelve 503 si la BD no
    responde (Redis es opcional, no marca 'no listo')."""
    checks = {"database": "ok", "redis": "disabled"}
    healthy = True
    try:
        db.execute(text("SELECT 1"))
    except Exception as e:
        checks["database"] = f"error: {str(e)[:80]}"
        healthy = False
    if cache._redis is not None:
        try:
            cache._redis.ping()
            checks["redis"] = "ok"
        except Exception as e:
            checks["redis"] = f"error: {str(e)[:80]}"
    return JSONResponse(status_code=200 if healthy else 503,
                        content={"ready": healthy, "checks": checks})


@router.get("/metrics", tags=["meta"])
def metrics_endpoint():
    """Metricas de observabilidad en proceso: uptime, total de requests, desglose
    por codigo (2xx/4xx/5xx), latencias, rutas mas usadas y estado del cache."""
    snap = metrics.snapshot()
    snap["cache"] = cache_stats()
    return snap

@router.get("/season")
def season_info(db: Session = Depends(get_db)):
    """Informacion del torneo vigente y de los datos cargados, para saber con
    claridad QUE torneo esta sirviendo la API (Apertura vs Clausura).
    Los conteos y la fecha inicial pertenecen solo a loaded_season, elegida por
    ano/torneo igual que /calendar y /standings, no por orden de insercion.
    """
    tournament, year = current_tournament()
    season = latest_season(db)
    # Sin temporada no se cuentan filas antiguas sin season_id.
    matches = db.query(models.Match).filter(models.Match.season_id == (season.id if season else -1))
    total_matches = matches.count()
    finished = matches.filter(models.Match.status == "finished").count()
    first = (
        matches
        .filter(models.Match.match_date.isnot(None))
        .order_by(models.Match.match_date)
        .first()
    )
    now = datetime.now(timezone.utc).replace(tzinfo=None)
    first_date = to_naive_utc(first.match_date if first else None)
    started = bool(first_date and first_date <= now)
    return {
        "tournament_now": f"{tournament} {year}",
        "tournament_type": tournament,
        "year": year,
        "loaded_season": season.name if season else None,
        "loaded_season_type": season.tournament_type if season else None,
        "has_started": started,
        "first_match_date": schemas.utc_isoformat(first_date),
        "total_matches": total_matches,
        "finished_matches": finished,
    }
