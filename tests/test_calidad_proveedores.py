"""Contratos vigentes con JSON original: nunca se consulta un proveedor real."""
from copy import deepcopy
from datetime import datetime
import json
from pathlib import Path
import socket

import pytest

from app import models
from app.scrapers.espn_requests_scraper import ESPNRequestsScraper
from app.scrapers.scores365_scraper import Scores365Scraper
from app.scrapers.source_http import InvalidSourceData
from app.services import sync_service as ss


@pytest.fixture(autouse=True)
def sin_red(monkeypatch):
    """Estas pruebas solo usan SQLite; ni siquiera permiten sockets locales."""
    def prohibido(*args, **kwargs):
        pytest.fail("La matriz de proveedores no permite conexiones de red")
    monkeypatch.setattr("requests.sessions.Session.request", prohibido)
    monkeypatch.setattr(socket.socket, "connect", prohibido)
    monkeypatch.setattr(socket, "create_connection", prohibido)
    monkeypatch.setattr("time.sleep", lambda _: None)


@pytest.fixture
def muestras():
    return json.loads((Path(__file__).parent / "fixtures" / "proveedores_ficticios.json").read_text(encoding="utf-8"))


def espn_simulado(monkeypatch, muestras):
    scraper = ESPNRequestsScraper()
    scraper._teams = deepcopy(muestras["equipos"])
    # Los mismos dos ids aparecen en seis meses: también comprueba deduplicación.
    monkeypatch.setattr(scraper, "_get_json", lambda *a, **k: deepcopy(muestras["espn_partidos"]))
    return scraper


def scores_simulado(monkeypatch, muestras):
    scraper = Scores365Scraper()
    rutas = {"games/fixtures/": "365_calendario", "games/results/": "365_resultados", "game/": "365_detalle"}
    monkeypatch.setattr(scraper, "_get_json", lambda ruta, *a, **k: deepcopy(muestras[rutas[ruta]]))
    # El enriquecimiento resuelve el puerto, no una segunda implementación.
    monkeypatch.setattr("app.providers.Scores365Scraper", lambda: scraper)
    return scraper


def escribir(db, muestras, partidos):
    ss._write_season_data(
        db, stadiums=[], teams=muestras["equipos"], players=[], matches=partidos,
        standings=ss.compute_standings_from_matches(partidos), tournament="Apertura", year=2026,
    )
    db.commit()


@pytest.mark.parametrize("proveedor", ["espn", "365scores"])
def test_cero_cero_finalizado_y_pendiente_sin_marcador(monkeypatch, muestras, proveedor):
    scraper = espn_simulado(monkeypatch, muestras) if proveedor == "espn" else scores_simulado(monkeypatch, muestras)
    partidos = scraper.get_matches(2026, "Apertura") if proveedor == "espn" else scraper.get_matches()
    assert len(partidos) == 2
    finalizado = next(p for p in partidos if p["status"] == "finished")
    pendiente = next(p for p in partidos if p["status"] == "scheduled")
    assert (finalizado["home_score"], finalizado["away_score"]) == (0, 0)
    assert finalizado["match_date"] == datetime(2026, 8, 3)
    assert pendiente["home_score"] is pendiente["away_score"] is None
    tabla = ss.compute_standings_from_matches(partidos)
    assert {r["team_name"]: (r["played"], r["drawn"], r["points"], r["goals_for"], r["goals_against"])
            for r in tabla} == {"Nube": (1, 1, 1, 0, 0), "Rio": (1, 1, 1, 0, 0)}


@pytest.mark.parametrize("valor", [None, "", "desconocido", "ausente"])
@pytest.mark.parametrize("terminado", [False, True])
def test_espn_marcador_desconocido_no_se_inventa(monkeypatch, muestras, valor, terminado):
    evento = muestras["espn_partidos"]["events"][0]
    evento["status"]["type"] = {"completed": terminado, "state": "post" if terminado else "pre"}
    local = evento["competitions"][0]["competitors"][0]
    if valor == "ausente":
        del local["score"]
    else:
        local["score"] = valor
    scraper = espn_simulado(monkeypatch, muestras)
    if terminado:
        with pytest.raises(InvalidSourceData, match="resultado"):
            scraper.get_matches(2026, "Apertura")
    else:
        assert scraper.get_matches(2026, "Apertura")[0]["home_score"] is None


