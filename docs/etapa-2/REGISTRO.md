# Etapa 2 · Registro final

Licencia, documentación bilingüe y colaboración. Punto de partida: `main` en
`3b0cfdd89336fddf12668b60f8b5f85d4416f115`, 31 de diciembre de 2026, sin PR abiertos.

## Estado

| Bloque | Estado | Evidencia verificable | Pendiente o decisión |
|---|---|---|---|
| Derechos y licencia | **parcial** | [#27](https://github.com/CAILLOU77/ligamx-api/pull/27), [FUENTES.md](../FUENTES.md) | Elegir licencia, titular y año. Decidir sobre el PDF. Permisos de proveedores |
| Guías ES y EN | **verificado** | [#30](https://github.com/CAILLOU77/ligamx-api/pull/30), [README.md](../../README.md), [README.en.md](../../README.en.md) | — |
| Ejemplos de consumo | **verificado** | [#28](https://github.com/CAILLOU77/ligamx-api/pull/28), [CONSUMO.md](../CONSUMO.md), [`test_ejemplos.py`](../../tests/test_ejemplos.py) | — |
| Colaboración y seguridad | **parcial** | [#29](https://github.com/CAILLOU77/ligamx-api/pull/29) | Activar los reportes privados. Confirmar un contacto de conducta. Ver los formularios cuando estén en `main` |
| Instalación, enlaces y CI | **verificado** | [Checks del #30](https://github.com/CAILLOU77/ligamx-api/pull/30/checks), que corresponden a su último commit | — |

La etapa no se cierra hasta resolver los dos bloques parciales.

## Qué se ejecutó

| Comprobación | Sistema | Resultado |
|---|---|---|
| Recorrido del README desde un clon nuevo: migrar, cargar, arrancar, consultar y apagar | Debian 12, Python 3.12.16, FastAPI 0.170.9, SQLAlchemy 2.0.59, Node.js 22 | Correcto, con la red cortada después de instalar |
| El mismo recorrido en CI ([`guia.yml`](../../.github/workflows/guia.yml)) | Ubuntu, macOS 26 (ARM) y Windows Server 2025 | Correcto en los tres |
| Suite completa, Ruff y mypy | Debian 12 | 462 pruebas correctas y 33 omitidas por no tener PostgreSQL ni Redis; cobertura 81.44 % |
| PostgreSQL 15, Redis 7 e imagen de Docker | CI | Correcto. Un intento del #29 falló porque GitHub no pudo conectar con Docker Hub |
| Respuestas publicadas frente a la API | CI | Iguales |
| Catálogo frente a `/openapi.json` | CI | 109 rutas en ambos |
| Límite de peticiones | Debian 12 | 429 al superar 200 por minuto en una ruta, con `Retry-After` |
| Enlaces externos | — | Responden, salvo `ligamx.net` (sin respuesta) y los términos de SofaScore (403) |
| Vista en GitHub: guías, tablas, diagrama e imágenes | Chromium | Correcta |

## Qué solo se revisó

- Los términos de los proveedores, sin asesoría legal. Los de 365Scores, Scorebat y SofaScore no se pudieron leer.
- Las instrucciones de Render, comparadas con `render.yaml`. No se tocó el servicio.
- `recover.py`, `backfill.yml` y la sincronización real: se leyó su código, no se ejecutaron en esta etapa.
- En Windows no se probó el ejemplo de cURL, que necesita Bash.

## Contraste con la configuración

La documentación anterior no coincidía con el código en estos puntos, ya corregidos:

- La sincronización corre cada 2 horas, no cada 6.
- Render usa `$PORT` y la base está en Neon, no en Render.
- El límite es por IP y por ruta, no global.
- `demo` sí intenta conectar: 21 intentos a 5 proveedores con la red bloqueada.
- Faltaban 13 rutas en el catálogo.

El procedimiento de [instalación de la etapa 1](../etapa-1/instalacion.md) sigue vigente para PostgreSQL y Redis; sus evidencias no se modificaron.

## Defectos encontrados, sin corregir

Quedan fuera del alcance de esta etapa, que no cambia el comportamiento:

- `/openapi.json` enlaza como contacto `BRUCEWAYNE0180/ligamx-api-`, que devuelve 404 (`app/main.py`).
- La descripción de la API y de `pyproject.toml` dice «Apertura 2026» de forma fija.
- `demo` promete datos de prueba, pero contacta a proveedores.
- SofaScore usa un identificador fijo del Apertura 2026: no servirá para otros torneos aunque dejara de bloquear.
- `/season` y `/sync/status` entregan fechas UTC sin la `Z` que sí llevan los partidos.
- `scripts/recover.py` todavía explica que la base está en Render.

## Archivos

- **#27:** `docs/FUENTES.md`
- **#28:** `docs/CONSUMO.md`, `examples/`, `tests/test_ejemplos.py`, `.github/workflows/guia.yml`
- **#29:** `CONTRIBUTING.md`, `SECURITY.md`, `CODE_OF_CONDUCT.md`, `CHANGELOG.md`, `.github/ISSUE_TEMPLATE/`, `.github/PULL_REQUEST_TEMPLATE.md`
- **#30:** `README.md`, `README.en.md`, `CHANGELOG.md`, `docs/ENDPOINTS.md`, `docs/OPERACION.md`, `docs/ESTADO.md`, `docs/etapa-2/`, `tests/test_documentacion.py`

No se cambió `app/`, `alembic/`, `scripts/`, `render.yaml`, `Dockerfile` ni los workflows existentes. No se publicó ninguna versión.
