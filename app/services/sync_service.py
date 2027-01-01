from datetime import datetime, timedelta, timezone
from functools import wraps
import logging
import os
import re
import threading
import time
from typing import List, Dict, Any
from sqlalchemy import text
from sqlalchemy.engine import Connection
from sqlalchemy.exc import DBAPIError
from app.cache import clear_cache
from app.scrapers.factory import get_scraper
from app.scrapers.source_http import InvalidSourceData
from app.scrapers.espn_requests_scraper import ESPNRequestsScraper
from app.providers import fetch_news
from app.scrapers.sync_all_stats import sync_all_stats
from app.providers import get_sofascore_events
from app.providers import extras_scraper
from app.season import current_tournament, tournament_from_matches, to_naive_utc
from app import models

logger = logging.getLogger(__name__)


# Una única llave para sync y backfill, sin depender de proceso ni de Actions.
_SYNC_LOCK_KEY = 714264219835201
# Neon corta a los 5 minutos una transacción sin actividad; el sync dura más.
_SYNC_LOCK_HEARTBEAT_SECONDS = 60.0


def _keep_lock_alive(guard, stop):
    while not stop.wait(_SYNC_LOCK_HEARTBEAT_SECONDS):
        try:
            guard.execute(text("SELECT 1"))
        except DBAPIError as e:
            logger.warning("Se perdió la conexión del lock de sync: %s", type(e).__name__)
            return


def _serialized_sync(operation):
    """Exclusión PostgreSQL durante FETCH/WRITE/ENRICH, incluidos sus commits.

    El lock vive en una transacción de una conexión SEPARADA: un lock de sesión
    no es seguro con poolers transaccionales y un lock en db se soltaría en el
    primer commit. El contendiente falla sin escribir datos deportivos; puede
    reintentarse cuando termine la corrida activa. SQLite conserva su contrato.
    """
    @wraps(operation)
    def guarded(db, *args, **kwargs):
        bind = db.get_bind()
        from app.providers.config import synthetic_mode
        if synthetic_mode() and bind.dialect.name != "sqlite":
            raise ValueError("El modo synthetic solo admite SQLite local")
        if bind.dialect.name != "postgresql":
            return operation(db, *args, **kwargs)
        engine = bind.engine if isinstance(bind, Connection) else bind
        with engine.connect() as guard:
            transaction = guard.begin()
            try:
                acquired = guard.execute(
                    text("SELECT pg_try_advisory_xact_lock(:key)"), {"key": _SYNC_LOCK_KEY}
                ).scalar_one()
                if not acquired:
                    raise RuntimeError("Hay otra sincronización en curso; reintente al finalizar")
                stop = threading.Event()
                heartbeat = threading.Thread(target=_keep_lock_alive, args=(guard, stop), daemon=True)
                heartbeat.start()
                try:
                    return operation(db, *args, **kwargs)
                finally:
                    # La conexión del lock no se comparte: el latido termina antes de soltarla.
                    stop.set()
                    heartbeat.join()
            finally:
                try:
                    transaction.rollback()
                except DBAPIError as e:
                    # Los datos ya se confirmaron en otra conexión; soltar el lock no los invalida.
                    logger.warning("El lock de sync ya estaba cerrado: %s", type(e).__name__)
    return guarded


def _sync_log_outcome(result):
    # Los resultados antiguos/backfill no incluyen estos campos: siguen siendo
    # success/ok. Solo nombres de fuente, nunca URLs, se guardan en detail.
    sources = [
        value for value in result.get("stale_sources", [])
        if isinstance(value, str) and re.fullmatch(r"[A-Za-z0-9_.:-]+", value)
    ]
    status = "partial" if result.get("data_status") == "stale" else "success"
    return status, ("stale_sources=" + ",".join(sorted(set(sources))))[:500] if sources else "ok"


def _invalidate_sync_cache(*, local_only=False):
    try:
        clear_cache(local_only=True) if local_only else clear_cache()
    except Exception:
        # La escritura deportiva ya está confirmada; Redis no debe convertirla
        # en un fallo ni volcar detalles de conexión en el log.
        logger.warning("No se pudo invalidar la caché después del sync confirmado")

KNOWN_WEEK_OVERRIDES = {
    "401877045": 1,
    "401877044": 1,
    "401877043": 1,
    "401877042": 1,
    "401877041": 1,
    "401877040": 1,
    "401877039": 1,
    "401877038": 1,
    "401877037": 1,
    "401877036": 2,
    "401877035": 2,
}


def _validate_season(detected_tournament: str, detected_year: int):
    """Red de seguridad: verifica que los datos detectados correspondan al
    torneo/ano esperado ANTES de tocar la BD. Si no coinciden, se aborta el
    sync para no sobreescribir datos buenos con los de un torneo equivocado.

    El esperado se calcula de la fecha del sistema, pero puede forzarse con
    variables de entorno (utiles para pruebas o casos borde de calendario):
      - EXPECTED_SEASON_YEAR (p. ej. "2026")
      - EXPECTED_TOURNAMENT  (p. ej. "Apertura")
    """
    exp_tournament, exp_year = current_tournament()
    if os.getenv("EXPECTED_SEASON_YEAR"):
        try:
            exp_year = int(os.getenv("EXPECTED_SEASON_YEAR"))  # type: ignore[arg-type]
        except ValueError:
            logger.warning("EXPECTED_SEASON_YEAR no es un entero valido; se ignora")
    if os.getenv("EXPECTED_TOURNAMENT"):
        exp_tournament = os.getenv("EXPECTED_TOURNAMENT")

    # El ano es la senal mas fuerte: si no coincide, abortamos.
    if detected_year != exp_year:
        raise ValueError(
            f"Sync abortado: ano detectado en los datos ({detected_tournament} "
            f"{detected_year}) != esperado ({exp_tournament} {exp_year}). "
            f"Se conservan los datos previos. Si es intencional, define "
            f"EXPECTED_SEASON_YEAR={detected_year}."
        )

    # Diferencia de torneo (mismo ano): solo advertencia (casos borde de calendario).
    if detected_tournament != exp_tournament:
        logger.warning(f"Torneo detectado ({detected_tournament}) distinto al esperado ({exp_tournament}) para {exp_year}; se continua pero revisa la fuente.")