@pytest.mark.parametrize("campo", ["id", "date", "competitions", "status", "equipo"])
def test_espn_lote_invalido_se_rechaza_completo(monkeypatch, muestras, campo):
    evento = muestras["espn_partidos"]["events"][1]
    if campo == "equipo":
        evento["competitions"][0]["competitors"][0]["team"]["displayName"] = ""
    else:
        evento.pop(campo)
    with pytest.raises(InvalidSourceData):
        espn_simulado(monkeypatch, muestras).get_matches(2026, "Apertura")


@pytest.mark.parametrize("valor,esperado", [(0, 0), ("0", 0), (None, None), ("ausente", None), ("N/D", None), ("12.5", 12.5)])
def test_espn_estadistica_cero_nula_ausente_y_no_numerica(monkeypatch, valor, esperado):
    estadisticas = [] if valor == "ausente" else [{"name": "totalShots", "displayValue": valor}]
    scraper = ESPNRequestsScraper()
    monkeypatch.setattr(scraper, "_get_json", lambda *a, **k: {
        "boxscore": {"teams": [{"team": {"displayName": "Nube"}, "statistics": estadisticas}]},
    })
    fila, = scraper.get_match_stats("FICT-ESP-01")
    assert fila["shots"] == esperado
    assert fila["possession"] is None


@pytest.mark.parametrize("campo", ["id", "startTime", "statusGroup", "equipo", "marcador"])
def test_365_partido_incompleto_no_se_convierte_en_resultado(monkeypatch, muestras, campo):
    juego = muestras["365_calendario"]["games"][0]
    if campo == "equipo":
        juego["homeCompetitor"]["name"] = ""
    elif campo == "marcador":
        juego["homeCompetitor"]["score"] = None
    else:
        juego.pop(campo)
    with pytest.raises(InvalidSourceData):
        scores_simulado(monkeypatch, muestras).get_matches()


@pytest.mark.parametrize("valor,esperado", [(0, 0), (None, 5), ("ausente", 5)])
def test_365_cero_reemplaza_pero_nulo_y_ausente_conservan_snapshot(db, monkeypatch, muestras, valor, esperado):
    escribir(db, muestras, espn_simulado(monkeypatch, muestras).get_matches(2026, "Apertura"))
    partido = db.query(models.Match).filter_by(espn_event_id="FICT-ESP-01").one()
    db.add(models.PlayerMatchStat(match_id=partido.id, player_id=501, team_id=101,
                                player_name="Participante Nube", season="Apertura 2026", minutes=80, goals=5))
    db.commit()
    estadisticas = muestras["365_detalle"]["game"]["homeCompetitor"]["lineups"]["members"][0]["stats"]
    if valor == "ausente":
        estadisticas.pop()
    else:
        estadisticas[-1]["value"] = valor
    scraper = scores_simulado(monkeypatch, muestras)
    normalizado = scraper.get_match_player_stats(9001)
    valores = normalizado["teams"][0]["players"][0]["stats_by_type"]
    assert (27 in valores) is (valor != "ausente")
    if valor != "ausente":
        assert valores[27] == valor
    for _ in range(2):
        assert ss._sync_365_match_details(db, "Apertura 2026", partido.season_id)
        fila = db.query(models.PlayerMatchStat).filter_by(player_id=501).one()
        assert (fila.goals, fila.minutes, fila.team_id) == (esperado, 90, 101)
        assert db.query(models.PlayerMatchStat).count() == 2
        db.expunge(fila)


@pytest.mark.parametrize("correccion", ["fecha", "jornada"])
def test_identidad_espn_sobrevive_correccion_y_repeticion(db, monkeypatch, muestras, correccion):
    partidos = espn_simulado(monkeypatch, muestras).get_matches(2026, "Apertura")
    partidos[0]["week"] = 1
    escribir(db, muestras, partidos)
    original = db.query(models.Match).filter_by(espn_event_id="FICT-ESP-01").one()
    identidad = original.id
    db.add(models.MatchEvent(match_id=identidad, event_type="yellow_card", player_name="Participante Nube"))
    db.commit()
    corregido = deepcopy(partidos[0])
    if correccion == "fecha":
        corregido["match_date"] = datetime(2026, 8, 5)
    else:
        corregido["week"] = 2
    for _ in range(2):
        escribir(db, muestras, [corregido, partidos[1]])
        actualizado = db.query(models.Match).filter_by(espn_event_id="FICT-ESP-01").one()
        assert actualizado.id == identidad
        assert actualizado.external_event_id == "FICT-ESP-01"
        assert (actualizado.match_date, actualizado.week_number) == (corregido["match_date"], corregido["week"])
        assert db.query(models.Match).count() == 2
        assert db.query(models.MatchEvent).one().match_id == identidad
        assert {(f.played, f.drawn, f.points) for f in db.query(models.Standing)} == {(1, 1, 1)}


