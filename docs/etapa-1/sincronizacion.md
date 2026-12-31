# Etapa 1 — Integridad de sincronización

Alcance: sección 3 y verificaciones aplicables de la sección 7.
Base inspeccionada: `ff771136d7cc7021caa65239ccf89d84ac943019` (2026-12-31).
No se ejecutaron sincronizaciones reales, workflows de producción ni cambios en Neon.

## Contrato de atomicidad

La unidad atómica es **el lote principal de una temporada**, no todo `run_sync`:
estadios, equipos, jugadores, temporada, partidos y sustitución de tabla/agregados
que hace `_write_season_data` se confirman juntos. Un fallo después de modificar
partidos pero antes de insertar la tabla revierte todo el lote, incluso las filas
compartidas y la temporada recién creada.

Esto ya estaba implementado mediante `commit`/`rollback` en la base. Las nuevas
pruebas lo demuestran sobre PostgreSQL tanto para sync como para backfill.
ENRICH conserva sus unidades de trabajo independientes: una fuente opcional
que falla no deshace el lote principal confirmado. No se promete atomicidad de
toda la ejecución ni de todos los proveedores externos.

## Exclusión entre procesos y poolers

`run_sync` y `run_backfill` comparten un advisory lock **transaccional** PostgreSQL.
Una transacción en una conexión separada permanece abierta desde antes de FETCH
hasta terminar ENRICH. Los commits y rollbacks de la sesión deportiva no liberan
ese lock. No se usan locks de sesión: no son fiables detrás de un pooler en modo
transaccional. Los puntos de entrada HTTP, scheduler, CLI y Actions llaman estas
funciones; el grupo de concurrencia de Actions deja de ser la única protección.

La adquisición es no bloqueante. Un segundo sync/backfill falla antes de obtener
datos o escribir datos deportivos y puede reintentarse después. Las pruebas usan
dos sesiones/conexiones reales y pausan una fuente, también después de varios
commits del sync activo. Verifican el rechazo, liberación y reintento sin duplicar
partidos ni la primera temporada.

Límites operativos:

- Se necesitan **dos conexiones disponibles** por ejecución activa: guard y datos.
  El pool por defecto de SQLAlchemy permite esto; un pool personalizado de tamaño
  uno no cumple la precondición.
- El lock solo protege a escritores que pasan por estas funciones. No es una
  restricción para SQL manual ni para otros endpoints de escritura.
- SQLite mantiene su comportamiento anterior: esta garantía de exclusión es para
  PostgreSQL.
- Se probó PostgreSQL 15 local y se añade CI con ese servidor. No se conectó a
  Neon/PgBouncer real. Deben revisarse los timeouts del pooler/proveedor para la
  transacción guard antes de desplegar; si el proveedor termina esa conexión,
  desaparece el lock.

## Identidad e idempotencia

- El mismo lote conserva `Match.id`, `espn_event_id`, el identificador legado
  y las referencias de eventos. No duplica temporada, equipos ni jugadores.
- Por ESPN se actualizan marcador, estado, jornada y fecha in-place.
- Las fechas se normalizan a UTC naive antes de comparar y guardar.
- Sin id ESPN, un aplazamiento reutiliza la combinación inequívoca de
  temporada, equipos orientados, jornada, fase y ronda, aunque cambie la fecha.
  Los índices internos también se actualizan dentro del mismo lote.
- Dos candidatos posibles, o un id ESPN nuevo para un partido ya identificado en
  la misma fecha, abortan el lote; no se elige una fila arbitrariamente.
- Mismos equipos y jornada pero otro id ESPN **en otra fecha** es otro partido
  (p. ej. Liguilla): se guarda aparte y el partido anterior no cambia.
- Un partido aplazado que conserva su torneo anterior no suma en la tabla ni en
  los agregados del torneo nuevo.
- El backfill calcula la tabla general solo con la fase regular. ESPN no informa
  la fase; se deduce del formato a una vuelta (un solo cruce por pareja).
- En sync vivo, un ESPN id ya registrado conserva su temporada aunque la nueva
  fecha caiga en otro torneo. Un **backfill explícito** sí puede corregir la
  asignación, sin cambiar el id del partido.
