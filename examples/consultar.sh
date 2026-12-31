#!/usr/bin/env bash
# Consulta la API con cURL. Uso: bash examples/consultar.sh
# Cambia la dirección con BASE_URL=http://127.0.0.1:8001
set -euo pipefail

BASE_URL="${BASE_URL:-http://127.0.0.1:8000}"

# --fail hace que cURL termine con error si el estado HTTP es 400 o mayor.
equipos="$(curl --fail --silent --show-error "$BASE_URL/teams?limit=100")"
echo "GET /teams -> 200"

if [ "$equipos" = "[]" ]; then
  echo "La base está vacía. Ejecuta: python examples/cargar_datos.py" >&2
  exit 1
fi

# El id sale de la lista: no supongas que el 1 existe.
team_id="$(printf '%s' "$equipos" | python -c 'import json, sys; print(json.load(sys.stdin)[0]["id"])')"
curl --fail --silent --show-error "$BASE_URL/teams/$team_id"
echo

# Un id inexistente devuelve 404. Aquí no se usa --fail porque se espera el error.
estado="$(curl --silent --output /dev/null --write-out '%{http_code}' "$BASE_URL/teams/999999999")"
echo "GET /teams/999999999 -> $estado"
[ "$estado" = "404" ]
