"""Adaptadores locales: proyectan datos propios a los contratos públicos legados."""
import base64
from copy import deepcopy
from functools import lru_cache
from datetime import timezone

from fastapi import HTTPException

from app.providers.dataset import build_dataset, CLUBS


@lru_cache(maxsize=1)
def _scenario():
    return build_dataset()


class SyntheticESPN:
    source_name = "synthetic"

    def __init__(self):
        # El escenario privado nunca se devuelve directamente al consumidor.
        self.data = _scenario()

    def _match(self, event_id):
        found = next((m for m in self.data["matches"] if str(m["id"]) == str(event_id)), None)
        if found is None:
            raise HTTPException(status_code=404, detail="Partido ficticio no encontrado")
        return deepcopy(found)

    def _rows(self, table, field, value):
        return deepcopy([r for r in self.data[table] if str(r[field]) == str(value)])

    def get_stadiums(self):
        return deepcopy(self.data["stadiums"])

    def get_teams(self):
        return [{**deepcopy(t), "stadium_name": f"Cancha Imaginaria {t['id']}"} for t in self.data["teams"]]

    def get_players(self):
        return [{**deepcopy(p), "team_name": CLUBS[p["team_id"] - 1]} for p in self.data["players"]]

    def _public_match(self, m):
        return {**deepcopy(m), "event_id": m["id"], "home_team": CLUBS[m["home_team_id"] - 1],
                "away_team": CLUBS[m["away_team_id"] - 1], "week": m["week_number"]}

    def get_matches(self, season_id=None, tournament=None):
        if season_id is not None and int(season_id) not in (1, 2, 2099):
            return []
        sid = 1 if tournament == "Clausura" or season_id == 1 else 2
        return [self._public_match(m) for m in self.data["matches"] if m["season_id"] == sid]

    def get_standings(self):
        return [{**deepcopy(s), "team_name": CLUBS[s["team_id"] - 1]} for s in self.data["standings"] if s["season_id"] == 2]

    def get_live_matches(self):
        return [m for m in self.get_matches() if m["status"] == "live"]

    def get_matches_by_date(self, date_str):
        # La fecha por defecto de la ruta es la del sistema; el escenario es fijo.
        return [m for m in self.get_matches() if m["match_date"].strftime("%Y%m%d") == date_str]

    def get_match_stats(self, event_id):
        self._match(event_id)
        return self._rows("match_stats", "event_id", event_id)

    def get_match_events(self, event_id, strict=False):
        self._match(event_id)
        return [{"type": e["description"], "category": e["event_type"], "minute": str(e["event_time"]),
                 "period": 1, "team_name": e["team_name"], "player": e["player_name"],
                 "scoring_play": e["event_type"] == "goal"} for e in self._rows("match_events", "match_id", event_id)]

    def get_match_cards(self, event_id):
        return [e for e in self.get_match_events(event_id) if e["category"] in {"yellow_card", "red_card"}]

    def get_match_lineups(self, event_id, strict=False):
        m = self._match(event_id)
        teams = []
        for side in ("home", "away"):
            tid = m[f"{side}_team_id"]
            rows = [r for r in self._rows("match_lineups", "match_id", event_id) if r["team_id"] == tid]
            def project(r):
                return dict(player_id=r["player_id"], name=r["player_name"], jersey=r["jersey_number"],
                            position=r["position"], formation_place=r["jersey_number"], subbed_in=False, subbed_out=False)
            teams.append(dict(team_name=CLUBS[tid - 1], home_away=side, formation="4-3-3",
                starters=[project(r) for r in rows if not r["is_substitute"]],
                substitutes=[project(r) for r in rows if r["is_substitute"]]))
        return {"event_id": str(event_id), "teams": teams}

    def get_match_live(self, event_id):
        m = self._public_match(self._match(event_id))
        return {k: m[k] for k in ("event_id", "home_team", "away_team", "home_score", "away_score", "status")} | {
            "status_detail": "Escenario sintético estático", "clock": "40:00" if m["status"] == "live" else "90:00", "period": 1}

    def get_team_season_stats(self, team_id, year=None):
        stats = [s for s in self.data["player_stats"] if s["team_id"] == int(team_id) and s["season"] == "Apertura 2099"]
        return {"team_id": int(team_id), "season_year": year or 2099, "categories": {
            "attacking": {"goals": sum(s["goals"] for s in stats), "assists": sum(s["assists"] for s in stats)}}}


