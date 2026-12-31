# Etapa 1 — instalación limpia y migraciones

Base: `ff771136d7cc7021caa65239ccf89d84ac943019` (31/12/2026).
Este bloque no certifica producción ni el cierre del resto de la etapa.

## Lista de aceptación de la sección 5

- [x] Instalación limpia: copia limpia de los archivos del índice, sin `.env`
  ni entorno virtual previo; Python 3.12.16, entorno nuevo e instalación de
  `requirements-dev.txt`. Se copió `.env.example` y se configuraron solo
  servicios desechables. Las instrucciones completas están en README.
- [x] PostgreSQL vacío + Redis: PostgreSQL 15 y Redis 7 locales,
  `python scripts/migrate.py` dos veces hasta `d9e0f1a2b3c4`;
  `alembic check` sin operaciones pendientes. Readiness verificó ambos servicios.
- [x] Esquema anterior: migración desde `c8d9e0f1a2b3`, con equipo y partido
  fixture conservados; segunda migración sin error. También se prueba el
  rechazo sin escrituras de esquemas sin versión antiguos o parciales.
- [x] Smoke HTTP: dos arranques reales de Uvicorn en cada motor; `/health`,
  `/health/ready`, `/version`, `/openapi.json`, listas `/teams`, `/matches`,
  `/players`, `/standings` y sus alias `/v1`: HTTP 200 y forma JSON esperada.
  Una instalación vacía devuelve `[]`, no inventa datos.
  Los contratos con registros poblados ya se prueban en `tests/test_api.py`,
  `tests/test_endpoints.py` y `tests/test_migrations.py`; no se duplicaron.
- [x] Comandos y diagnóstico: requisitos, variables, migraciones, arranque,
  prueba sin servicios, contenedor y errores frecuentes en README.
  `instalacion.yml` reproduce PostgreSQL/Redis, arranque HTTP e imagen Docker
  en cada push/PR, sin secretos ni fuentes externas. El estado real del run
  se registra en el PR; añadir el workflow no equivale a afirmar CI verde.

## Evidencia Antes / Después

Mismo archivo nuevo de regresiones, con SQLite, sobre la base sin el fix:

```text
python -m pytest tests/test_installation.py \
  -k 'unversioned_old or partial_schema' --override-ini='addopts=-q --tb=short'
2 failed, 4 deselected
```

El caso antiguo devolvía éxito y estampaba `head` aunque faltaban columnas.
El caso parcial sin `teams` intentaba recrear `news` y lanzaba un error SQL,
en lugar de detenerse antes del DDL.

También se ejecutó el CMD Docker original sobre la imagen construida:

```text
alembic upgrade head '&&' uvicorn app.main:app --host 0.0.0.0 --port 8000
exit=2
alembic: error: unrecognized arguments: && uvicorn app.main:app ...
command -v curl
curl_no_instalado
```

Después:

```text
INSTALL_DATABASE_URL=<PostgreSQL local desechable> \
INSTALL_REDIS_URL=redis://localhost:6379/0 \
  python -m pytest tests/test_installation.py
13 passed, 1 warning
```

Son seis escenarios para cada motor más una prueba de lectura de `.env`
desde un directorio distinto al del clon. Se crean esquemas UUID desechables
en PostgreSQL; no se eliminan tablas de una base existente.

## Cierre técnico de este bloque (sección 7)

En el worker aislado, sobre este cambio:

| Comando / comprobación | Resultado |
| --- | --- |
| `ruff check .` | Correcto |
| `mypy app/` | Correcto, 41 archivos |
| `python -m pytest --cov=app --cov-branch --cov-report=term-missing --cov-report=xml` con los dos servicios | 266 passed, 1 warning; cobertura combinada 68% |
| Suite original (medición de partida de la etapa) | 253 passed; cobertura combinada 68% |
| Entorno virtual limpio + dependencias + pruebas de instalación | 13 passed |
| Construcción Docker desde contexto limpio versionado | Correcta |
| CMD Docker, healthcheck real y reinicio | `healthy`; HTTP 200 antes y después; servidor con PID 1 |
| `git diff --check` y revisión del diff | Correctos; sin `.env`, claves reales, datos privados ni artefactos locales |

La prueba Docker local usó red host por la configuración del daemon del worker;
CI usa el mapeo de puertos del README. PostgreSQL/Redis del worker son servicios
locales, no contenedores; los contenedores de esos servicios los verifica CI.
La ejecución limpia usó un índice exportado, no un segundo clon remoto.
Hay avisos de deprecación preexistentes de pytest-asyncio/Starlette.
La cobertura de la app no incluye subprocesos y no certifica por sí sola las
migraciones; estas tienen aserciones de datos y de versión independientes.

## Cambios observables y límites

- Docker ahora migra y luego arranca Uvicorn, en lugar de pasar `&&` como
  argumento a Alembic. Un fallo de migración impide arrancar. El healthcheck
  ya no necesita `curl`, ausente en `python:3.12-slim`.
- `migrate.py` carga `.env` del clon sin reemplazar variables exportadas.
  Funciona desde otra carpeta y conserva el tratamiento de bases versionadas.
- Una base sin versión solo se sella cuando la comparación de Alembic con los
  modelos no encuentra diferencias. Una base antigua/parcial se rechaza sin
  reparar, crear ni borrar tablas: hay que restaurar su revisión real con
  backup y revisión humana. Es un endurecimiento intencional frente al falso
  éxito anterior. Alembic autogenerate no certifica equivalencia completa de
  triggers, defaults u objetos que no compara.
- No se cambian rutas, parámetros, códigos HTTP ni esquemas de la API.
  No se cambian `app/main.py`, `render.yaml` ni el Start Command del servicio
  vivo. No se ejecutan sincronizaciones ni fuentes externas.
- No se prueba una base histórica real, un despliegue de Render ni el
  servicio de producción. No hay merge autorizado. El resto de los criterios
  de la etapa 1 se cierra en sus bloques e integración conjunta.
