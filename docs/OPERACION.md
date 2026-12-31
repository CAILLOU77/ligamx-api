# Operación

Para quien mantiene una instancia: PostgreSQL, Redis, Docker, sincronización y despliegue. Si solo quieres probar la API,
sigue el [README](../README.md). Los comandos son para Bash.

## PostgreSQL y Redis locales

Requiere Docker. Los puertos quedan disponibles solo en tu equipo y las claves son desechables:

```bash
docker run -d --name ligamx-postgres -p 127.0.0.1:5432:5432 \
  -e POSTGRES_USER=ligamx -e POSTGRES_PASSWORD=ligamx-local \
  -e POSTGRES_DB=ligamx postgres:15
docker run -d --name ligamx-redis -p 127.0.0.1:6379:6379 redis:7-alpine
until docker exec ligamx-postgres pg_isready -U ligamx -d ligamx; do sleep 1; done
docker exec ligamx-redis redis-cli ping
```

En `.env` cambia solo estas dos líneas:

```dotenv
DATABASE_URL=postgresql://ligamx:ligamx-local@localhost:5432/ligamx
REDIS_URL=redis://localhost:6379/0
```

```bash
python scripts/migrate.py
uvicorn app.main:app --host 127.0.0.1 --port 8000
curl --fail http://127.0.0.1:8000/health/ready
```

`checks.database` y `checks.redis` deben decir `ok`. Las listas estarán vacías hasta sincronizar: los datos de ejemplo solo se
cargan en SQLite. Para parar los servicios: `docker stop ligamx-postgres ligamx-redis`. PostgreSQL 15 y Redis 7 son las versiones que
comprueba el CI; evidencia en [instalación](etapa-1/instalacion.md).

## Variables de entorno

La API y `migrate.py` leen `.env`; una variable ya exportada tiene prioridad.

| Variable | Descripción | Por defecto |
|---|---|---|
| `DATABASE_URL` | SQLite o PostgreSQL. Acepta `postgres://` | `sqlite:///./ligamx.db` |
| `REDIS_URL` | Caché compartida entre procesos | Caché en memoria |
| `SYNC_API_KEY` | Clave de las escrituras. Sin ella responden 503 | — |
| `RUN_SCHEDULER` | `true` sincroniza cada 6 horas desde la API | `false` |
| `CORS_ORIGINS` | Sitios web autorizados, separados por comas | `*` |
| `RATE_LIMIT_ENABLED` | Activa los límites | `true` |
| `RATE_LIMIT_DEFAULT` | Límite por IP y ruta | `200/minute` |
| `RATE_LIMIT_SYNC` | Límite de cada escritura | `10/minute` |
| `DATA_STALE_AFTER_HOURS` | Horas para considerar viejos los datos | `6` |
| `EXPECTED_SEASON_YEAR`, `EXPECTED_TOURNAMENT` | Fuerzan el torneo que debe aceptar la sincronización | Se deducen de las fechas |
| `LOG_LEVEL` | Detalle de los registros | `INFO` |

## Sincronizar datos reales

Consulta proveedores externos y escribe en `DATABASE_URL`. Comprueba antes a qué base apunta y lee
[fuentes y derechos](FUENTES.md).

```bash
python sync.py
```

También puedes usar la API en marcha:

```bash
curl -X POST "http://127.0.0.1:8000/sync?source=espn" -H "X-API-Key: $SYNC_API_KEY"
```

`source` acepta `espn` (recomendada), `365scores` y `demo`. `demo` carga cuatro equipos de muestra, pero **también intenta conectar con
los proveedores opcionales**.

En producción, [`sync.yml`](../.github/workflows/sync.yml) sincroniza **cada 2 horas** desde GitHub Actions con el código de `main` y
el secreto `DATABASE_URL`. GitHub puede desactivar un workflow programado si el repositorio pasa mucho tiempo sin actividad: vigila
`/sync/status`. `backfill.yml` carga torneos anteriores a mano.

Si falla una fuente crítica, la sincronización se detiene sin modificar los partidos ni la tabla. Si falla una opcional, se conservan
los datos previos y su nombre aparece en `last_sync.detail`. `last_sync.status` puede ser `success`, `partial` o `error`.
En PostgreSQL se rechaza una segunda sincronización simultánea; SQLite no tiene esa protección.
Detalle: [sincronización](etapa-1/sincronizacion.md) y [fuentes externas](etapa-1/fuentes-externas.md).

## Migraciones

```bash
python scripts/migrate.py
alembic revision --autogenerate -m "describe el cambio"
```

Alembic no lee `.env`: exporta `DATABASE_URL` antes del segundo comando.

- Base vacía: crea el esquema completo.
- Base con versión: aplica solo lo pendiente. Repetirlo es seguro.
- Base con tablas pero sin versión: solo continúa si el esquema coincide. Si no, se detiene sin cambiar nada. Haz una copia de
  seguridad, identifica la revisión con `alembic history` y no ejecutes `stamp head` a ciegas.

## Render y la base de datos

Son dos servicios distintos:

- **Render** aloja la API. La configuración vigente es [`render.yaml`](../render.yaml), que ejecuta
  `python scripts/migrate.py && uvicorn app.main:app --host 0.0.0.0 --port $PORT`. No fijes el puerto a mano.