class Synthetic365(SyntheticESPN):
    def get_match_info(self, game_id, game=None):
        m = self._public_match(self._match(game_id))
        return {"game_id": game_id, **{k: m[k] for k in ("home_team", "away_team", "home_score", "away_score", "status")},
                "start_time": m["match_date"].isoformat(), "round": m["week"], "season_num": 2099,
                "venue": f"Cancha Imaginaria {m['stadium_id']}", "referee": m["referee"],
                "officials": [{"name": m["referee"], "id": 1}]}

    def get_match_lineups(self, game_id, strict=False):
        lineup = super().get_match_lineups(game_id)
        for team in lineup["teams"]:
            team["players"] = [{**p, "starter": starter, "rating": 7.0, "field_line": 2, "field_side": 1}
                               for group, starter in (("starters", True), ("substitutes", False)) for p in team.pop(group)]
            team["status"] = "confirmed"
        return {"game_id": game_id, "teams": lineup["teams"]}

    def get_probable_lineup(self, game_id, game=None):
        m = self._match(game_id)
        if m["status"] != "scheduled":
            return {"disponible": False, "fuente": "synthetic", "game_id": game_id,
                    "motivo": "El XI ya está confirmado en este escenario ficticio", "equipos": []}
        teams = []
        for side in ("home", "away"):
            tid = m[f"{side}_team_id"]
            teams.append({"equipo": CLUBS[tid - 1], "condicion": "local" if side == "home" else "visitante",
                          "formacion": "4-3-3", "confirmada": False, "titulares_probables": [
                              {"player_id": p["id"], "name": p["name"], "jersey": p["number"], "position": p["position"]}
                              for p in self.data["players"] if p["team_id"] == tid and p["number"] < 12]})
        return {"disponible": True, "fuente": "synthetic", "game_id": game_id, "equipos": teams}

    def get_match_events(self, game_id, strict=False):
        return [{"category": e["category"], "type": e["type"], "subtype": None, "minute": e["minute"],
                 "team_name": e["team_name"], "player": e["player"], "is_major": e["scoring_play"]}
                for e in super().get_match_events(game_id, strict)]

    def get_match_player_stats(self, game_id, game=None):
        self._match(game_id)
        teams = []
        for side in ("home", "away"):
            tid = self._match(game_id)[f"{side}_team_id"]
            rows = [r for r in self._rows("player_match_stats", "match_id", game_id) if r["team_id"] == tid]
            teams.append({"team_id": tid, "team_name": CLUBS[tid - 1], "home_away": side, "formation": "4-3-3",
                          "players": [dict(player_id=r["player_id"], name=r["player_name"], starter=bool(r["starter"]),
                                           rating=r["rating"], stats=r["stats"], stats_by_type={}) for r in rows]})
        return {"game_id": game_id, "teams": teams}

    def get_player_season_leaders(self, category_id=None):
        categories = [(1, "Goles", "goals"), (3, "Asistencias", "assists")]
        return [{"category_id": cid, "category": name, "leaders": [
            {"rank": rank, "id": r["player_id"], "name": r["player_name"], "team_id": r["team_id"],
             "position": None, "value": r[field], "note": "Sintético"}
            for rank, r in enumerate(sorted([s for s in self.data["player_stats"] if s["season"] == "Apertura 2099"],
                                            key=lambda s: s[field], reverse=True)[:20], 1)]}
            for cid, name, field in categories if category_id is None or cid == category_id]

    def get_team_season_leaders(self, category_id=None):
        if category_id not in (None, 1):
            return []
        return [{"category_id": 1, "category": "Goles", "leaders": [
            {"rank": i, "id": r["team_id"], "name": r["team_name"], "value": r["goals_for"]}
            for i, r in enumerate(self.get_standings(), 1)]}]

    def get_news(self, limit=30):
        return [{"title": n["title"], "url": n["link"], "image": None, "published_at": n["published_at"].isoformat()}
                for n in self.data["news"]][:limit]

    def get_goalkeepers(self):
        return [{"player_id": p["id"], "name": p["name"], "team_id": p["team_id"],
                 "team_name": CLUBS[p["team_id"] - 1], "clean_sheets": 2, "saves": 12,
                 "goals_conceded": 8, "penalties_saved": 0} for p in self.data["players"] if p["number"] == 1]

    def get_match_shots(self, game_id, game=None):
        self._match(game_id)
        m = self._match(game_id)
        shots = [{"player_id": r["player_id"], "player": r["player_name"], "team": r["team_name"],
                  "side": "home" if r["team_id"] == m["home_team_id"] else "away", "minute": 12,
                  "x": 85, "y": 45, "xg": r["xg"], "xgot": 0.1, "outcome": "Gol" if r["goals"] else "Atajado",
                  "is_goal": bool(r["goals"]), "body_part": "foot", "placement": "centro"}
                 for r in self._rows("player_match_stats", "match_id", game_id) if r["shots"]]
        totals = {side: {"shots": sum(s["side"] == side for s in shots),
                         "xg": round(sum(s["xg"] for s in shots if s["side"] == side), 2),
                         "xgot": round(sum(s["xgot"] for s in shots if s["side"] == side), 2),
                         "goals": sum(s["is_goal"] for s in shots if s["side"] == side)} for side in ("home", "away")}
        return {"game_id": game_id, "shots": shots, "totals": totals,
                "teams": {"home": CLUBS[m["home_team_id"] - 1], "away": CLUBS[m["away_team_id"] - 1]}}

    def get_match_top_performers(self, game_id, game=None):
        m = self._match(game_id)
        rows = self._rows("player_match_stats", "match_id", game_id)
        def best(tid):
            found = sorted([r for r in rows if r["team_id"] == tid], key=lambda r: r["rating"], reverse=True)
            if not found:
                return None
            r = found[0]
            return {"player_id": r["player_id"], "name": r["player_name"], "position": "FW", "stats": r["stats"]}
        return {"game_id": game_id, "categories": [{"category": "Rating ficticio",
                "home": best(m["home_team_id"]), "away": best(m["away_team_id"])}]}

    def get_match_heatmaps(self, game_id, game=None):
        self._match(game_id)
        svg = '<svg xmlns="http://www.w3.org/2000/svg" width="120" height="80"><rect width="120" height="80" fill="#243"/><circle cx="70" cy="40" r="20" fill="#fc0" opacity=".7"/><text x="2" y="12" fill="white" font-size="9">SINTÉTICO</text></svg>'
        image = "data:image/svg+xml;base64," + base64.b64encode(svg.encode()).decode()
        m = self._match(game_id)
        teams = []
        for side in ("home", "away"):
            tid = m[f"{side}_team_id"]
            teams.append({"team_id": tid, "team_name": CLUBS[tid - 1], "home_away": side, "players": [
                {"player_id": r["player_id"], "name": r["player_name"], "position": r["position"], "heatmap_url": image}
                for r in self._rows("match_lineups", "match_id", game_id) if r["team_id"] == tid]})
        return {"game_id": game_id, "teams": teams}

    def get_transfers(self, status=None, year=None):
        available = status in (None, "rumor") and year in (None, 2099)
        return {"season": year or 2099, "disponible": available,
                "equipos": {CLUBS[0]: {"altas": [{"jugador": "Atleta Ficticio 01-12", "desde": CLUBS[1],
                "tipo": "loan"}], "bajas": []}} if available else {}}