def _double_round_levels(window_matches: List[Dict[str, Any]], team_count: int) -> Dict[int, int]:
    """Separa las jornadas que comparten ventana; devuelve ``id(match) -> nivel``.

    En una jornada cada equipo juega como máximo una vez, así que el segundo
    partido de un equipo en la misma ventana pertenece a la siguiente. Un nivel
    solo cuenta como jornada si participa al menos la mitad de los equipos: un
    partido aplazado suelto no desplaza la numeración del torneo.
    """
    played: Dict[Any, int] = {}
    levels: Dict[int, int] = {}
    sizes: Dict[int, int] = {}
    for match in sorted(window_matches, key=lambda m: m["match_date"]):
        teams = [t for t in (match.get("home_team"), match.get("away_team")) if t]
        level = max((played.get(t, 0) for t in teams), default=0)
        for team in teams:
            played[team] = played.get(team, 0) + 1
        levels[id(match)] = level
        sizes[level] = sizes.get(level, 0) + 1
    minimum = max(2, (team_count + 3) // 4)
    last = 0
    while sizes.get(last + 1, 0) >= minimum:
        last += 1
    return {key: min(level, last) for key, level in levels.items()}


def calculate_week_numbers(matches: List[Dict[str, Any]]):
    """Normaliza la jornada oficial y solo la infiere cuando falta.

    ESPN y 365Scores ya publican el numero de jornada. Ese dato es la
    fuente de verdad: una jornada doble puede comenzar entre semana y
    atravesar la ventana calendario viernes-jueves. La fecha queda como
    fallback para fuentes que realmente no entreguen ``week``. Si en una
    ventana sin jornada oficial los equipos juegan dos veces, se separa en dos
    jornadas (ver ``_double_round_levels``). La Liguilla no se separa.
    """

    def week_start(date):
        days_since_friday = (date.weekday() - 4) % 7
        return (date - timedelta(days=days_since_friday)).date()

    dated = [m for m in matches if m.get("match_date")]
    official_by_window: dict[Any, set[int]] = {}
    missing = []
    for match in matches:
        raw_week = match.get("week")
        if raw_week is None:
            week = 0
        else:
            try:
                week = int(raw_week)
            except (TypeError, ValueError):
                week = 0
        if week > 0:
            match["week"] = week
            if match.get("match_date"):
                window = week_start(match["match_date"])
                official_by_window.setdefault(window, set()).add(week)
        elif match.get("match_date"):
            missing.append(match)

    if not missing:
        return

    team_count = len({t for m in matches for t in (m.get("home_team"), m.get("away_team")) if t})
    by_window: Dict[Any, List[Dict[str, Any]]] = {}
    for match in dated:
        by_window.setdefault(week_start(match["match_date"]), []).append(match)
    levels: Dict[int, int] = {}
    first_week: Dict[Any, int] = {}
    next_week = 1
    for window in sorted(by_window):
        first_week[window] = next_week
        if not official_by_window.get(window):
            regular = [m for m in by_window[window]
                       if not m.get("phase") or str(m["phase"]).startswith("torneo-")]
            window_levels = _double_round_levels(regular, team_count)
            levels.update(window_levels)
            next_week += max(window_levels.values(), default=0)
        next_week += 1
    for match in missing:
        window = week_start(match["match_date"])
        official = official_by_window.get(window, set())
        if len(official) == 1:
            match["week"] = next(iter(official))
        else:
            match["week"] = first_week[window] + levels.get(id(match), 0)
        match["week_inferred"] = True


def compute_standings_from_matches(matches):
    """Calcula la tabla general a partir de los partidos JUGADOS (3 pts victoria,
    1 empate). Util para el backfill de temporadas pasadas: en vez de depender de
    la tabla 'por ano' de ESPN (que mezcla los dos torneos), reconstruimos la
    clasificacion real del torneo desde sus propios resultados.
    Orden: puntos, luego diferencia de goles, luego goles a favor."""
    agg: dict[str, Any] = {}

    def row(name):
        return agg.setdefault(
            name,
            {
                "team_name": name,
                "played": 0,
                "won": 0,
                "drawn": 0,
                "lost": 0,
                "goals_for": 0,
                "goals_against": 0,
                "points": 0,
            },
        )

    for m in matches:
        if m.get("status") != "finished":
            continue
        hs, as_ = m.get("home_score"), m.get("away_score")
        h, a = m.get("home_team"), m.get("away_team")
        if hs is None or as_ is None or not h or not a:
            continue
        rh, ra = row(h), row(a)
        rh["played"] += 1
        ra["played"] += 1
        rh["goals_for"] += hs
        rh["goals_against"] += as_
        ra["goals_for"] += as_
        ra["goals_against"] += hs
        if hs > as_:
            rh["won"] += 1
            ra["lost"] += 1
            rh["points"] += 3
        elif as_ > hs:
            ra["won"] += 1
            rh["lost"] += 1
            ra["points"] += 3
        else:
            rh["drawn"] += 1
            ra["drawn"] += 1
            rh["points"] += 1
            ra["points"] += 1

    rows = list(agg.values())
    for r in rows:
        r["goal_difference"] = r["goals_for"] - r["goals_against"]
    rows.sort(key=lambda r: (r["points"], r["goal_difference"], r["goals_for"]), reverse=True)
    for i, r in enumerate(rows):
        r["position"] = i + 1
    return rows


def _teams_match(name1: str, name2: str) -> bool:
    """Compara nombres de equipos de ESPN y SofaScore."""
    if not name1 or not name2:
        return False
    n1 = name1.lower().replace("fc", "").replace("cf", "").replace("á", "a").replace("é", "e").replace("í", "i").replace("ó", "o").replace("ú", "u").replace("ü", "u").strip()
    n2 = name2.lower().replace("fc", "").replace("cf", "").replace("á", "a").replace("é", "e").replace("í", "i").replace("ó", "o").replace("ú", "u").replace("ü", "u").strip()
    return n1 in n2 or n2 in n1 or n1.split()[0] in n2 or n2.split()[0] in n1


def apply_known_week_overrides(matches: List[Dict[str, Any]]) -> int:
    """Corrige manualmente partidos conocidos con jornada incorrecta en Apertura 2026."""
    updated = 0
    for match in matches:
        raw_event_id = match.get("event_id")
        if raw_event_id is None:
            continue
        event_id = str(raw_event_id)
        expected_week = KNOWN_WEEK_OVERRIDES.get(event_id)
        if expected_week is None:
            continue
        if match.get("week") != expected_week:
            match["week"] = expected_week
            updated += 1
    return updated


def _sync_sofascore_event_ids(db):
    """Busca y guarda sofascore_event_id para cada partido."""
    try:
        sofascore_events = get_sofascore_events()
        logger.info(f"SofaScore events found: {len(sofascore_events)}")

        tournament, year = current_tournament()
        matches = (db.query(models.Match)
                   .join(models.Season, models.Match.season_id == models.Season.id)
                   .filter(models.Season.year == year, models.Season.tournament_type == tournament).all())
        updated = 0

        for match in matches:
            home_team = match.home_team.name if match.home_team else None
            away_team = match.away_team.name if match.away_team else None

            if not home_team or not away_team:
                continue

            candidates = []
            for event in sofascore_events:
                event_home = event.get("homeTeam", {}).get("name", "")
                event_away = event.get("awayTeam", {}).get("name", "")
                timestamp = event.get("startTimestamp")
                if not isinstance(timestamp, (int, float)) or isinstance(timestamp, bool):
                    continue
                try:
                    event_date = datetime.fromtimestamp(timestamp, timezone.utc).replace(tzinfo=None)
                except (ValueError, OverflowError, OSError):
                    continue
                if (event.get("id") and match.match_date is not None
                        and event_date == to_naive_utc(match.match_date)
                        and _teams_match(home_team, event_home) and _teams_match(away_team, event_away)):
                    candidates.append(event)
            # Sin fecha exacta/identidad única, conservar el enlace existente.
            if len(candidates) == 1:
                match.sofascore_event_id = candidates[0]["id"]
                db.add(match)
                updated += 1

        db.commit()
        logger.info(f"SofaScore event IDs updated: {updated}")
        return bool(sofascore_events)
    except Exception as e:
        db.rollback()
        logger.warning("fuente=sofascore:events resultado=stale error=%s", type(e).__name__)
        return False


_S_MIN, _S_GOALS, _S_ASSIST, _S_XG, _S_XA = 30, 27, 26, 76, 78
_S_SHOTS, _S_KEYP, _S_TOUCH, _S_PASSC, _S_INT = 3, 46, 45, 19, 41


def _stat_int(v):
    if v is None:
        return None
    m = re.match(r"\s*(-?\d+)", str(v))
    return int(m.group(1)) if m else None


def _stat_float(v):
    if v is None:
        return None
    m = re.match(r"\s*(-?\d+(?:\.\d+)?)", str(v))
    return float(m.group(1)) if m else None


def _stat_fraction(v):
    """'21/26 (81%)' -> (21, 26). '5' -> (5, None)."""
    if v is None:
        return (None, None)
    m = re.match(r"\s*(\d+)\s*/\s*(\d+)", str(v))
    if m:
        return (int(m.group(1)), int(m.group(2)))
    return (_stat_int(v), None)


def _find_365_game(games, home, away, match_date):
    """Empareja un partido de la BD con un juego de 365Scores por nombres de
    equipo y fecha (tolerancia de 2 dias)."""
    for g in games:
        if not (_teams_match(home, g.get("home_team")) and _teams_match(away, g.get("away_team"))):
            continue
        gd = g["match_date"].date() if g.get("match_date") else None
        if match_date and gd and abs((match_date - gd).days) > 2:
            continue
        return g
    return None


def _sync_365_match_details(db, season, season_id=None):
    """En UNA sola pasada por 365Scores (un request por partido jugado), persiste:
      - el arbitro de cada partido (ESPN no lo expone), y
      - las estadisticas COMPLETAS por jugador (tabla player_match_stats).
    Empareja los partidos por nombres de equipo + fecha. Best-effort y aislado:
    un fallo no invalida el resto del sync."""
    try:
        from app.providers import Scores365Scraper

        scraper = Scores365Scraper()
        games = [g for g in scraper.get_matches() if g.get("status") == "finished"]
        if not games:
            return False
        complete = True

        q = db.query(models.Match).filter(models.Match.status == "finished")
        if season_id is not None:
            q = q.filter(models.Match.season_id == season_id)
        db_matches = q.all()
        refs = rows = 0
        for dm in db_matches:
            home = dm.home_team.name if dm.home_team else None
            away = dm.away_team.name if dm.away_team else None
            if not home or not away:
                continue
            md = dm.match_date.date() if dm.match_date else None
            g = _find_365_game(games, home, away, md)
            if not g:
                complete = False
                continue
            try:
                game = scraper.get_game(g["event_id"])
            except Exception as e:
                logger.warning("fuente=365scores:detail resultado=stale error=%s", type(e).__name__)
                complete = False
                continue

            # Arbitro
            if dm.referee is None:
                try:
                    info = scraper.get_match_info(g["event_id"], game=game)
                    if info.get("referee"):
                        dm.referee = info["referee"]
                        db.add(dm)
                        refs += 1
                except Exception:
                    pass

            # Stats por jugador (todos los jugadores con minutos, no solo goleadores)
            try:
                pdata = scraper.get_match_player_stats(g["event_id"], game=game)
                teams = pdata.get("teams", [])
                # Los suplentes sin participación no tienen métricas. No son un
                # fallo; los titulares o jugadores con stats sí deben tener minutos.
                for team in teams:
                    team["players"] = [p for p in team.get("players", [])
                                       if p.get("starter") or p.get("stats_by_type")]
                if ({t.get("home_away") for t in teams} != {"home", "away"} or len(teams) != 2 or
                        any(not t.get("players") for t in teams) or any(
                            not p.get("player_id") or not p.get("name") or _stat_int((p.get("stats_by_type") or {}).get(_S_MIN)) is None
                            for t in teams for p in t.get("players", []))):
                    raise InvalidSourceData("Stats por jugador incompletas")
            except Exception:
                complete = False
                continue
            staged = []
            for team in teams:
                # team_id de NUESTRA BD segun local/visitante (los ids de 365 no coinciden)
                db_team_id = dm.home_team_id if team.get("home_away") == "home" else dm.away_team_id
                for p in team.get("players", []):
                    bt = p.get("stats_by_type") or {}
                    pc, pa = _stat_fraction(bt.get(_S_PASSC))
                    staged.append(
                        models.PlayerMatchStat(
                            match_id=dm.id,
                            player_id=p.get("player_id"),
                            player_name=p.get("name"),
                            team_id=db_team_id,
                            team_name=team.get("team_name"),
                            season=season,
                            starter=1 if p.get("starter") else 0,
                            minutes=_stat_int(bt.get(_S_MIN)),
                            goals=_stat_int(bt.get(_S_GOALS)),
                            assists=_stat_int(bt.get(_S_ASSIST)),
                            shots=_stat_int(bt.get(_S_SHOTS)),
                            xg=_stat_float(bt.get(_S_XG)),
                            xa=_stat_float(bt.get(_S_XA)),
                            key_passes=_stat_int(bt.get(_S_KEYP)),
                            touches=_stat_int(bt.get(_S_TOUCH)),
                            passes_completed=pc,
                            passes_attempted=pa,
                            interceptions=_stat_int(bt.get(_S_INT)),
                            rating=p.get("rating"),
                            stats=p.get("stats") or None,
                        )
                    )
                    rows += 1
            previous = {(row.player_id, row.team_id): {c.name: getattr(row, c.name) for c in models.PlayerMatchStat.__table__.columns}
                        for row in db.query(models.PlayerMatchStat).filter(
                            models.PlayerMatchStat.match_id == dm.id, models.PlayerMatchStat.season == season).all()}
            incoming = {(row.player_id, row.team_id) for row in staged}
            if not {key for key in previous if key[0] is not None}.issubset(incoming):
                complete = False
                continue
            for row in staged:
                old = previous.get((row.player_id, row.team_id))
                if old:
                    for column in models.PlayerMatchStat.__table__.columns:
                        if column.name != "id" and getattr(row, column.name) is None:
                            setattr(row, column.name, old[column.name])
            # Reemplazo atómico por partido; el fallo de otro no lo vacía.
            with db.begin_nested():
                db.query(models.PlayerMatchStat).filter(
                    models.PlayerMatchStat.match_id == dm.id, models.PlayerMatchStat.season == season
                ).delete(synchronize_session=False)
                db.add_all(staged)
                db.flush()
            db.commit()
            time.sleep(0.1)
        db.commit()
        logger.info(f"365 detalle: {refs} arbitros, {rows} filas de stats por jugador")
        return complete
    except Exception as e:
        db.rollback()
        logger.warning("fuente=365scores:detail resultado=stale error=%s", type(e).__name__)
        return False


def _enrich_team_assets(db):
    """Enriquece equipos y estadios con datos de TheSportsDB (cruzando por
    idESPN): ano de fundacion, escudo (si falta) y capacidad del estadio.
    Fuente complementaria, no critica."""
    try:
        assets = extras_scraper.get_team_assets()
        if not assets:
            return False
        by_espn = {a["espn_team_id"]: a for a in assets if a.get("espn_team_id")}
        updated_teams = 0
        updated_stadiums = 0
        for team in db.query(models.Team).all():
            a = by_espn.get(team.id)
            if not a:
                continue
            if a.get("founded") and not team.founded:
                team.founded = a["founded"]
            if a.get("badge") and not team.logo_url:
                team.logo_url = a["badge"]
            db.add(team)
            updated_teams += 1
            if team.stadium and a.get("stadium_capacity") and not team.stadium.capacity:
                team.stadium.capacity = a["stadium_capacity"]
                db.add(team.stadium)
                updated_stadiums += 1
        db.commit()
        logger.info(f"TheSportsDB enrich: {updated_teams} equipos, {updated_stadiums} estadios")
        return True
    except Exception as e:
        db.rollback()
        logger.warning("fuente=extras:assets resultado=stale error=%s", type(e).__name__)
        return False


def _parse_minute(value):
    """Extrae el minuto (entero) de cadenas como "45'", "90'+2", "45+1'"."""
    if value is None:
        return None
    m = re.match(r"\s*(\d+)", str(value))
    return int(m.group(1)) if m else None


def _sync_events_and_lineups(db, scraper, match_map: Dict[str, Dict], tmap: Dict):
    """Snapshots completos por partido y tipo; vacío significa no disponible.

    Cada sustitución usa SAVEPOINT: un fallo de parseo o de SQL conserva el
    detalle anterior sin impedir recuperar los otros partidos.
    """
    complete = True
    for eid, info in match_map.items():
        mid, home = info["match_id"], info.get("home")
        for kind in ("events", "lineups"):
            started = time.monotonic()
            try:
                rows = []
                if kind == "events":
                    events = scraper.get_match_events(eid, strict=True) if isinstance(scraper, ESPNRequestsScraper) else scraper.get_match_events(eid)
                    if not isinstance(events, list) or not events:
                        raise InvalidSourceData("Eventos vacíos")
                    for ev in events:
                        tname = ev.get("team_name")
                        if not ev.get("category") or not ev.get("type") or (tname and tname not in tmap):
                            raise InvalidSourceData("Evento incompleto")
                        rows.append(models.MatchEvent(
                            match_id=mid, event_type=ev["category"],
                            event_time=_parse_minute(ev.get("minute")), player_name=ev.get("player"),
                            team_id=tmap.get(tname), team_name=tname, description=ev["type"],
                            is_home=(1 if tname == home else 0) if tname else None))
                    model = models.MatchEvent
                else:
                    lineups = scraper.get_match_lineups(eid, strict=True) if isinstance(scraper, ESPNRequestsScraper) else scraper.get_match_lineups(eid)
                    teams = lineups.get("teams", [])
                    if len(teams) != 2 or len({t.get("team_name") for t in teams}) != 2:
                        raise InvalidSourceData("Alineaciones incompletas")
                    for team in teams:
                        tname = team.get("team_name")
                        if tname not in tmap or not team.get("starters"):
                            raise InvalidSourceData("Alineación sin titulares")
                        for group, is_sub in (("starters", 0), ("substitutes", 1)):
                            for pl in team.get(group, []) or []:
                                if not pl.get("name") or not pl.get("player_id"):
                                    raise InvalidSourceData("Jugador sin identidad")
                                rows.append(models.MatchLineup(
                                    match_id=mid, player_id=pl["player_id"], player_name=pl["name"],
                                    team_id=tmap[tname], team_name=tname, position=pl.get("position"),
                                    is_substitute=is_sub, jersey_number=pl.get("jersey")))
                    model = models.MatchLineup
                with db.begin_nested():
                    db.query(model).filter(model.match_id == mid).delete(synchronize_session=False)
                    db.add_all(rows)
                    db.flush()
                db.commit()
                logger.info("fuente=espn:%s resultado=current duracion=%.3f", kind, time.monotonic() - started)
            except Exception as exc:
                complete = False
                logger.warning("fuente=espn:%s resultado=stale error=%s duracion=%.3f",
                               kind, type(exc).__name__, time.monotonic() - started)
        time.sleep(0.1)
    return complete


def _upsert_stadiums(db, stadiums):
    """Crea o actualiza estadios por nombre (no se borran: son compartidos
    entre temporadas)."""
    smap = {}
    for s in stadiums:
        name = s.get("name")
        if not name:
            continue
        st = db.query(models.Stadium).filter(models.Stadium.name == name).first()
        if st is None:
            st = models.Stadium(name=name)
            db.add(st)
        st.city = s.get("city") or st.city
        if s.get("capacity"):
            st.capacity = s["capacity"]
        db.flush()
        smap[name] = st.id
    return smap


def _upsert_teams(db, teams, smap):
    """Crea o actualiza equipos por id. No se borran para no romper los partidos
    de temporadas anteriores. Los campos enriquecidos (founded/logo) solo se
    sobreescriben si llega un valor nuevo no vacio."""
    tmap, team_stadium = {}, {}
    for t in teams:
        tm = db.get(models.Team, t["id"])
        if tm is None:
            tm = models.Team(id=t["id"])
            db.add(tm)
        tm.name = t["name"]
        tm.short_name = t.get("short_name") or tm.short_name
        tm.city = t.get("city") or tm.city
        tm.colors = t.get("colors") or tm.colors
        if t.get("founded"):
            tm.founded = t["founded"]
        if t.get("logo_url"):
            tm.logo_url = t["logo_url"]
        sid = smap.get(t.get("stadium_name"))
        if sid:
            tm.stadium_id = sid
        db.flush()
        tmap[t["name"]] = tm.id
        tmap[t["id"]] = tm.id
        team_stadium[tm.id] = tm.stadium_id
    return tmap, team_stadium


def _upsert_players(db, players, tmap):
    """Crea o actualiza jugadores por id (compartidos entre temporadas)."""
    for p in players:
        if not p.get("id"):
            continue
        pl = db.get(models.Player, p["id"])
        if pl is None:
            pl = models.Player(id=p["id"])
            db.add(pl)
        pl.name = p["name"]
        pl.position = p.get("position") or pl.position
        if p.get("number") is not None:
            pl.number = p["number"]
        pl.nationality = p.get("nationality") or pl.nationality
        pl.birth_date = p.get("birth_date") or pl.birth_date
        pl.photo_url = p.get("photo_url") or pl.photo_url
        pl.flag_url = p.get("flag_url") or pl.flag_url
        pl.height = p.get("height") or pl.height
        pl.weight = p.get("weight") or pl.weight
        tid = tmap.get(p.get("team_name"))
        if tid:
            pl.team_id = tid


def _valid_standings(standings, teams):
    """Nunca interpretar ausencia/parcialidad como una tabla a cero."""
    expected = {t.get("name") for t in teams}
    names = [row.get("team_name") for row in standings]
    fields = ("position", "played", "won", "drawn", "lost", "goals_for", "goals_against", "points")
    return bool(expected) and set(names) == expected and len(names) == len(expected) and all(
        all(isinstance(row.get(field), (int, float)) for field in fields) for row in standings)


def _matches_of_season(db, matches, season_label, source):
    """Excluye partidos ESPN que ya pertenecen a otro torneo (aplazados).

    El sync vivo conserva su temporada, así que no deben sumar en la tabla ni en
    los agregados del torneo que se está cargando."""
    if source != "espn":
        return matches
    eids = {str(m["event_id"]) for m in matches if m.get("event_id") is not None}
    other = {row.espn_event_id for row in db.query(models.Match.espn_event_id).join(
        models.Season, models.Match.season_id == models.Season.id).filter(
            models.Match.espn_event_id.in_(eids), models.Season.name != season_label).all()} if eids else set()
    return [m for m in matches if str(m.get("event_id")) not in other]


def _regular_season_matches(matches, team_count):
    """Partidos que cuentan para la tabla general, sin Play-In ni Liguilla.

    Si la fuente informa la fase de todos los partidos (ESPN: ``torneo-apertura``
    frente a ``apertura---finals``), decide ese dato. Si falta, se infiere: la
    fase regular es a una sola vuelta, así que ningún equipo juega más de
    ``team_count - 1`` partidos y todo cruce posterior entre los mismos dos
    equipos es de la fase final. Solo se filtra si se supera ese tope y hay
    eliminados; si todos jugaron lo mismo no hay fase final que separar."""
    phases = [str(match.get("phase") or "") for match in matches]
    if phases and all(phases) and any(phase.startswith("torneo-") for phase in phases):
        return [match for match, phase in zip(matches, phases) if phase.startswith("torneo-")]
    played: dict[Any, int] = {}
    for match in matches:
        for side in ("home_team", "away_team"):
            played[match.get(side)] = played.get(match.get(side), 0) + 1
    top = max(played.values(), default=0)
    if top <= team_count - 1 or top == min(played.values()):
        return matches
    seen, regular = set(), []
    for match in sorted(matches, key=lambda m: to_naive_utc(m.get("match_date")) or datetime.max):
        pair = frozenset((match.get("home_team"), match.get("away_team")))
        if pair not in seen:
            seen.add(pair)
            regular.append(match)
    return regular


def _write_season_data(
    db,
    *,
    stadiums,
    teams,
    players,
    matches,
    standings,
    tournament,
    year,
    source="espn",
    preserve_existing_season=False,
):
    """Escribe los datos de UNA temporada de forma NO destructiva para las demas:
      - estadios/equipos/jugadores -> upsert (se actualizan, no se borran),
      - partidos -> upsert por event_id estable de ESPN; una ausencia en un
        snapshot nunca se interpreta como borrado,
      - tabla de ESTA temporada -> sustituir solo con snapshot completo,
      - stats -> conservadas hasta validar todos los resúmenes en ENRICH.
    Esto permite acumular varias temporadas (historico) y conservar Match.id.
    Devuelve (season, tmap, team_stadium, match_objs, season_label)."""
    season_label = f"{tournament} {year}"

    smap = _upsert_stadiums(db, stadiums)
    tmap, team_stadium = _upsert_teams(db, teams, smap)
    _upsert_players(db, players, tmap)

    # Temporada: reutiliza la fila si ya existe (no la duplica en cada sync)
    sn = db.query(models.Season).filter(models.Season.name == season_label).first()
    if sn is None:
        sn = models.Season(name=season_label, year=year, tournament_type=tournament)
        db.add(sn)
        db.flush()

    # La tabla se sustituye solo si es válida y completa; los agregados se validan en ENRICH. Los
    # partidos se actualizan in-place por el id estable de ESPN. Asi Match.id y
    # todas sus referencias sobreviven a cada sincronizacion.
    existing_for_season = db.query(models.Match).filter(models.Match.season_id == sn.id).all()
    is_espn = source == "espn"
    incoming_eids = {str(match["event_id"]) for match in matches if is_espn and match.get("event_id") is not None}
    existing_by_eid = {}
    if incoming_eids:
        existing_by_eid = {match.espn_event_id: match for match in db.query(models.Match).filter(models.Match.espn_event_id.in_(incoming_eids)).all()}
    def fixture_round_key(home, away, week, stage, round_name):
        # Sin id oficial, solo la misma jornada/fase permite reconocer un
        # aplazamiento. Nunca se adivina usando únicamente los dos equipos.
        if not week and not round_name:
            return None
        return home, away, week, stage or None, round_name or None

    existing_by_fixture: dict[Any, list[Any]] = {}
    existing_by_round: dict[Any, list[Any]] = {}
    for existing in existing_for_season:
        key = (existing.home_team_id, existing.away_team_id, to_naive_utc(existing.match_date))
        existing_by_fixture.setdefault(key, []).append(existing)
        key = fixture_round_key(existing.home_team_id, existing.away_team_id, existing.week_number, existing.stage_name, existing.round_name)
        if key is not None:
            existing_by_round.setdefault(key, []).append(existing)

    # Los agregados NO se borran aquí: su snapshot se valida en ENRICH.
    # Una tabla vacía/parcial conserva el último snapshot válido.
    previous_teams = {row.team_id for row in db.query(models.Standing).filter(models.Standing.season_id == sn.id).all()}
    if _valid_standings(standings, teams) and previous_teams.issubset({tmap.get(row.get("team_name")) for row in standings}):
        db.query(models.Standing).filter(models.Standing.season_id == sn.id).delete(synchronize_session=False)
    else:
        standings = []

    match_objs = []  # (Match, raw_dict) para enlazar eventos/alineaciones luego
    seen_keys = set()
    for raw_match in matches:
        hid = tmap.get(raw_match.get("home_team_id")) or tmap.get(raw_match.get("home_team"))
        aid = tmap.get(raw_match.get("away_team_id")) or tmap.get(raw_match.get("away_team"))
        if not hid or not aid:
            continue

        raw_eid = raw_match.get("event_id")
        eid = str(raw_eid) if is_espn and raw_eid is not None else None
        match_date = to_naive_utc(raw_match.get("match_date"))
        fixture_key = (hid, aid, match_date)
        round_key = fixture_round_key(hid, aid, raw_match.get("week"), raw_match.get("stage_name"), raw_match.get("round_name"))
        identity_key = ("espn", eid) if eid is not None else ("fixture", *fixture_key)
        if identity_key in seen_keys:
            logger.warning("Partido duplicado en el payload de sync: %s", identity_key)
            continue
        seen_keys.add(identity_key)

        match = existing_by_eid.get(eid) if eid is not None else None
        if match is None:
            candidates = existing_by_fixture.get(fixture_key, [])
            if not candidates and round_key is not None:
                candidates = existing_by_round.get(round_key, [])
                if eid is not None:
                    # Otro id oficial en otra fecha es otro partido (p. ej. Liguilla).
                    candidates = [old for old in candidates if old.espn_event_id in (None, eid)]
            if len(candidates) > 1:
                raise ValueError("Identidad de partido ambigua; se requiere un identificador oficial")
            match = candidates[0] if candidates else None
            if match is not None and eid is not None and match.espn_event_id not in (None, eid):
                raise ValueError("Conflicto de identidad ESPN: no se sustituye un identificador conocido")
            if match is None and round_key is None and any(
                old.home_team_id == hid and old.away_team_id == aid for old in existing_for_season
            ):
                raise ValueError("Identidad de partido ambigua sin id oficial ni jornada/fase")
        if match is None:
            match = models.Match()
            db.add(match)
            existing_for_season.append(match)

        if preserve_existing_season and match.season_id is not None and match.season_id != sn.id:
            logger.warning("Se conserva la temporada del partido ESPN %s pese a su nueva fecha", eid)
        else:
            # Un backfill explícito sí puede corregir la asignación del torneo.
            match.season_id = sn.id
        match.home_team_id = hid
        match.away_team_id = aid
        match.stadium_id = team_stadium.get(hid)
        match.match_date = match_date
        match.home_score = raw_match.get("home_score")
        match.away_score = raw_match.get("away_score")
        match.status = raw_match.get("status", "scheduled")
        # Una jornada deducida de la fecha no reemplaza la ya guardada: un
        # partido aplazado conserva su jornada aunque se juegue semanas después.
        if not (raw_match.get("week_inferred") and match.week_number):
            match.week_number = raw_match.get("week")
        match.stage_name = raw_match.get("stage_name")
        match.round_name = raw_match.get("round_name")
        if eid is not None:
            match.espn_event_id = eid
            match.external_event_id = eid

        db.flush()
        if eid is not None:
            existing_by_eid[eid] = match
        # Se actualizan también los índices del lote: dos filas del mismo
        # partido con fechas distintas no pueden crear identidades nuevas.
        if match not in existing_by_fixture.setdefault(fixture_key, []):
            existing_by_fixture[fixture_key].append(match)
        if round_key is not None and match not in existing_by_round.setdefault(round_key, []):
            existing_by_round[round_key].append(match)
        match_objs.append((match, raw_match))

    # No se eliminan ausentes: los scrapers agregan varias ventanas/endpoints y
    # una respuesta parcial no es una señal fiable de cancelacion. Un borrado
    # futuro debe llegar como tombstone explicito de una fuente autoritativa.

    for standing in standings:
        db.add(
            models.Standing(
                season_id=sn.id,
                team_id=tmap.get(standing.get("team_name")),
                position=standing["position"],
                played=standing["played"],
                won=standing["won"],
                drawn=standing["drawn"],
                lost=standing["lost"],
                goals_for=standing["goals_for"],
                goals_against=standing["goals_against"],
                goal_difference=standing["goals_for"] - standing["goals_against"],
                points=standing["points"],
            )
        )

    return sn, tmap, team_stadium, match_objs, season_label


@_serialized_sync
def run_sync(db, source: str = "espn"):
    """Ejecuta la sincronizacion completa de datos.

    Estrategia segura:
      1. FETCH: se descargan TODOS los datos externos a memoria primero.
         Si alguna fuente critica falla, se aborta sin tocar la BD,
         conservando los datos previos intactos.
      2. WRITE: upsert de partidos y reemplazo de agregados dentro de UNA sola
         transaccion. Si la escritura falla, se hace rollback y los datos viejos
         quedan intactos.
      3. ENRICH: stats avanzados, SofaScore y noticias se ejecutan de forma
         aislada; un fallo en estas etapas NO invalida el sync principal.
    """
    from app.providers.config import synthetic_mode
    if synthetic_mode():
        from app.providers.storage import load_synthetic
        result = load_synthetic(db)
        return {**result, "matches": db.query(models.Match).filter(models.Match.season_id == 2).count()}
    logger.info(f"Iniciando sincronizacion desde {source}")
    scraper = get_scraper(source)
    stale_sources = []

    def observe(name, operation):
        started = time.monotonic()
        try:
            ok = operation()
            if ok is False:
                raise InvalidSourceData("Snapshot no disponible")
            logger.info("fuente=%s resultado=current duracion=%.3f", name, time.monotonic() - started)
        except Exception as exc:
            db.rollback()
            stale_sources.append(name)
            logger.warning("fuente=%s resultado=stale error=%s duracion=%.3f",
                           name, type(exc).__name__, time.monotonic() - started)

    # -------- FASE 1: FETCH (sin tocar la BD) --------
    # Si algo critico falla aqui, abortamos antes de borrar nada.
    fetch_started = time.monotonic()
    try:
        raw_stadiums = scraper.get_stadiums()
        raw_teams = scraper.get_teams()
        raw_players = scraper.get_players()
        raw_matches = scraper.get_matches()
        raw_standings = scraper.get_standings()
    except Exception as e:
        logger.error("fuente=%s resultado=stale error=%s duracion=%.3f; se conservan datos previos",
                     source, type(e).__name__, time.monotonic() - fetch_started)
        raise

    if not raw_teams or not raw_matches:
        logger.error("Sync abortado: el scraper no devolvio equipos/partidos. Los datos previos se conservan intactos.")
        raise ValueError("Datos insuficientes del scraper; se aborta para no vaciar la BD")

    if source == "espn":
        updated_weeks = apply_known_week_overrides(raw_matches)
        logger.info(f"Overrides conocidos de jornadas aplicados: {updated_weeks}")

    calculate_week_numbers(raw_matches)
    # El torneo/ano se deduce de las fechas REALES de los partidos cargados
    # (p. ej. partidos jul-dic 2026 => "Apertura 2026"), no del mes actual.
    tournament, current_year = tournament_from_matches(raw_matches)
    logger.info(f"Temporada detectada de los datos: {tournament} {current_year}")

    # Red de seguridad: aborta (sin tocar la BD) si no es el torneo/ano esperado.
    _validate_season(tournament, current_year)
    # get_matches de ESPN aborta si falta una ventana: solo llegamos con las
    # seis ventanas completas. No asumimos un identificador oficial no verificado.
    season_matches = _matches_of_season(db, raw_matches, f"{tournament} {current_year}", source)
    # La tabla general no incluye Play-In ni Liguilla.
    regular_matches = _regular_season_matches(season_matches, len(raw_teams))
    counts = {t["name"]: 0 for t in raw_teams}
    for match in regular_matches:
        if match.get("status") == "finished":
            for side in ("home_team", "away_team"):
                name = match.get(side)
                counts[name] = counts.get(name, 0) + 1
    no_finished = not any(counts.values())
    # ESPN publica la tabla del torneo siguiente (en ceros) antes de que cambie el
    # torneo vigente. Solo se tolera un partido de retraso; más allá, o si suma
    # partidos de más, la tabla es de otro torneo y se reconstruye.
    if source == "espn" and any(
        not 0 <= counts.get(r.get("team_name"), 0) - (r.get("played") or 0) <= 1 for r in raw_standings
    ):
        if max(counts.values(), default=0) <= len(raw_teams) - 1:
            raw_standings = compute_standings_from_matches(regular_matches)
            # Los equipos que aún no debutan tienen ceros calculados, no resultados inventados.
            if raw_standings:
                present = {r["team_name"] for r in raw_standings}
                for team in raw_teams:
                    if team["name"] not in present:
                        raw_standings.append(dict(team_name=team["name"], position=len(raw_standings) + 1,
                                                 played=0, won=0, drawn=0, lost=0, goals_for=0,
                                                 goals_against=0, goal_difference=0, points=0))
            logger.warning("fuente=espn:standings resultado=current accion=reconstruida_desde_partidos")
        else:
            raw_standings = []
    if not _valid_standings(raw_standings, raw_teams) and not (source == "espn" and no_finished and not raw_standings):
        stale_sources.append(f"{source}:standings")
        logger.warning("fuente=%s:standings resultado=stale error=InvalidSourceData", source)

    old_season = db.query(models.Season).filter(models.Season.name == f"{tournament} {current_year}").first()
    if old_season is not None:
        old_finished = {str(m.espn_event_id) for m in db.query(models.Match).filter(
            models.Match.season_id == old_season.id, models.Match.status == "finished").all() if m.espn_event_id}
        incoming_finished = {str(m["event_id"]) for m in raw_matches if m.get("status") == "finished" and m.get("event_id")}
        if source == "espn" and not old_finished.issubset(incoming_finished):
            raw_standings = []
            stale_sources.append(f"{source}:standings")
        previous_teams = {r.team_id for r in db.query(models.Standing).filter(models.Standing.season_id == old_season.id).all()}
        incoming_ids = {t["id"] for t in raw_teams if t.get("name") in {r.get("team_name") for r in raw_standings}}
        if not previous_teams.issubset(incoming_ids):
            stale_sources.append(f"{source}:standings")

    # -------- FASE 2: WRITE (una sola transaccion, NO destructiva entre temporadas) --------
    try:
        sn, tmap, team_stadium, match_objs, season_label = _write_season_data(
            db,
            stadiums=raw_stadiums,
            teams=raw_teams,
            players=raw_players,
            matches=raw_matches,
            standings=raw_standings,
            tournament=tournament,
            year=current_year,
            source=source,
            preserve_existing_season=True,
        )
        db.commit()
    except Exception as e:
        db.rollback()
        logger.error(f"Sync fallo durante la escritura, rollback aplicado. Los datos previos se conservan: {type(e).__name__}")
        raise

    # Demo es una fuente local completa, no una base para enriquecer con datos
    # reales. Salir ANTES de cualquier proveedor evita conexiones aun cuando
    # los enriquecimientos capturen sus errores y el sync parezca exitoso.
    if source == "demo":
        return {
            "stadiums": len(raw_stadiums),
            "teams": len(raw_teams),
            "players": db.query(models.Player).count(),
            "matches": db.query(models.Match).filter(models.Match.season_id == sn.id).count(),
            "season": season_label,
            "data_status": "current",
            "stale_sources": [],
        }

    # -------- FASE 3: ENRICH (aislado, no critico) --------
    # Escudos, fundacion y capacidad via TheSportsDB (cruce por idESPN)
    observe("extras:assets", lambda: _enrich_team_assets(db))

    observe("espn:aggregates", lambda: sync_all_stats(db, season_matches, scraper, tmap, season_label))
    observe("sofascore:events", lambda: _sync_sofascore_event_ids(db))
    observe("365scores:detail", lambda: _sync_365_match_details(db, season_label, sn.id))

    # Cruce de identidad ESPN<->365Scores: rellena players.external_365_id para
    # poder emparejar stats por id exacto (no por nombre). Best-effort.
    try:
        from app.services.player_identity import build_player_identity_map

        res = build_player_identity_map(db, season_label)
        logger.info(f"Identidad de jugadores: {res['mapped']}/{res['sources_365']} mapeados")
    except Exception as e:
        db.rollback()
        stale_sources.append("365scores:identity")
        logger.warning("fuente=365scores:identity resultado=stale error=%s", type(e).__name__)

    # Detalle por partido: eventos (goles/tarjetas/cambios) y alineaciones.
    # Se enlaza por el id externo del partido (solo partidos jugados).
    try:
        match_map = {}
        for mo, raw in match_objs:
            if raw.get("status") in ("finished", "live") and raw.get("event_id") is not None:
                match_map[str(raw["event_id"])] = {
                    "match_id": mo.id,
                    "home": raw.get("home_team"),
                    "away": raw.get("away_team"),
                }
        observe("espn:events-lineups", lambda: _sync_events_and_lineups(db, scraper, match_map, tmap))
    except Exception as e:
        db.rollback()
        stale_sources.append("espn:events-lineups")
        logger.warning("fuente=espn:events-lineups resultado=stale error=%s", type(e).__name__)

    # News sync (aislado para no invalidar el resto): combina RSS + 365Scores.
    try:
        news_started = time.monotonic()
        news_items = fetch_news(limit=50)
        stale_sources.extend(getattr(news_items, "stale_sources", []))
        if not news_items:
            stale_sources.append("rss:news")
        # 365Scores: feed propio de Liga MX (con imagen)
        try:
            from app.providers import Scores365Scraper

            def _parse_365_date(v):
                if not v:
                    return None
                try:
                    return datetime.fromisoformat(v).replace(tzinfo=None)
                except (ValueError, TypeError):
                    return None

            scores_news = Scores365Scraper().get_news(limit=30)
            if not scores_news:
                stale_sources.append("365scores:news")
            for n in scores_news:
                if n.get("url") and n.get("title"):
                    news_items.append(
                        {
                            "title": n["title"],
                            "link": n["url"],
                            "description": n["title"],
                            "source": "365Scores",
                            "image_url": n.get("image"),
                            "published_at": _parse_365_date(n.get("published_at")),
                        }
                    )
        except Exception as e:
            stale_sources.append("365scores:news")
            logger.warning("fuente=365scores:news resultado=stale error=%s", type(e).__name__)

        # Dedup por enlace
        seen, unique = set(), []
        for n in news_items:
            link = n.get("link")
            if not link or not n.get("title") or link in seen:
                continue
            seen.add(link)
            unique.append(n)

        for n in unique:
            item = db.query(models.News).filter(models.News.link == n["link"]).first()
            if item is None:
                item = models.News(link=n["link"])
                db.add(item)
            for field in ("title", "description", "source", "image_url", "published_at"):
                if n.get(field) is not None:
                    setattr(item, field, n[field])
        db.commit()
        logger.info("fuente=news resultado=%s filas=%s duracion=%.3f", "current" if unique else "stale", len(unique), time.monotonic() - news_started)
    except Exception as e:
        db.rollback()
        stale_sources.append("rss:news")
        logger.warning("fuente=news resultado=stale error=%s", type(e).__name__)

    logger.info("Sincronizacion completada")

    return {
        "stadiums": len(raw_stadiums),
        "teams": len(raw_teams),
        "players": len(db.query(models.Player).all()),
        "matches": db.query(models.Match).filter(models.Match.season_id == sn.id).count(),
        "season": season_label,
        "data_status": "stale" if f"{source}:standings" in stale_sources else "current",
        "stale_sources": sorted(set(stale_sources)),
    }


def run_sync_with_log(db, source: str = "espn"):
    """Ejecuta run_sync y registra el resultado (exito o error) en sync_logs.
    Devuelve el resultado del sync; relanza la excepcion si falla."""
    from app.providers.config import synthetic_mode
    if synthetic_mode():
        source = "synthetic"
    started = datetime.now(timezone.utc)
    try:
        result = run_sync(db, source)
    except Exception as e:
        if synthetic_mode():
            # Ni siquiera un log de error debe escribir en una BD ajena.
            raise
        try:
            db.rollback()
            db.add(
                models.SyncLog(
                    source=source,
                    status="error",
                    detail=str(e)[:500],
                    started_at=started,
                    duration_seconds=(datetime.now(timezone.utc) - started).total_seconds(),
                )
            )
            db.commit()
        except Exception:
            db.rollback()
        raise
    status, detail = _sync_log_outcome(result)
    try:
        db.add(
            models.SyncLog(
                source=source,
                status=status,
                detail=detail,
                season=result.get("season"),
                teams=result.get("teams"),
                players=result.get("players"),
                matches=result.get("matches"),
                started_at=started,
                duration_seconds=(datetime.now(timezone.utc) - started).total_seconds(),
            )
        )
        db.commit()
    except Exception:
        db.rollback()
    _invalidate_sync_cache(local_only=source == "demo")
    return result


@_serialized_sync
def run_backfill(db, year: int, tournament: str, source: str = "espn"):
    """Carga (backfill) una temporada PASADA concreta sin tocar las demas.

    A diferencia de run_sync (que detecta el torneo vigente y enriquece con datos
    en vivo), aqui el operador indica explicitamente el torneo+ano. Reusa el WRITE
    no destructivo (_write_season_data), por lo que acumula la temporada en el
    historico. La tabla se RECONSTRUYE desde los resultados (no se pide a ESPN).

    No enriquece con 365Scores/noticias (esos datos solo existen para lo reciente).
    """
    from app.providers.config import synthetic_mode
    if synthetic_mode():
        if year != 2099 or tournament not in ("Apertura", "Clausura"):
            raise ValueError("El escenario propio solo contiene Clausura 2099 y Apertura 2099")
        from app.providers.storage import load_synthetic
        result = load_synthetic(db)
        sn = db.query(models.Season).filter_by(name=f"{tournament} {year}").one()
        query = db.query(models.Match).filter_by(season_id=sn.id)
        return {**result, "season": sn.name, "matches": query.count(),
                "finished_matches": query.filter_by(status="finished").count(),
                "standings_rows": db.query(models.Standing).filter_by(season_id=sn.id).count()}
    if tournament not in ("Apertura", "Clausura"):
        raise ValueError("tournament debe ser 'Apertura' o 'Clausura'")
    logger.info(f"Backfill de {tournament} {year} desde {source}")
    scraper = get_scraper(source)

    try:
        raw_stadiums = scraper.get_stadiums()
        raw_teams = scraper.get_teams()
        raw_players = scraper.get_players()
        raw_matches = scraper.get_matches(season_id=year, tournament=tournament)
    except Exception as e:
        logger.error(f"Backfill abortado: fallo al obtener datos: {e}")
        raise

    if not raw_matches:
        raise ValueError(f"Sin partidos para {tournament} {year}; no se backfillea nada")

    calculate_week_numbers(raw_matches)
    standings = compute_standings_from_matches(_regular_season_matches(raw_matches, len(raw_teams)))

    try:
        sn, tmap, team_stadium, match_objs, season_label = _write_season_data(
            db,
            stadiums=raw_stadiums,
            teams=raw_teams,
            players=raw_players,
            matches=raw_matches,
            standings=standings,
            tournament=tournament,
            year=year,
            source=source,
        )
        db.commit()
    except Exception as e:
        db.rollback()
        logger.error(f"Backfill fallo durante la escritura, rollback aplicado: {e}")
        raise

    finished = sum(1 for m in raw_matches if m.get("status") == "finished")
    logger.info(f"Backfill {season_label} OK: {len(raw_matches)} partidos, tabla de {len(standings)} equipos")
    return {
        "season": season_label,
        "teams": len(raw_teams),
        "matches": db.query(models.Match).filter(models.Match.season_id == sn.id).count(),
        "finished_matches": finished,
        "standings_rows": len(standings),
    }


def run_backfill_with_log(db, year: int, tournament: str, source: str = "espn"):
    """Ejecuta run_backfill y registra el resultado en sync_logs."""
    from app.providers.config import synthetic_mode
    if synthetic_mode():
        source = "synthetic"
    started = datetime.now(timezone.utc)
    try:
        result = run_backfill(db, year, tournament, source)
    except Exception as e:
        if synthetic_mode():
            # Ni siquiera un log de error debe escribir en una BD ajena.
            raise
        try:
            db.rollback()
            db.add(
                models.SyncLog(
                    source=f"backfill:{tournament} {year}",
                    status="error",
                    detail=str(e)[:500],
                    started_at=started,
                    duration_seconds=(datetime.now(timezone.utc) - started).total_seconds(),
                )
            )
            db.commit()
        except Exception:
            db.rollback()
        raise
    status, detail = _sync_log_outcome(result)
    try:
        db.add(
            models.SyncLog(
                source=f"backfill:{source}",
                status=status,
                detail=detail,
                season=result.get("season"),
                teams=result.get("teams"),
                matches=result.get("matches"),
                started_at=started,
                duration_seconds=(datetime.now(timezone.utc) - started).total_seconds(),
            )
        )
        db.commit()
    except Exception:
        db.rollback()
    _invalidate_sync_cache(local_only=source == "demo")
    return result