@pytest.mark.parametrize("estado_espn", ["finished", "scheduled"])
def test_estado_primario_no_lo_sobrescribe_enriquecimiento_365(db, monkeypatch, muestras, estado_espn):
    partidos = espn_simulado(monkeypatch, muestras).get_matches(2026, "Apertura")
    partidos[0]["status"] = estado_espn
    if estado_espn == "scheduled":
        partidos[0]["home_score"] = partidos[0]["away_score"] = None
    escribir(db, muestras, partidos)
    original = db.query(models.Match).filter_by(espn_event_id="FICT-ESP-01").one()
    esperado = (original.id, original.status, original.home_score, original.away_score)
    juego = muestras["365_calendario"]["games"][0]
    juego["statusGroup"] = 1 if estado_espn == "finished" else 4
    scores_simulado(monkeypatch, muestras)
    for _ in range(2):
        ss._sync_365_match_details(db, "Apertura 2026", original.season_id)
        db.expire_all()
        actual = db.query(models.Match).filter_by(espn_event_id="FICT-ESP-01").one()
        assert (actual.id, actual.status, actual.home_score, actual.away_score) == esperado
        assert db.query(models.Match).count() == 2


def test_365_filtra_temporadas_con_los_mismos_clubes(monkeypatch, muestras):
    scraper = scores_simulado(monkeypatch, muestras)
    vigente = scraper.get_matches()
    anterior = scraper.get_matches(season_id=700)
    assert {p["event_id"] for p in vigente} == {9001, 9002}
    assert {p["season_num"] for p in vigente} == {701}
    assert [(p["event_id"], p["home_score"], p["away_score"], p["season_num"]) for p in anterior] == [(8001, 4, 1, 700)]


@pytest.mark.parametrize("estado_calendario", [1, 3])
def test_365_resultado_final_supera_calendario_no_finalizado(monkeypatch, muestras, estado_calendario):
    # El final válido tiene prioridad, sin mover la identidad en la lista.
    calendario = muestras["365_calendario"]["games"][0]
    calendario["statusGroup"] = estado_calendario
    calendario["homeCompetitor"].pop("score")
    calendario["awayCompetitor"].pop("score")
    partidos = scores_simulado(monkeypatch, muestras).get_matches()
    mismo_id, = [p for p in partidos if p["event_id"] == 9001]
    assert (mismo_id["status"], mismo_id["home_score"], mismo_id["away_score"]) == ("finished", 0, 0)
    assert mismo_id["match_date"] == datetime(2026, 8, 3)
    assert [p["event_id"] for p in partidos] == [9001, 9002]


def test_365_final_no_retrocede_por_resultado_pendiente(monkeypatch, muestras):
    resultado = muestras["365_resultados"]["games"][0]
    resultado["statusGroup"] = 1
    resultado["homeCompetitor"].pop("score")
    resultado["awayCompetitor"].pop("score")
    partidos = scores_simulado(monkeypatch, muestras).get_matches()
    assert (partidos[0]["status"], partidos[0]["home_score"], partidos[0]["away_score"]) == ("finished", 0, 0)
    assert [p["event_id"] for p in partidos] == [9001, 9002]


def test_365_entre_dos_finales_conserva_el_primero(monkeypatch, muestras):
    muestras["365_resultados"]["games"][0]["homeCompetitor"]["score"] = 2
    partidos = scores_simulado(monkeypatch, muestras).get_matches()
    assert (partidos[0]["status"], partidos[0]["home_score"], partidos[0]["away_score"]) == ("finished", 0, 0)


def test_365_final_de_otro_torneo_no_suplanta_calendario(monkeypatch, muestras):
    muestras["365_calendario"]["games"][0]["statusGroup"] = 1
    muestras["365_resultados"]["games"][0]["seasonNum"] = 700
    partidos = scores_simulado(monkeypatch, muestras).get_matches()
    assert (partidos[0]["event_id"], partidos[0]["status"], partidos[0]["season_num"]) == (9001, "scheduled", 701)
    assert [p["event_id"] for p in partidos] == [9001, 9002]


