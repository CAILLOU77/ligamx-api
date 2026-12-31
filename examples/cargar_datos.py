"""Carga datos ficticios en una base SQLite local, sin usar internet.

Uso, desde la raíz del repositorio y después de `python scripts/migrate.py`:
    python examples/cargar_datos.py

Equipos, estadios y marcadores son inventados. El script solo acepta SQLite y
se detiene si la base ya tiene otros equipos, para no mezclarse con datos reales.
"""
import sys
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from dotenv import load_dotenv  # noqa: E402

load_dotenv(ROOT / ".env")

from app import models  # noqa: E402
from app.database import SessionLocal, engine  # noqa: E402

EQUIPOS = {
    101: ("Club Ejemplo Norte", "NOR", "Ciudad Norte"),
    102: ("Deportivo Ficticio Sur", "SUR", "Ciudad Sur"),
    103: ("Atlético Muestra", "MUE", "Ciudad Centro"),
}

# id, temporada, jornada, local, visitante, fecha UTC, goles, estado
PARTIDOS = [
    (1001, 1, 1, 101, 102, datetime(2025, 7, 20, 1, 0), (2, 1), "finished"),
    (1002, 2, 1, 101, 103, datetime(2026, 1, 11, 1, 0), (0, 0), "finished"),
    (1003, 2, 2, 102, 101, datetime(2026, 1, 18, 3, 0), (1, 3), "finished"),
    # Pendiente: la fuente puede enviar 0-0 antes de jugarse. Manda el estado.
    (1004, 2, 3, 103, 102, datetime(2026, 1, 25, 1, 0), (0, 0), "scheduled"),
]

# temporada, posición, equipo, ganados, empatados, perdidos, goles a favor y en contra
TABLA = [
    (1, 1, 101, 1, 0, 0, 2, 1),
    (1, 2, 102, 0, 0, 1, 1, 2),
    (2, 1, 101, 1, 1, 0, 3, 1),
    (2, 2, 103, 0, 1, 0, 0, 0),
    (2, 3, 102, 0, 0, 1, 1, 3),
]


def cargar() -> str:
    from app.providers.config import synthetic_mode
    if synthetic_mode():
        from app.providers.storage import load_synthetic
        with SessionLocal() as db:
            result = load_synthetic(db)
        return f"Escenario sintético propio: {result['teams']} clubes, 2 temporadas, {result['matches']} partidos."
    # Fixture mínimo de CONSUMO.md: se mantiene por compatibilidad con sus
    # ejemplos JSON probados. No es el modo sintético integral de la API.
    return _cargar_minimo_documentacion()


def _cargar_minimo_documentacion() -> str:
    if engine.dialect.name != "sqlite":
        raise SystemExit("Los datos de ejemplo solo se cargan en SQLite. Revisa DATABASE_URL.")
    with SessionLocal() as db:
        existentes = {equipo.id: equipo.name for equipo in db.query(models.Team)}
        if existentes == {id_: datos[0] for id_, datos in EQUIPOS.items()}:
            return "Los datos de ejemplo ya estaban cargados."
        if existentes:
            raise SystemExit("La base ya tiene otros equipos. Usa una base SQLite nueva.")

        db.add_all([
            models.Season(id=1, name="Apertura 2025", year=2025, tournament_type="Apertura"),
            models.Season(id=2, name="Clausura 2026", year=2026, tournament_type="Clausura"),
        ])
        for id_, (nombre, corto, ciudad) in EQUIPOS.items():
            db.add(models.Stadium(id=id_, name=f"Estadio {corto}", city=ciudad, capacity=10000))
            db.add(models.Team(id=id_, name=nombre, short_name=corto, city=ciudad, stadium_id=id_))
        db.flush()
        for id_, temporada, jornada, local, visitante, fecha, goles, estado in PARTIDOS:
            db.add(models.Match(
                id=id_, season_id=temporada, week_number=jornada, home_team_id=local,
                away_team_id=visitante, stadium_id=local, match_date=fecha,
                home_score=goles[0], away_score=goles[1], status=estado,
            ))
        for temporada, posicion, equipo, g, e, p, gf, gc in TABLA:
            db.add(models.Standing(
                season_id=temporada, team_id=equipo, position=posicion, played=g + e + p,
                won=g, drawn=e, lost=p, goals_for=gf, goals_against=gc,
                goal_difference=gf - gc, points=3 * g + e,
            ))
        db.commit()
    return "Datos de ejemplo cargados: 3 equipos, 2 temporadas y 4 partidos."


if __name__ == "__main__":
    print(cargar())