- **Neon** aloja la base PostgreSQL. `render.yaml` no crea ni enlaza una base.

En el panel de Render define `SYNC_API_KEY` y `DATABASE_URL`. Esta última debe ser la misma que el secreto de GitHub Actions; si no, la
sincronización escribe en una base y la API lee otra. Para comprobarlo sin mostrar claves, compara `database.fingerprint` de
`/sync/status` con el paso «Show DB target + fingerprint» del workflow.

El 31 de diciembre de 2026 Render no publicó los cambios al llegar a `main`: hizo falta «Manual Deploy» en su panel.

### Recuperar o cambiar la base

Con una base PostgreSQL nueva y vacía, sin importar el proveedor:

```bash
export DATABASE_URL="postgresql://usuario:clave@host/base"
python scripts/recover.py
```

Verifica la conexión, migra y sincroniza el torneo vigente. No restaura torneos anteriores: para eso necesitas una copia de
seguridad o `backfill.yml`. Actualiza después `DATABASE_URL` en Render y en GitHub.

## Contenedor de la API

```bash
git archive HEAD | docker build -t ligamx-api -
docker run --rm --name ligamx-api -p 127.0.0.1:8000:8000 \
  -e RUN_SCHEDULER=false -e REDIS_URL= \
  -e DATABASE_URL=sqlite:////app/data/ligamx.db \
  -e SYNC_API_KEY=solo-local ligamx-api
```

`git archive` evita copiar `.env` a la imagen. El contenedor migra antes de arrancar y se detiene si la migración falla. Sin un
volumen, los datos se pierden al borrarlo.

## Chequeo rápido

```bash
python scripts/healthcheck.py http://127.0.0.1:8000
python scripts/healthcheck.py --max-age-hours 12
```

Sin una dirección consulta la instancia pública. Termina con error si falla un chequeo crítico.

## Qué revisar al arrancar un torneo

Varios endpoints dependen de **partidos ya jugados**, así que en pretemporada
salen vacíos/en cero y **se llenan solos** conforme se disputan partidos y el
sync captura las estadísticas de 365Scores. Tras la Jornada 1, verifica que se
poblaron:

| Endpoint | Qué debería aparecer tras la J1 |
|---|---|
| `GET /players/leaderboard?metric=goals` | Goleadores, asistencias, rating, xG… |
| `GET /players/discipline` | Tarjetas acumuladas + riesgo de suspensión |
| `GET /players/identity-map` | `coverage_pct` > 0 (cruce ESPN↔365 poblado) |
| `GET /matches/{id}/players-to-watch` | Jugadores destacados por partido |
| `GET /matches/{id}/player-stats` | Stats por jugador del partido (xG, rating…) |
| `GET /standings` · `/power-ranking` | Puntos y posiciones reales (ya no en cero) |
| `GET /liguilla/results` | Se llena al llegar la fase final (fin del torneo) |

Después ejecuta el [chequeo rápido](#chequeo-rápido).

## Resolver errores

| Síntoma | Qué revisar |
|---|---|
| Conexión rechazada | `docker ps`, `pg_isready`, y que las direcciones apunten a tu equipo |
| Puerto o nombre ocupado | Usa otro puerto y actualiza `.env`. Para reanudar: `docker start ligamx-postgres ligamx-redis` |
| Se usa otra base | `unset DATABASE_URL REDIS_URL` antes de leer `.env` |
| Listas vacías | Es normal en una base nueva. Carga el ejemplo o sincroniza |
| 503 al sincronizar | Falta `SYNC_API_KEY` en el servidor |

## Caché

Las rutas que consultan proveedores guardan la respuesta entre 15 segundos y 24 horas. Las que leen la base no se cachean.
Mediciones: [caché](etapa-1/cache.md).

## Estructura del proyecto

```
app/
├── main.py            # App FastAPI + routers + scheduler opcional
├── database.py        # Engine SQLAlchemy (Postgres/SQLite)
├── models.py          # Modelos ORM
├── schemas.py         # Esquemas Pydantic (respuestas)
├── dependencies.py    # API key + helpers
├── routers/           # Endpoints por dominio
├── scrapers/          # Un scraper por fuente (patrón BaseScraper + factory)
└── services/
    └── sync_service.py  # Orquestación del sync (FETCH → WRITE → ENRICH)
alembic/                 # Migraciones de base de datos
└── versions/            # Scripts de migración generados
```

El **sync** es seguro por diseño: primero descarga todo a memoria (FETCH); si una
fuente crítica falla, **aborta sin tocar la BD**. La escritura ocurre en una sola
transacción (WRITE) y el enriquecimiento (stats, assets, noticias) corre aislado
(ENRICH), de modo que un fallo ahí no invalida el resto.

### Qué se guarda en la base de datos

Equipos, estadios, jugadores, temporada, jornadas, partidos, tabla de posiciones,
goleadores, estadísticas por equipo y por jugador, noticias y, por cada partido
jugado, su **línea de tiempo completa** (goles, **tarjetas amarillas y rojas**,
cambios) y sus **alineaciones** (titulares y suplentes con posición y dorsal).
El marcador en vivo se consulta en el momento a la fuente (con caché corto).
