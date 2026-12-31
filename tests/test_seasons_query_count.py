"""Contrato y coste SQL del histórico: constante, no una consulta por torneo."""
from sqlalchemy import event
import pytest

from app import models
from app.database import engine


def test_seasons_agrupa_conteos_sin_n_mas_uno(client, seeded):
    for year in range(2010, 2020):
        seeded.add(models.Season(name=f"Apertura {year}", year=year, tournament_type="Apertura"))
    seeded.commit()
    queries = []

    def record(connection, cursor, statement, parameters, context, executemany):
        queries.append(statement)

    event.listen(engine, "before_cursor_execute", record)
    try:
        response = client.get("/seasons")
    finally:
        event.remove(engine, "before_cursor_execute", record)
    assert response.status_code == 200
    seasons = response.json()
    assert len(seasons) == 11
    assert seasons[0]["name"] == "Apertura 2026"
    assert seasons[0]["matches"] == 1
    assert seasons[0]["is_current"] is True
    assert all(item["matches"] == 0 and not item["is_current"] for item in seasons[1:])
    assert len(queries) == 3, queries


@pytest.mark.parametrize("endpoint", ["/matches?season=Apertura%202026", "/standings?season=Apertura%202026"])
def test_serializacion_carga_estadios_sin_consultas_extra(client, seeded, endpoint):
    queries = []

    def record(connection, cursor, statement, parameters, context, executemany):
        queries.append(statement)

    event.listen(engine, "before_cursor_execute", record)
    try:
        response = client.get(endpoint)
    finally:
        event.remove(engine, "before_cursor_execute", record)
    assert response.status_code == 200
    data = response.json()
    team = data[0]["home_team"] if endpoint.startswith("/matches") else data[0]["team"]
    assert team["stadium"]["name"] == "Estadio Test"
    assert len(queries) == 2, queries