- Los futuros 0-0 con estado `scheduled` siguen sin ser finalizados ni sumar tabla.
  Los filtros HTTP por Apertura 2026 y Clausura 2027 consultan filas separadas.

**Límite de identidad:** sin id oficial y sin una jornada/fase/ronda fiable que
permanezca estable no se puede distinguir siempre un aplazamiento de otro partido
entre los mismos equipos. No se inventa un id de proveedor. Los casos ambiguos
detectables se rechazan; una corrección simultánea de todos los discriminadores
puede requerir conciliación explícita. No se certifica ese caso sin identidad.

## Restricciones y migraciones

La restricción única de `matches.espn_event_id` **ya existía**
(`d9e0f1a2b3c4`). La integración verifica el índice único real, rechazo de un id
duplicado y admisión de varios `NULL`. No se añade ninguna migración.

`seasons.name` sigue teniendo un índice **no único**. La exclusión de sync/backfill
impide dos creaciones concurrentes por estos caminos, pero no limpia duplicados
preexistentes ni protege escrituras ajenas. Una futura restricción única necesita
primero inventario de duplicados, política de conciliación de sus referencias y
migración segura; añadirla a ciegas podría fallar en producción. Queda pendiente,
deliberadamente, no aprobado ni ejecutado.

## Registro y caché

Los wrappers aceptan los campos opcionales que entrega el bloque de fuentes:

- `data_status="stale"` produce `SyncLog.status="partial"`.
- Fuentes opcionales desactualizadas con `data_status="current"` siguen produciendo
  `success`, pero `detail` enumera los nombres de fuente saneados.
- Resultados antiguos/backfill sin esos campos conservan `success`/`ok`.
- `/sync/status` sigue calculando frescura solo desde el último `success`; un
  `partial` no rejuvenece artificialmente la última sincronización válida.
  Se comprueba también el comportamiento de `scripts/healthcheck.py` sin red.
- Se invalida la caché tras una ejecución confirmada, también parcial, nunca tras
  rollback/error. Un fallo de caché no convierte el sync confirmado en error.

Este PR **consume**, pero no añade por sí mismo, los dos campos nuevos del bloque
de fuentes. No cambia `app/cache.py`.

## Reproducción sin producción

Instalar las dependencias de desarrollo y `pytest-cov`. Crear un PostgreSQL
**desechable**, nunca usar `DATABASE_URL` de producción como URL de pruebas:

```bash
docker run --rm -d --name ligamx-sync-test \
  -e POSTGRES_USER=sync_test -e POSTGRES_PASSWORD=sync_test \
  -e POSTGRES_DB=sync_test -p 127.0.0.1:55432:5432 postgres:15
# Esperar a que pg_isready indique que el servidor está listo.
export TEST_POSTGRES_URL=postgresql://sync_test:sync_test@localhost:55432/sync_test
python -m pytest tests/test_sync_integrity_postgres.py tests/test_sync_logging_integrity.py
python -m pytest --cov=app --cov-branch --cov-report=term-missing --cov-report=xml
ruff check .
mypy app/
docker stop ligamx-sync-test
```

La fixture crea un esquema de nombre aleatorio, aplica Alembic hasta head **dos
veces**, vacía únicamente las tablas de ese esquema entre pruebas y elimina el
esquema al terminar. `tests/conftest.py` sigue apuntando la suite ordinaria a
SQLite; el engine PostgreSQL es independiente. Sin `TEST_POSTGRES_URL` las 23
pruebas de integración se omiten explícitamente, no se presentan como aprobadas.
Solo se sustituyen fuentes externas; sesiones, SQL, commits y rollbacks son reales.
El fallo intermedio se inyecta en el evento de ejecución SQL, sin sustituir la BD.

## Evidencia base/head (2026-12-31)

Mismo comando de regresión y mismos archivos de pruebas, copiadas a un worktree
del commit base para la comparación:

