"""Consulta la API con Python. Uso: python examples/consultar.py

Cambia la dirección con la variable BASE_URL.
"""
import os

import requests

BASE_URL = os.getenv("BASE_URL", "http://127.0.0.1:8000").rstrip("/")


def main() -> None:
    respuesta = requests.get(f"{BASE_URL}/teams", params={"limit": 100}, timeout=10)
    respuesta.raise_for_status()  # comprueba el estado antes de leer los datos
    equipos = respuesta.json()
    print(f"GET /teams -> {respuesta.status_code}, {len(equipos)} equipos")
    if not equipos:
        raise SystemExit("La base está vacía. Ejecuta: python examples/cargar_datos.py")

    # El id sale de la lista: no supongas que el 1 existe.
    team_id = equipos[0]["id"]
    detalle = requests.get(f"{BASE_URL}/teams/{team_id}", timeout=10)
    detalle.raise_for_status()
    print(f"GET /teams/{team_id} -> {detalle.status_code}, {detalle.json()['name']}")

    ausente = requests.get(f"{BASE_URL}/teams/999999999", timeout=10)
    if ausente.status_code != 404:
        raise SystemExit(f"Se esperaba 404 y llegó {ausente.status_code}")
    print(f"GET /teams/999999999 -> {ausente.status_code}, {ausente.json()['detail']}")


if __name__ == "__main__":
    main()
