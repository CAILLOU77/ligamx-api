"""Utilidades de temporada para Liga MX.

Liga MX juega DOS torneos por ano civil:
  - Clausura: ~enero a mayo/junio
  - Apertura: ~julio a diciembre

Como ambos torneos caen en el mismo ano, identificar la temporada solo por el
ano (p. ej. "2026") es ambiguo. Estas funciones resuelven el torneo vigente a
partir del mes UTC, para etiquetar los datos (p. ej. "Apertura 2026").
Es una heuristica de calendario, NO una identidad oficial de la competicion:
un partido adelantado o aplazado fuera de su ventana requiere validacion en la
fuente. Los datetime naive representan UTC, igual que las fechas persistidas.
"""
from collections import Counter
from datetime import datetime, timezone
import logging
from typing import Optional

logger = logging.getLogger(__name__)


def to_naive_utc(dt):
    """Normaliza un datetime a UTC *naive*. Evita el crash al comparar/restar
    fechas tz-aware (p. ej. de datos viejos en Postgres) con datetime.utcnow()."""
    if dt is None:
        return None
    if getattr(dt, "tzinfo", None) is not None:
        return dt.astimezone(timezone.utc).replace(tzinfo=None)
    return dt


def current_tournament(now: Optional[datetime] = None):
    """Devuelve (tipo_de_torneo, ano) vigente o proximo segun la fecha.

    Calendario Liga MX:
      - Clausura: enero a mayo
      - Apertura: julio a diciembre
      - Junio: receso; el torneo que viene es el Apertura.

    Por eso usamos meses 6-12 => Apertura, 1-5 => Clausura, siempre en UTC.
    Los valores aware se convierten a UTC; los naive ya se consideran UTC.
    No usa la zona horaria del servidor ni la fecha local de Mexico.
    """
    now = now or datetime.now(timezone.utc)
    if now.tzinfo is not None:
        now = now.astimezone(timezone.utc)
    if now.month >= 6:
        return "Apertura", now.year
    return "Clausura", now.year


def tournament_from_matches(matches):
    """Deduce (torneo, ano) por mayoria estricta de fechas UTC (>50%).

    Los partidos de borde/aplazados pueden caer fuera de su ventana mensual;
    se conserva el torneo mayoritario y se registran las fechas discrepantes.
    Un empate o una mera pluralidad sin mayoria no identifica un torneo seguro:
    se rechaza antes de escribir. Sin fechas se mantiene el reloj UTC.
    Esto NO verifica la identidad oficial de la competicion.
    """
    dated = [m.get("match_date") for m in matches if m.get("match_date")]
    if not dated:
        return current_tournament()
    counts = Counter(current_tournament(d) for d in dated)
    selected, count = counts.most_common(1)[0]
    if count * 2 <= len(dated):
        labels = ", ".join(f"{tournament} {year}: {n}" for (tournament, year), n in sorted(counts.items()))
        raise ValueError(f"Temporadas ambiguas sin mayoria estricta ({labels}); se conservan los datos previos")
    outside = [d.isoformat() for d in dated if current_tournament(d) != selected]
    if outside:
        logger.warning(
            "Temporada por mayoria UTC: %s %s; %s/%s fechas fuera de la ventana: %s",
            selected[0], selected[1], len(outside), len(dated), outside[:10],
        )
    return selected


def current_season_year(now: Optional[datetime] = None) -> str:
    """Ano de la temporada vigente como string (clave usada en stats)."""
    return str(current_tournament(now)[1])


def current_season_name(now: Optional[datetime] = None) -> str:
    """Nombre completo de la temporada vigente, p. ej. 'Apertura 2026'."""
    tournament, year = current_tournament(now)
    return f"{tournament} {year}"
