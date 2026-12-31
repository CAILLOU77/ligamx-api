import re
import time
import logging
from app.scrapers.source_http import InvalidSourceData

from typing import Any
from app import models

logger = logging.getLogger(__name__)


def drop_superseded_goals(events, total):
    """Quita goles que ESPN publicó dos veces al corregir la crónica.

    Solo actúa si hay más goles que en el marcador oficial. Dos goles con el
    mismo marcador parcial ("Goal! Toluca 1, Atlas 0.") son el mismo gol: queda
    la versión más reciente. Si aun así no cuadra, devuelve la lista original."""
    goals = [e for e in events if e.get("scoringPlay")]
    if total is None or len(goals) <= total:
        return events
    latest: dict[Any, Any] = {}
    for goal in goals:
        partial = re.match(r"(?:Own )?Goal[^!]*!?\s*(.+?\d+, .+? \d+)\.", goal.get("text") or "")
        if partial is None or not goal.get("wallclock"):
            return events
        kept = latest.get(partial.group(1))
        if kept is None or goal["wallclock"] > kept["wallclock"]:
            latest[partial.group(1)] = goal
    if len(latest) != total:
        return events
    keep = {id(goal) for goal in latest.values()}
    return [e for e in events if not e.get("scoringPlay") or id(e) in keep]


