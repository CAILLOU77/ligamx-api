#!/usr/bin/env python3
"""Demuestra que el contraste SQL detecta dos errores; solo altera copias temporales."""

import ast
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
RELATIVO = Path("app/services/sync_service.py")
PRUEBA = "tests/test_tabla_sql_independiente.py"


def main():
    original = (RAIZ / RELATIVO).read_text()
    funcion = next(
        nodo for nodo in ast.parse(original).body
        if isinstance(nodo, ast.FunctionDef) and nodo.name == "compute_standings_from_matches"
    )
    lineas = original.splitlines(keepends=True)
    cuerpo = "".join(lineas[funcion.lineno - 1:funcion.end_lineno])
    mutaciones = {
        "contar_pendiente_como_0_0": (
            '        if m.get("status") != "finished":\n            continue\n'
            '        hs, as_ = m.get("home_score"), m.get("away_score")',
            '        hs, as_ = m.get("home_score") or 0, m.get("away_score") or 0',
        ),
        "perder_empate_0_0": (
            "if hs is None or as_ is None or not h or not a:",
            "if not hs or not as_ or not h or not a:",
        ),
    }
    for nombre, (antes, despues) in mutaciones.items():
        assert cuerpo.count(antes) == 1, f"No se reconoce la función para {nombre}"
        with tempfile.TemporaryDirectory(prefix="liga-mutacion-") as directorio:
            copia = Path(directorio)
            shutil.copytree(RAIZ / "app", copia / "app", ignore=shutil.ignore_patterns("__pycache__"))
            shutil.copytree(RAIZ / "docs/etapa-3", copia / "docs/etapa-3")
            (copia / "tests").mkdir()
            for ruta in ("tests/conftest.py", PRUEBA, "pyproject.toml"):
                shutil.copy2(RAIZ / ruta, copia / ruta)
            modificado = "".join(lineas[:funcion.lineno - 1]) + cuerpo.replace(antes, despues) + "".join(lineas[funcion.end_lineno:])
            (copia / RELATIVO).write_text(modificado)
            entorno = {
                **os.environ, "RUN_SCHEDULER": "false", "LIGAMX_DATA_MODE": "providers",
                "DATABASE_URL": f"sqlite:///{copia / 'temporal.sqlite'}",
                "PYTHONPATH": str(copia),
            }
            resultado = subprocess.run(
                [sys.executable, "-m", "pytest", PRUEBA, "-o", "addopts=", "-q", "--tb=short"], cwd=copia,
                env=entorno, capture_output=True, text=True, timeout=120,
            )
            print(f"\n=== {nombre}; pytest exit={resultado.returncode} ===", flush=True)
            print(resultado.stdout, flush=True)
            # Un error de colección/importación no demuestra la fuerza del oráculo.
            if resultado.returncode != 1 or "2 failed" not in resultado.stdout or "discrepa del SQL independiente" not in resultado.stdout:
                print(resultado.stderr, file=sys.stderr)
                return 1
    print("Correcto: ambas mutaciones fueron rechazadas; el checkout original no se modificó.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
