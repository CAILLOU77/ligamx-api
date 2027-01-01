"""Cliente de ejemplo independiente: solo lee una API sintética en loopback.

No importa app ni necesita dependencias. Puede copiarse fuera del repositorio.
Uso: python consultar_sintetico.py --base-url http://127.0.0.1:8000
"""
from __future__ import annotations

import argparse
import json
import sys
from urllib.error import HTTPError, URLError
from urllib.parse import urlsplit
from urllib.request import HTTPRedirectHandler, ProxyHandler, Request, build_opener


class SinRedirecciones(HTTPRedirectHandler):
    """No seguir una respuesta local hacia otro servidor."""

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def consultar(base_url: str) -> dict:
    base_url = base_url.rstrip("/")
    url = urlsplit(base_url)
    if (
        url.scheme != "http" or url.hostname != "127.0.0.1"
        or url.username is not None or url.password is not None
        or url.path or url.query or url.fragment
    ):
        raise ValueError("Usa http://127.0.0.1:PUERTO, sin credenciales, ruta ni parámetros.")
    # No heredar un proxy del entorno para estas consultas locales.
    opener = build_opener(ProxyHandler({}), SinRedirecciones())

    def leer(ruta: str):
        request = Request(base_url + ruta, headers={"Accept": "application/json"})
        with opener.open(request, timeout=5) as response:
            if response.headers.get("X-Data-Source") != "synthetic":
                raise ValueError(f"{ruta}: falta X-Data-Source: synthetic.")
            return json.load(response)

    health = leer("/health")
    if not isinstance(health, dict) or health.get("fictional") is not True or health.get("data_source") != "synthetic":
        raise ValueError("/health no identifica un escenario ficticio sintético.")
    teams = leer("/teams")
    if not isinstance(teams, list) or not teams:
        raise ValueError("/teams debe ser una lista no vacía, sin envoltorio.")
    if any(
        not isinstance(team, dict) or type(team.get("id")) is not int
        or not isinstance(team.get("name"), str) or not team["name"].strip()
        for team in teams
    ):
        raise ValueError("/teams: cada equipo necesita id entero y name no vacío.")
    return {
        "data_source": health["data_source"],
        "fictional": health["fictional"],
        "teams": len(teams),
        "first_team": {"id": teams[0]["id"], "name": teams[0]["name"]},
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base-url", default="http://127.0.0.1:8000")
    args = parser.parse_args()
    try:
        print(json.dumps(consultar(args.base_url), ensure_ascii=False, indent=2))
    except (ValueError, HTTPError, URLError, TimeoutError, OSError) as exc:
        print(f"Error: {exc}\nComprueba la URL local, el servidor y LIGAMX_DATA_MODE=synthetic.", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