@pytest.mark.parametrize("dato_invalido", ["marcador", "fecha", "equipo", "otro_cruce"])
def test_365_final_invalido_conserva_pendiente_sin_perder_el_lote(monkeypatch, muestras, dato_invalido):
    muestras["365_calendario"]["games"][0]["statusGroup"] = 1
    resultado = muestras["365_resultados"]["games"][0]
    if dato_invalido == "marcador":
        resultado["homeCompetitor"]["score"] = None
    elif dato_invalido == "fecha":
        resultado["startTime"] = "fecha inválida"
    elif dato_invalido == "equipo":
        resultado["homeCompetitor"]["name"] = ""
    else:
        resultado["homeCompetitor"]["name"] = "Club Inventado"
    otro = deepcopy(resultado)
    otro.update(id=9003, startTime="2026-08-04T00:00:00+00:00")
    otro["homeCompetitor"].update(name="Club Inventado", score=3)
    muestras["365_resultados"]["games"].append(otro)
    partidos = {p["event_id"]: p for p in scores_simulado(monkeypatch, muestras).get_matches()}
    assert partidos[9001]["status"] == "scheduled"
    assert partidos[9001]["home_team"] != "Club Inventado"
    assert (partidos[9003]["status"], partidos[9003]["home_score"]) == ("finished", 3)


def test_365_final_recuperado_habilita_detalle_sin_modificar_espn(db, monkeypatch, muestras):
    escribir(db, muestras, espn_simulado(monkeypatch, muestras).get_matches(2026, "Apertura"))
    partido = db.query(models.Match).filter_by(espn_event_id="FICT-ESP-01").one()
    original = (partido.id, partido.status, partido.home_score, partido.away_score)
    muestras["365_calendario"]["games"][0]["statusGroup"] = 1
    scores_simulado(monkeypatch, muestras)
    assert db.query(models.PlayerMatchStat).count() == 0
    for _ in range(2):
        assert ss._sync_365_match_details(db, "Apertura 2026", partido.season_id)
        assert db.query(models.PlayerMatchStat).count() == 2
        db.expire_all()
        actual = db.query(models.Match).filter_by(espn_event_id="FICT-ESP-01").one()
        assert (actual.id, actual.status, actual.home_score, actual.away_score) == original


def test_espn_alineacion_conserva_identidad_y_separa_suplentes(monkeypatch):
    scraper = ESPNRequestsScraper()
    muestra = {"rosters": [{
        "team": {"displayName": "Nube"}, "homeAway": "home", "formation": "4-4-2",
        "roster": [
            {"athlete": {"id": "501", "displayName": "Participante Nube"}, "starter": True,
             "jersey": "0", "position": {"abbreviation": "FW"}},
            {"athlete": {"id": "503", "displayName": "Reserva Nube"}, "starter": False,
             "jersey": None, "position": {"name": "Reserva"}, "subbedIn": True},
        ],
    }]}
    monkeypatch.setattr(scraper, "_get_json", lambda *a, **k: deepcopy(muestra))
    equipo, = scraper.get_match_lineups("FICT-ESP-01", strict=True)["teams"]
    titular, = equipo["starters"]
    suplente, = equipo["substitutes"]
    assert (titular["player_id"], titular["jersey"], titular["position"]) == (501, 0, "FW")
    assert (suplente["player_id"], suplente["jersey"], suplente["position"], suplente["subbed_in"]) == (503, None, "Reserva", True)


@pytest.mark.parametrize("tipo,categoria", [
    ("Yellow Card", "yellow_card"), ("Red Card", "red_card"), ("Card", "card"),
    ("Substitution", "substitution"), ("Goal", "goal"), ("Pausa ficticia", "other"),
])
def test_espn_eventos_no_confunden_tarjeta_cambio_y_gol(monkeypatch, tipo, categoria):
    scraper = ESPNRequestsScraper()
    muestra = {"keyEvents": [{
        "type": {"text": tipo}, "clock": {"displayValue": "45+2"}, "period": {"number": 1},
        "team": {"displayName": "Nube"}, "participants": [{"athlete": {"displayName": "Participante Nube"}}],
    }]}
    monkeypatch.setattr(scraper, "_get_json", lambda *a, **k: deepcopy(muestra))
    evento, = scraper.get_match_events("FICT-ESP-01", strict=True)
    assert (evento["category"], evento["minute"], evento["period"], evento["player"]) == (categoria, "45+2", 1, "Participante Nube")