```text
python -m pytest tests/test_sync_integrity_postgres.py tests/test_sync_logging_integrity.py \
  -o addopts='' -q --tb=short

BASE ff771136d7cc7021caa65239ccf89d84ac943019:
18 failed, 18 passed, 1 warning in 2.23s
HEAD (esta rama; suite completa que incluye esas 36 pruebas):
289 passed, 1 warning in 33.63s
```

La base falla por aplazamientos sin id, fechas con offset, doble fixture dentro
del lote, identidad ambigua, traslado de temporada en vivo, sustitución de id
ESPN, solapamientos antes/después del commit, invalidación de caché y registro
`partial`/fuentes. Rollback, backfill explícito y la restricción única ya estaban
implementados y ahora tienen evidencia PostgreSQL.

Gates locales:

| Comprobación | Resultado |
| --- | --- |
| `ruff check .` | Sin errores |
| `mypy app/` | 41 archivos sin errores |
| Suite con PostgreSQL y cobertura de líneas/ramas | 289 aprobadas |
| Cobertura combinada global | 72% (3593/5018 líneas+ramas cubiertas) |
| Líneas globales / ramas globales | 75.41% / 56.74% |
| `sync_service.py` combinada | 69% (líneas 72.37%, ramas 59.91%) |
| `scripts/migrate.py` en PostgreSQL vacío y repetido | Ambas ejecuciones correctas |
| `alembic check` PostgreSQL | Sin nuevas operaciones |
| `git diff --check` | Sin errores |

La referencia del coordinador tenía 253 pruebas y 68% combinado: no se reduce
esa cobertura, pero **no se alcanza ni se certifica el 90% del módulo crítico**
con este bloque aislado. La política global y los tests de otras rutas del módulo
pertenecen al PR de cobertura/fuentes. La advertencia observada de Starlette/httpx
ya procede de las dependencias y no hace fallar la suite.

`.github/workflows/postgres.yml` reproduce las 36 regresiones con PostgreSQL 15,
guarda el log y el XML y no contiene secretos ni ejecuta `sync.py`.

## Cambios que un cliente puede observar

1. Solapamientos de sync/backfill se rechazan en vez de intentar escribir a la vez.
   Se conserva el manejo de errores existente: `RuntimeError` resulta en HTTP 500
   en los routers actuales, no se añade ni se promete un 409. La CLI sale con error.
2. Conflictos de identidad ahora abortan el lote. En backfill, `ValueError` usa el
   422 ya existente; en `/sync` sigue el manejo 500 existente.
3. Aplazamientos identificables conservan su id; los timestamps aware se guardan
   normalizados a UTC y no duplican filas por diferencias de offset.
4. Un partido ESPN histórico aplazado conserva su torneo en sync vivo. El campo
   `season`/conteo del resultado sigue refiriéndose al torneo detectado, por lo que
   puede no contar ese partido histórico actualizado. Backfill explícito mantiene
   la capacidad de corregirlo.
5. Lecturas cacheadas se invalidan después de sync/backfill confirmado.
6. Cuando se integre el productor de los campos de fuentes, puede verse el nuevo
   estado de log `partial` y `detail` con fuentes desactualizadas. La forma de los
   endpoints y los resultados antiguos no cambia.

No hay interfaz gráfica que capturar: la prueba Antes/Después es la ejecución
base/head. No se declara la etapa 1 completa; Neon real, datos reales, conciliación
histórica sin id, unicidad futura de temporadas y la integración de los seis PR
quedan fuera de esta certificación aislada.

## Corridas de más de 5 minutos (31-12-2026)

La [segunda corrida de producción](https://github.com/CAILLOU77/ligamx-api/actions/runs/53035282512)
guardó los datos, pero terminó en error a los 390 s con `SSL connection has been
closed unexpectedly`: la conexión del lock pasó todo ese tiempo sin actividad. La
causa inferida es el límite de 5 minutos de Neon para transacciones inactivas.

Ahora un latido cada 60 s mantiene viva esa conexión. Si aun así se pierde, el
sync ya confirmado no se marca como fallido; queda un aviso en el log y, desde ese
momento, solo la concurrencia de GitHub Actions evita que se solape otra corrida.
Las pruebas reproducen el corte en PostgreSQL con un límite de 1 s.