def sync_all_stats(db, matches, scraper, tmap, season=None):
    from app.season import current_season_year
    season = season or current_season_year()
    def num(v):
        if v is None: return None
        s = str(v).replace("%", "").replace(",", "").strip()
        try: return int(s)
        except ValueError:
            try: return float(s)
            except ValueError: return None


    # Un agregado de temporada solo se sustituye con TODOS los resúmenes.
    finished = {str(m["event_id"]): m for m in matches if m.get("status") == "finished" and m.get("event_id")}
    existing = {m.espn_event_id for m in db.query(models.Match).join(models.Season).filter(
        models.Season.name == season, models.Match.status == "finished").all() if m.espn_event_id}
    if not finished or not existing.issubset(finished):
        raise InvalidSourceData("Lote de partidos incompleto")
    snapshots = {}
    for eid, match in finished.items():
        data = scraper._get_json(f"https://site.api.espn.com/apis/site/v2/sports/soccer/mex.1/summary?event={eid}")
        teams = data.get("boxscore", {}).get("teams")
        if (not isinstance(teams, list) or len(teams) != 2 or
                {t.get("team", {}).get("displayName") for t in teams} != {match.get("home_team"), match.get("away_team")} or
                any(not t.get("statistics") for t in teams) or not isinstance(data.get("keyEvents"), list)):
            raise InvalidSourceData("Resumen incompleto")
        for team in teams:
            if not any(stat.get("name") in {"totalShots", "possessionPct", "shotsOnTarget"} and
                       num(stat.get("displayValue")) is not None for stat in team["statistics"]):
                raise InvalidSourceData("Estadísticas sin valores utilizables")
        total = (match.get("home_score") or 0) + (match.get("away_score") or 0)
        data["keyEvents"] = drop_superseded_goals(data["keyEvents"], total)
        goals = [e for e in data["keyEvents"] if e.get("scoringPlay")]
        if (len(goals) != total or
                any(not e.get("participants") or not e["participants"][0].get("athlete", {}).get("displayName") for e in goals)):
            raise InvalidSourceData("Eventos de gol incompletos")
        for event in data["keyEvents"]:
            if event.get("scoringPlay") or "Card" in event.get("type", {}).get("text", ""):
                parts = event.get("participants")
                if not parts or event.get("team", {}).get("displayName") not in tmap or any(
                        not str(part.get("athlete", {}).get("id", "")).isdigit() or
                        not part.get("athlete", {}).get("displayName") for part in parts):
                    raise InvalidSourceData("Participantes incompletos")
        snapshots[eid] = data
    pids = {p.id for p in db.query(models.Player).all()}
    scorers: dict[str, Any] = {}
    ms: list[Any] = []
    ps: dict[str, Any] = {}
    seen: dict[str, Any] = {}


    def add_player(ath, tname, tid, field, eid):
        if not ath: return
        name = ath.get("displayName")
        pid = ath.get("id")
        if not name or not pid: return
        ip = int(pid)
        if ip not in pids:
            db.add(models.Player(id=ip, name=name, team_id=tid))
            pids.add(ip)
        key = (name, ip)
        seen.setdefault(key, set()).add(eid)  # type: ignore[call-overload]
        ps.setdefault(key, {"player_id": ip, "player_name": name, "team_id": tid, "team_name": tname, "season": season, "goals": 0, "assists": 0, "yellow_cards": 0, "red_cards": 0})[field] += 1  # type: ignore[call-overload]

    for eid, m in finished.items():
        data = snapshots[eid]
        for team in data.get("boxscore", {}).get("teams", []):
            tname = team.get("team", {}).get("displayName")
            ts = {s.get("name"): s.get("displayValue") for s in team.get("statistics", [])}
            ms.append(models.MatchStat(
                team_id=tmap.get(tname), team_name=tname, event_id=str(eid), season=season,
                possession=num(ts.get("possessionPct")), shots=num(ts.get("totalShots")),
                shots_on_target=num(ts.get("shotsOnTarget")), corners=num(ts.get("wonCorners")),
                fouls=num(ts.get("foulsCommitted")), yellow_cards=num(ts.get("yellowCards")),
                red_cards=num(ts.get("redCards")), offsides=num(ts.get("offsides")),
                saves=num(ts.get("saves")), passes=num(ts.get("accuratePasses")),
                total_passes=num(ts.get("totalPasses")), tackles=num(ts.get("effectiveTackles")),
                interceptions=num(ts.get("interceptions")), blocked_shots=num(ts.get("blockedShots")),
                crosses=num(ts.get("accurateCrosses")), long_balls=num(ts.get("accurateLongBalls")),
            ))
        for ev in data.get("keyEvents", []):
            etype = ev.get("type", {}).get("text", "")
            tname = ev.get("team", {}).get("displayName")
            tid = tmap.get(tname)
            parts = ev.get("participants", [])
            if ev.get("scoringPlay"):
                if parts:
                    scorer = parts[0].get("athlete", {})
                    sname = scorer.get("displayName")
                    if sname:
                        scorers[(sname, tname)] = scorers.get((sname, tname), {"player": sname, "team": tname, "goals": 0, "season": season})  # type: ignore[call-overload, index]
                        scorers[(sname, tname)]["goals"] += 1  # type: ignore[index]
                for i, part in enumerate(parts):
                    if not part: continue
                    ath = part.get("athlete", {})
                    add_player(ath, tname, tid, "goals" if i == 0 else "assists", eid)
            elif "Yellow Card" in etype:
                if parts: add_player(parts[0].get("athlete", {}), tname, tid, "yellow_cards", eid)
            elif "Red Card" in etype:
                if parts: add_player(parts[0].get("athlete", {}), tname, tid, "red_cards", eid)
        time.sleep(0.15)
    # Un campo opcional ausente no borra su último valor conocido.
    previous = {(row.event_id, row.team_name): {column.name: getattr(row, column.name) for column in models.MatchStat.__table__.columns}
                for row in db.query(models.MatchStat).filter(models.MatchStat.season == season).all()}
    for row in ms:
        old = previous.get((row.event_id, row.team_name))
        if old:
            for column in models.MatchStat.__table__.columns:
                if column.name != "id" and getattr(row, column.name) is None:
                    setattr(row, column.name, old[column.name])
    for model in (models.TopScorer, models.MatchStat, models.PlayerStat):
        db.query(model).filter(model.season == season).delete(synchronize_session=False)
    for s in scorers.values(): db.add(models.TopScorer(**s))
    for m in ms: db.add(m)
    for k, s in ps.items():
        s["matches_played"] = len(seen[k])
        db.add(models.PlayerStat(**s))
    db.commit()
    logger.info("fuente=espn:aggregates resultado=current filas=%s", len(ms))
    return True
