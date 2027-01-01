# Consumir la API

Ejemplos de lectura en cURL, Python y JavaScript. Se prueban en cada cambio con
[`tests/test_ejemplos.py`](../tests/test_ejemplos.py) contra una API local y datos ficticios.
El esquema completo y vigente está en `/docs` y `/openapi.json` de tu propia instancia.

## Preparar datos de ejemplo

Con el entorno virtual activo y desde la raíz del repositorio:

```bash
python scripts/migrate.py
python examples/cargar_datos.py
uvicorn app.main:app --host 127.0.0.1 --port 8000
```

`cargar_datos.py` inventa 3 equipos, 2 temporadas y 4 partidos. No usa internet, solo acepta
SQLite y se detiene si la base ya contiene otros equipos.

## Los tres ejemplos

En otra terminal, también con el entorno virtual activo:

```bash
bash examples/consultar.sh
python examples/consultar.py
node examples/consultar.mjs
```

Los tres hacen lo mismo: piden la lista de equipos, comprueban el estado HTTP, toman un `id` de
esa lista, piden el detalle y verifican que un `id` inexistente devuelve 404. JavaScript requiere
Node.js 18 o posterior. Para usar otra dirección define `BASE_URL`:

```bash
BASE_URL=http://127.0.0.1:8001 python examples/consultar.py
```

### `GET /teams`

Lista paginada. `limit` va de 1 a 100 (20 si no lo indicas) y `offset` empieza en 0.

<!-- respuesta: /teams?limit=1 -->
```json
[
  {
    "id": 101,
    "name": "Club Ejemplo Norte",
    "short_name": "NOR",
    "city": "Ciudad Norte",
    "colors": null,
    "founded": null,
    "logo_url": null,
    "stadium": {
      "id": 101,
      "name": "Estadio NOR",
      "city": "Ciudad Norte",
      "capacity": 10000,
      "latitude": null,
      "longitude": null,
      "maps_url": "https://www.google.com/maps/search/?api=1&query=Estadio+NOR+Ciudad+Norte"
    }
  }
]
```

### `GET /teams/{id}`

Usa un `id` obtenido de la lista. Los identificadores cambian entre instalaciones: el 1 puede ser
otro equipo o no existir. Con los datos de ejemplo, `GET /teams/101` devuelve 200 y el mismo objeto
de arriba. `GET /teams/999999999` devuelve **404**:

```json
{"detail": "No encontrado"}
```

## Consultar por temporada

`season` acepta la etiqueta exacta (`Clausura 2026`) o el año (`2026`, que elige el torneo más
reciente de ese año). Primero mira qué hay cargado:

<!-- respuesta: /seasons -->
```json
[
  {"id": 2, "name": "Clausura 2026", "year": 2026, "tournament": "Clausura", "matches": 3, "is_current": true},
  {"id": 1, "name": "Apertura 2025", "year": 2025, "tournament": "Apertura", "matches": 1, "is_current": false}
]
```

```bash
curl --fail --get http://127.0.0.1:8000/matches \
  --data-urlencode "season=Clausura 2026" --data-urlencode "status=scheduled"
```

| Consulta | Sin `season` |
|---|---|
| `/matches`, `/matches/upcoming`, `/matches/team/{id}` | Todas las temporadas |
| `/standings`, `/calendar`, `/top-scorers` | La temporada más reciente cargada |

Una temporada que no existe devuelve una lista vacía con HTTP 200 en `/matches`, no un 404.

## Leer bien los datos

**Partidos pendientes y marcadores 0-0.** Decide siempre por `status`, nunca por el marcador.
ESPN puede enviar 0-0 antes del partido y la API lo conserva:

| `status` | Significado | Marcador 0-0 |
|---|---|---|
| `scheduled` | No ha empezado | No es un resultado |
| `live` | En juego en la última lectura | Parcial |
| `finished` | Terminado | Empate real |

Los datos de ejemplo traen los dos casos: el partido 1002 terminó 0-0 y el 1004 está pendiente
con 0-0.

**Zona horaria.** `match_date` está en UTC y termina en `Z`: `2026-01-11T01:00:00Z` es el 10 de enero
a las 19:00 en Ciudad de México. `/season` y `/sync/status` también usan UTC, pero sus fechas llegan
sin la `Z`. Detalle: [cambio de temporada](etapa-1/temporada.md).

**Fecha del dato.** `/sync/status` indica la última sincronización correcta en
`last_successful_sync.finished_at`, su antigüedad y si se considera vieja (`freshness.is_stale`,
más de 6 horas si no cambias `DATA_STALE_AFTER_HOURS`). Con los datos de ejemplo no hubo ninguna
sincronización, así que aparece como vieja.

**Jornadas.** ESPN no publica el número de jornada: `week_number` se deduce de las fechas y de
los equipos. Distingue jornadas dobles completas, pero es aproximado con partidos aplazados o
calendarios incompletos. Los límites de cada proveedor están en
[fuentes externas](etapa-1/fuentes-externas.md).

## Datos guardados y datos en vivo

- **Guardados:** equipos, partidos, tabla, goleo, plantillas y estadísticas se leen de la base. Funcionan
  sin internet y son tan recientes como la última sincronización.
- **Históricos:** son los mismos datos guardados, filtrados con `season`. Solo hay torneos que esa
  instancia haya cargado.
- **En vivo:** `/matches/live`, `/matches/today`, `/live/stream`, `/365scores/*`, `/extras/*`,
  `/sofascore/*`, `/teams/{id}/season-stats` y `/matches/{id}/` seguido de `live`, `stats`, `lineups`,
  `events`, `cards` o `sofascore` consultan a un proveedor externo. Necesitan internet y pueden fallar si el proveedor bloquea la petición.

```mermaid
flowchart LR
  ESPN --> S[Sincronización]
  O["365Scores, TheSportsDB,<br/>noticias (opcionales)"] -.-> S
  S --> DB[("Base de datos<br/>SQLite o PostgreSQL")]
  DB --> API[API FastAPI]
  API --> C[Tu aplicación]
  P["Proveedores en vivo<br/>(opcional)"] -.-> K["Caché: memoria<br/>o Redis (opcional)"]
  K -.-> API
```

Las líneas punteadas son opcionales. Sin Redis, la caché vive en la memoria de cada proceso y se
pierde al reiniciar. La API responde con los datos guardados aunque la sincronización no esté activa.

## Límites y errores

El límite por defecto es de **200 peticiones por minuto por IP y por ruta**. Las cabeceras
`X-RateLimit-Limit`, `X-RateLimit-Remaining` y `X-RateLimit-Reset` indican cuánto queda. Se cambia
con `RATE_LIMIT_DEFAULT` y `RATE_LIMIT_ENABLED`.

| Estado | Causa | Qué hacer |
|---|---|---|
| 404 | El recurso no existe | Toma el `id` de la lista |
| 422 | Parámetro inválido o ausente, por ejemplo `limit=500` | Lee `detail`: indica el campo |
| 429 | Superaste el límite | Espera los segundos de la cabecera `Retry-After` |
| 503 en `/health/ready` | La base no responde | Revisa `DATABASE_URL` |

El 429 usa la clave `error`; los demás errores usan `detail`.

## Operaciones que requieren clave

Las escrituras (`POST /sync`, `/sync/backfill`, `/sync/player-identity`, `/players/{id}/link-365` y
`/odds`) exigen la cabecera `X-API-Key` con el valor de `SYNC_API_KEY` y admiten 10 peticiones por
minuto. Ningún ejemplo de esta página las necesita. No incluyas esa clave en una página web ni en una app.
