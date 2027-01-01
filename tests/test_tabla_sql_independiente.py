"""Contraste independiente: reconstrucción Python -> tabla persistida -> API / SQL."""

import json
import socket
from datetime import datetime
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, text
from sqlalchemy.orm import Session

from app import models
from app.database import Base, get_db
from app.main import app
from app.services import sync_service

EVIDENCIA = Path(__file__).parents[1] / "docs" / "etapa-3"
CAMPOS = ("played", "won", "drawn", "lost", "goals_for", "goals_against", "points")
ESPERADO = {
    101: dict(zip(CAMPOS, (2, 1, 1, 0, 2, 1, 4))),
    102: dict(zip(CAMPOS, (1, 0, 1, 0, 0, 0, 1))),
    103: dict(zip(CAMPOS, (1, 0, 0, 1, 1, 2, 0))),
}


@pytest.fixture
def liga_sql(tmp_path, monkeypatch):
    def sin_red(*args, **kwargs):
        raise AssertionError("Esta prueba no permite conexiones de red")

    monkeypatch.setattr(socket.socket, "connect", sin_red)
    monkeypatch.setattr(socket, "create_connection", sin_red)
    # Destino propio y explícito: no se usa DATABASE_URL ni la BD del fixture seeded.
    archivo = tmp_path / "liga_ficticia.sqlite"
    engine = create_engine(f"sqlite:///{archivo}", connect_args={"check_same_thread": False})
    assert engine.url.database == str(archivo)
    Base.metadata.create_all(engine)
    with Session(engine) as db:
        def sesion_local():
            yield db

        anterior = app.dependency_overrides.copy()
        app.dependency_overrides[get_db] = sesion_local
        try:
            with TestClient(app) as client:
                yield db, client
        finally:
            app.dependency_overrides.clear()
            app.dependency_overrides.update(anterior)
    engine.dispose()


def cargar(db):
    datos = json.loads((EVIDENCIA / "liga-tres-partidos.json").read_text())
    for partido in datos["matches"]:
        partido["match_date"] = datetime.fromisoformat(partido["match_date"])
    # Se prueba la reconstrucción real, NO se siembra la tabla con los esperados.
    tabla = sync_service.compute_standings_from_matches(datos["matches"])
    temporada, *_ = sync_service._write_season_data(
        db, stadiums=[], players=[], teams=datos["teams"], matches=datos["matches"],
        standings=tabla, tournament="Apertura", year=2030,
    )
    db.commit()
    ids = {equipo["name"]: equipo["id"] for equipo in datos["teams"]}
    return temporada.id, [{**fila, "team_id": ids[fila["team_name"]]} for fila in tabla]


def por_equipo(filas):
    return {fila["team_id"]: {campo: fila[campo] for campo in CAMPOS} for fila in filas}


@pytest.mark.parametrize("prefijo", ["", "/v1"])
def test_tabla_api_contra_sql_y_esperados(liga_sql, prefijo):
    db, client = liga_sql
    ids_anteriores = None
    for _ in range(2):
        temporada_id, reconstruccion = cargar(db)
        sql = [dict(fila) for fila in db.execute(
            text((EVIDENCIA / "tabla-independiente.sql").read_text()), {"season_id": temporada_id}
        ).mappings()]
        respuesta = client.get(f"{prefijo}/standings", params={"season": "Apertura 2030"})
        assert respuesta.status_code == 200
        independiente = por_equipo(sql)
        assert independiente == ESPERADO, "El oráculo SQL debe conservar el 0-0 y excluir el pendiente"
        assert por_equipo(reconstruccion) == independiente, "La reconstrucción/API discrepa del SQL independiente"
        filas_api = respuesta.json()
        assert len(filas_api) == len(sql) == 3
        api = por_equipo([{**fila, "team_id": fila["team"]["id"]} for fila in filas_api])
        assert api == independiente, "La reconstrucción/API discrepa del SQL independiente"
        assert api == ESPERADO
        assert sum(f["goals_for"] for f in api.values()) == 3
        assert sum(f["goals_against"] for f in api.values()) == 3
        assert sum(f["played"] for f in api.values()) == 4
        assert db.query(models.Match).count() == 3
        assert db.query(models.Standing).count() == 3
        ids = {m.espn_event_id: m.id for m in db.query(models.Match).all()}
        if ids_anteriores is not None:
            assert ids == ids_anteriores
        ids_anteriores = ids
