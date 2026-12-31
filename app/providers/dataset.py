"""Escenario original, determinista y ficticio. Sin payloads de terceros.

La fecha del escenario es diciembre de 2099: no representa una temporada real.
Un solo origen genera tanto las filas SQL como los contratos de los adaptadores.
"""
from datetime import datetime, timedelta
from typing import Any

DATASET_VERSION = "liga-imaginaria-v1"
REFERENCE = datetime(2099, 12, 15, 18)
CLUBS = (
    "Faros de Bruma", "Cometas de Nácar", "Luciérnagas del Valle",
    "Astrolabios de Cobre", "Nómadas de Cristal", "Ecos del Bosque",
    "Molinos de Aurora", "Velas de Arcilla", "Alquimistas del Río", "Órbitas del Sur",
)


def build_dataset() -> dict[str, list[dict]]:
    from app.services.sync_service import compute_standings_from_matches

    data: dict[str, list[dict]] = {name: [] for name in (
        "stadiums", "teams", "seasons", "players", "matches", "standings",
        "top_scorers", "news", "match_stats", "player_stats", "player_match_stats",
        "match_events", "match_lineups", "match_odds",
    )}
    for tid, club in enumerate(CLUBS, 1):
        data["stadiums"].append(dict(id=tid, name=f"Cancha Imaginaria {tid}",
                                     city=f"Villa Inventada {tid}", capacity=12000 + tid * 100))
        data["teams"].append(dict(id=tid, name=club, short_name=f"F{tid:02}",
                                  city=f"Villa Inventada {tid}", founded=2080 + tid,
                                  colors="Índigo y marfil", stadium_id=tid))
        for number in range(1, 13):
            pid = (tid - 1) * 12 + number
            position = "GK" if number == 1 else "DF" if number < 6 else "MF" if number < 9 else "FW"
            data["players"].append(dict(id=pid, team_id=tid, name=f"Atleta Ficticio {tid:02}-{number:02}",
                                        position=position, number=number, nationality="País Imaginario",
                                        birth_date="2075-05-12", height="1.80 m", weight="75 kg",
                                        external_365_id=pid))
    players = {p["id"]: p for p in data["players"]}
    for sid, tournament in enumerate(("Clausura", "Apertura"), 1):
        label = f"{tournament} 2099"
        data["seasons"].append(dict(id=sid, name=label, year=2099, tournament_type=tournament))
        # Liga todos contra todos a una vuelta, algoritmo circular (9 jornadas).
        order = list(range(1, 11))
        raw: list[dict[str, Any]] = []
        for week in range(1, 10):
            for index in range(5):
                home, away = order[index], order[-index - 1]
                if week % 2 == 0:
                    home, away = away, home
                mid = (sid - 1) * 100 + len(raw) + 1
                status = "finished"
                if sid == 2 and week == 9 and index < 2:
                    status = "live" if index == 0 else "scheduled"
                hs: Any = (home + week) % 4
                aws: Any = (away + week) % 3
                if status == "scheduled":
                    hs, aws = None, None
                when = datetime(2099, 1 if sid == 1 else 7, 1, 18) + timedelta(days=week * 7 + index)
                if status != "finished":
                    when = REFERENCE + timedelta(days=index)
                row = dict(id=mid, season_id=sid, home_team_id=home, away_team_id=away,
                           stadium_id=home, week_number=week, status=status,
                           home_score=hs, away_score=aws, match_date=when,
                           external_event_id=str(mid), espn_event_id=str(mid), sofascore_event_id=mid,
                           referee="Árbitra Imaginaria Sol", stage_name="Regular", round_name=f"Fecha {week}")
                raw.append(row)
            order = [order[0], order[-1], *order[1:-1]]
        standings = compute_standings_from_matches([
            {**m, "home_team": CLUBS[m["home_team_id"] - 1], "away_team": CLUBS[m["away_team_id"] - 1]}
            for m in raw if m["status"] == "finished"
        ])
        for rank in standings:
            rank = dict(rank)
            team_name = rank.pop("team_name")
            data["standings"].append(dict(id=len(data["standings"]) + 1, season_id=sid,
                                          team_id=CLUBS.index(team_name) + 1, **rank))
        # Llaves ficticias ilustrativas: cuartos, semifinal y final, ida/vuelta.
        for phase, home, away in (("Cuartos de Final", 1, 8), ("Semifinal", 1, 4), ("Final", 1, 2)):
            for leg in range(2):
                h, a = (home, away) if leg == 0 else (away, home)
                mid = (sid - 1) * 100 + len(raw) + 1
                raw.append(dict(id=mid, season_id=sid, home_team_id=h, away_team_id=a,
                                stadium_id=h, week_number=10 + len(raw) // 2, status="finished",
                                home_score=2 if leg == 0 else 0, away_score=1,
                                match_date=datetime(2099, 5 if sid == 1 else 11, 1, 18) + timedelta(days=len(raw)),
                                external_event_id=str(mid), espn_event_id=str(mid), sofascore_event_id=mid,
                                referee="Árbitra Imaginaria Sol", stage_name="Liguilla", round_name=phase))
        data["matches"].extend(raw)
        for match in raw:
            if match["status"] == "scheduled":
                continue
            mid = match["id"]
            for is_home, tid, goals in ((1, match["home_team_id"], match["home_score"]),
                                         (0, match["away_team_id"], match["away_score"])):
                name = CLUBS[tid - 1]
                data["match_stats"].append(dict(id=len(data["match_stats"]) + 1, team_id=tid, team_name=name,
                    event_id=str(mid), season=label, possession=55.0 if is_home else 45.0,
                    shots=8 + goals, shots_on_target=3 + goals, corners=4, fouls=9, yellow_cards=1,
                    red_cards=0, offsides=1, saves=2, passes=300, total_passes=350,
                    tackles=10, interceptions=8, blocked_shots=2, crosses=7, long_balls=20))
                for goal in range(goals):
                    pid = (tid - 1) * 12 + 9 + goal % 3
                    data["match_events"].append(dict(id=len(data["match_events"]) + 1, match_id=mid,
                        sofascore_event_id=mid, event_type="goal", event_time=12 + goal * 11,
                        player_id=pid, player_name=players[pid]["name"], team_id=tid, team_name=name,
                        description="Gol ficticio", is_home=is_home))
                pid = (tid - 1) * 12 + 2
                data["match_events"].append(dict(id=len(data["match_events"]) + 1, match_id=mid,
                    sofascore_event_id=mid, event_type="yellow_card", event_time=40, player_id=pid,
                    player_name=players[pid]["name"], team_id=tid, team_name=name,
                    description="Tarjeta ficticia", is_home=is_home))
                for number in range(1, 13):
                    pid = (tid - 1) * 12 + number
                    p = players[pid]
                    scored = sum(e["event_type"] == "goal" and e["match_id"] == mid and e["player_id"] == pid
                                 for e in data["match_events"])
                    assists = goals if number == 8 else 0
                    data["match_lineups"].append(dict(id=len(data["match_lineups"]) + 1, match_id=mid,
                        sofascore_event_id=mid, player_id=pid, player_name=p["name"], team_id=tid, team_name=name,
                        position=p["position"], is_substitute=int(number == 12), jersey_number=number))
                    stats = {"Goles": scored, "Asistencias": assists, "Minutos jugados": 90 if number < 12 else 10,
                             "Goles esperados": round(scored * 0.7 + 0.1, 2), "Pases clave": 2}
                    data["player_match_stats"].append(dict(id=len(data["player_match_stats"]) + 1,
                        match_id=mid, player_id=pid, player_name=p["name"], team_id=tid, team_name=name,
                        season=label, starter=int(number < 12), minutes=stats["Minutos jugados"], goals=scored,
                        assists=assists, shots=scored + 1, xg=stats["Goles esperados"], xa=0.1,
                        key_passes=2, touches=40, passes_completed=24, passes_attempted=30,
                        interceptions=1, rating=round(6.5 + scored * 0.2, 1), stats=stats))
        for p in data["players"]:
            rows = [r for r in data["player_match_stats"] if r["season"] == label and r["player_id"] == p["id"]]
            total_goals, total_assists = sum(r["goals"] for r in rows), sum(r["assists"] for r in rows)
            data["player_stats"].append(dict(id=len(data["player_stats"]) + 1, player_id=p["id"],
                player_name=p["name"], team_id=p["team_id"], team_name=CLUBS[p["team_id"] - 1], season=label,
                goals=total_goals, assists=total_assists, yellow_cards=sum(r["player_id"] == p["id"] and
                r["event_type"] == "yellow_card" and r["match_id"] in {m["id"] for m in raw} for r in data["match_events"]),
                red_cards=0, matches_played=len(rows)))
            if total_goals:
                data["top_scorers"].append(dict(id=len(data["top_scorers"]) + 1, player=p["name"],
                    team=CLUBS[p["team_id"] - 1], goals=total_goals, assists=total_assists,
                    matches=len(rows), penalties=0, season=label, updated_at=REFERENCE))
    data["news"] = [dict(id=1, title="Los Faros preparan un encuentro imaginario", link="data:text/plain;charset=utf-8,Noticia%20ficticia%20original%20de%20los%20Faros",
        description="Relato original del escenario ficticio; no es una noticia deportiva real.",
        source="Sintético propio", published_at=REFERENCE, created_at=REFERENCE)]
    m = next(m for m in data["matches"] if m["status"] == "scheduled")
    data["match_odds"] = [dict(id=1, season="Apertura 2099", home_team=CLUBS[m["home_team_id"] - 1],
        away_team=CLUBS[m["away_team_id"] - 1], match_date=m["match_date"], source="synthetic",
        odds_local=2.1, odds_empate=3.2, odds_visita=3.4, ou_linea=2.5,
        odds_over=1.9, odds_under=1.9, captured_at=REFERENCE, extra={"synthetic": True})]
    return data