class SyntheticSofa(SyntheticESPN):
    def _event(self, m):
        return {"id": m["id"], "homeTeam": {"id": m["home_team_id"], "name": CLUBS[m["home_team_id"] - 1]},
                "awayTeam": {"id": m["away_team_id"], "name": CLUBS[m["away_team_id"] - 1]},
                "status": {"type": m["status"]}, "homeScore": {"current": m["home_score"]},
                "awayScore": {"current": m["away_score"]}, "startTimestamp": int(m["match_date"].replace(tzinfo=timezone.utc).timestamp())}

    def get_events(self, season_id=None):
        return [self._event(m) for m in self.data["matches"] if m["season_id"] == 2]

    def get_match_details(self, event_id):
        return {"event": self._event(self._match(event_id))}

    def get_match_incidents(self, event_id):
        self._match(event_id)
        return {"incidents": [{"incidentType": "goal" if e["event_type"] == "goal" else "card",
            "incidentClass": "regular" if e["event_type"] == "goal" else "yellow", "time": e["event_time"],
            "isHome": bool(e["is_home"]), "player": {"id": e["player_id"], "name": e["player_name"]}}
            for e in self._rows("match_events", "match_id", event_id)]}

    def get_lineups(self, event_id):
        teams = super().get_match_lineups(event_id)["teams"]
        return {t["home_away"]: {"formation": t["formation"], "players": [
            {"player": {"id": p["player_id"], "name": p["name"]}, "shirtNumber": p["jersey"]}
            for p in t["starters"]]} for t in teams}

    def get_player_stats(self, season_id=None, limit=100):
        return deepcopy([p for p in self.data["player_stats"] if p["season"] == "Apertura 2099"][:limit])


class SyntheticExtras(SyntheticESPN):
    def _extras_event(self, m):
        return {"event_id": str(m["id"]), "title": f"{m['home_team']} vs {m['away_team']}", "round": m["week"],
                "season": "2099", **{k: m[k] for k in ("home_team", "away_team", "home_score", "away_score", "status")},
                "date": m["match_date"].date().isoformat(), "time": "18:00:00", "timestamp": m["match_date"].isoformat(),
                "venue": f"Cancha Imaginaria {m['stadium_id']}", "thumbnail": None, "video": None, "poster": None}

    def get_highlights(self):
        from app.providers.assets import VIDEO
        return [{**self._extras_event(m), "video": VIDEO} for m in self.get_matches() if m["status"] == "finished"][:5]

    def get_upcoming_events(self):
        return [self._extras_event(m) for m in self.get_matches() if m["status"] == "scheduled"]

    def get_team_assets(self):
        return [{"espn_team_id": t["id"], "name": t["name"], "nickname": "Imaginarios", "badge": None, "jersey": None,
                 "stadium_image": None, "website": None,
                 "stadium": f"Cancha Imaginaria {t['id']}", "stadium_capacity": 12000 + t["id"] * 100,
                 "founded": t["founded"], "description_es": "Club inventado para una demostración sin proveedores."}
                for t in self.get_teams()]

    def get_team_assets_by_espn(self, espn_team_id):
        return next((t for t in self.get_team_assets() if t["espn_team_id"] == espn_team_id), {})


class SyntheticNews(SyntheticESPN):
    def fetch_news(self, limit=50):
        return deepcopy(self.data["news"][:limit])


ADAPTERS = {"espn": SyntheticESPN, "365scores": Synthetic365, "sofascore": SyntheticSofa,
            "extras": SyntheticExtras, "news": SyntheticNews}
