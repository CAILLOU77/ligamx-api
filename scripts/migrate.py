#!/usr/bin/env python
"""Migra bases vacías/versionadas; valida antes de sellar una base sin versión.

No infiere una revisión antigua ni repara columnas con create_all: ante drift
sin versión se detiene sin DDL. Restaurar el sello requiere revisión y backup.
"""
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from dotenv import load_dotenv  # noqa: E402

load_dotenv(ROOT / ".env")

from alembic import command  # noqa: E402
from alembic.autogenerate import compare_metadata  # noqa: E402
from alembic.config import Config  # noqa: E402
from alembic.migration import MigrationContext  # noqa: E402
from sqlalchemy import inspect, text  # noqa: E402

from app.database import engine, Base  # noqa: E402
from app import models  # noqa: F401, E402


def _is_stamped() -> bool:
    """True si existe alembic_version con al menos una revisión."""
    if "alembic_version" not in inspect(engine).get_table_names():
        return False
    with engine.connect() as conn:
        return conn.execute(text("SELECT version_num FROM alembic_version LIMIT 1")).first() is not None


def main() -> None:
    cfg = Config(str(ROOT / "alembic.ini"))
    cfg.set_main_option("script_location", str(ROOT / "alembic"))
    tables = set(inspect(engine).get_table_names()) - {"alembic_version"}
    stamped = _is_stamped()

    if stamped or not tables:
        state = "versionada" if stamped else "vacia"
        print(f"Migraciones: base {state} -> alembic upgrade head")
        command.upgrade(cfg, "head")
    else:
        # Autogenerate inspecciona sin ejecutar DDL. No imprimir el diff:
        # podría incluir defaults de la base ajenos al código.
        with engine.connect() as conn:
            context = MigrationContext.configure(conn, opts={"compare_type": True})
            differences = compare_metadata(context, Base.metadata)
        if differences:
            raise SystemExit(
                "Base sin version de Alembic y con esquema distinto al actual. "
                "No se modifico ni sello la base. Haz un backup y restaura la "
                "revision real con ayuda del historial de migraciones; no uses "
                "stamp head para ocultar columnas o restricciones faltantes."
            )
        print("Base sin version compatible con los modelos actuales -> stamp head")
        command.stamp(cfg, "head")
    print("Migraciones OK")


if __name__ == "__main__":
    main()
