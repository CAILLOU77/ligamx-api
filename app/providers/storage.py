"""Carga no destructiva en una BD SQLite dedicada, con marca y verificación."""
from sqlalchemy import inspect, text

from app import models  # noqa: F401
from app.database import Base
from app.providers.dataset import build_dataset, DATASET_VERSION

MARKER = "_ligamx_synthetic"


def _assert_owned(db, data):
    inspector = inspect(db.get_bind())
    tables = inspector.get_table_names()
    populated = [name for name in tables if name not in {MARKER, "alembic_version"}
                 and db.execute(text(f'SELECT 1 FROM "{name.replace(chr(34), chr(34)*2)}" LIMIT 1')).first()]
    if not populated:
        return False
    if MARKER not in tables or db.execute(text(f"SELECT version FROM {MARKER}")).scalar() != DATASET_VERSION:
        raise ValueError("BD con datos no sintéticos: use un archivo SQLite NUEVO; no se ha escrito nada")
    mapped = {m.local_table.name: m.class_ for m in Base.registry.mappers}
    unexpected = set(populated) - set(data) - {"sync_logs"}
    if unexpected:
        raise ValueError(f"Tablas ajenas al dataset: {sorted(unexpected)}")
    for name in [*data, "sync_logs"]:
        if name not in tables:
            raise ValueError(f"Falta la tabla {name}; use una BD nueva")
        if name == "sync_logs":
            if any(row.source not in {"synthetic", "backfill:synthetic"} for row in db.query(mapped[name])):
                raise ValueError("La BD contiene registros de una fuente no sintética")
            continue
        if name not in data:
            raise ValueError(f"Tabla ajena al dataset: {name}; use una BD nueva")
        if name == "match_odds":
            clubs = {t["name"] for t in data["teams"]}
            for row in db.query(mapped[name]).all():
                if row.home_team not in clubs or row.away_team not in clubs or row.source not in {"synthetic", "backfill:synthetic"}:
                    raise ValueError("La BD contiene momios no sintéticos")
            continue
        expected = {row["id"]: row for row in data[name]}
        rows = db.query(mapped[name]).all()
        if {row.id for row in rows} != set(expected):
            raise ValueError(f"La tabla {name} no corresponde al dataset; no se modifica")
        for row in rows:
            for column in mapped[name].__table__.columns:
                field = column.name
                if name == "players" and field == "external_365_id":
                    if row.external_365_id in {p["id"] for p in data["players"]}:
                        continue  # Un enlace manual solo puede apuntar a otro id ficticio.
                if getattr(row, field) != expected[row.id].get(field):
                    raise ValueError(f"La tabla {name} contiene datos modificados o ajenos; no se modifica")
    return True


def load_synthetic(db) -> dict:
    """Idempotente: jamás borra, sobrescribe ni adopta una BD poblada sin marca."""
    if db.get_bind().dialect.name != "sqlite":
        raise ValueError("El modo synthetic solo admite SQLite local")
    data = build_dataset()
    if not _assert_owned(db, data):
        Base.metadata.create_all(bind=db.get_bind())
        mapped = {m.local_table.name: m.class_ for m in Base.registry.mappers}
        try:
            for table in Base.metadata.sorted_tables:
                if table.name in data:
                    db.bulk_insert_mappings(mapped[table.name], data[table.name])
            db.execute(text(f"CREATE TABLE IF NOT EXISTS {MARKER} (version TEXT NOT NULL)"))
            db.execute(text(f"DELETE FROM {MARKER}"))
            db.execute(text(f"INSERT INTO {MARKER} (version) VALUES (:version)"), {"version": DATASET_VERSION})
            db.commit()
        except Exception:
            db.rollback()
            raise
    return {"stadiums": len(data["stadiums"]), "teams": len(data["teams"]),
            "players": len(data["players"]), "matches": len(data["matches"]),
            "season": data["seasons"][-1]["name"], "data_status": "current", "stale_sources": []}


def verify_synthetic_write(db):
    """Revalidar la procedencia antes de CADA endpoint que pueda escribir."""
    from app.providers.config import synthetic_mode
    if synthetic_mode():
        from fastapi import HTTPException
        try:
            load_synthetic(db)
        except ValueError as exc:
            raise HTTPException(status_code=409, detail=str(exc)) from exc
