# Driver PostgreSQL de la sincronización

## Problema y alcance

El diagnóstico recibido indica que las ejecuciones programadas fallaron desde
2026-08-04 16:07 UTC hasta la desactivación por inactividad del 2026-12-01.
La última ejecución indicada, `46604131505`, termina en migraciones con
`ModuleNotFoundError: No module named 'psycopg'`.

**Es una inferencia, no una observación del secreto:** `DATABASE_URL` podría
usar el esquema `postgresql+psycopg`, mientras que las dependencias instalan
`psycopg2-binary`. No se leyó ni modificó ningún secreto, ni se consultaron
servicios de producción para esta prueba.

## Cambio

`app/database.py` convierte únicamente los prefijos `postgres://`,
`postgresql://` y `postgresql+psycopg://` a `postgresql+psycopg2://`.
El resto de la cadena se conserva literalmente: usuario, contraseña codificada,
host, puerto, base de datos y parámetros de conexión, incluidos los repetidos.
No se imprime la URL ni se modifica la variable de entorno.

Se mantienen SQLite, el valor predeterminado, las URL ya explícitas de psycopg2,
`pool_pre_ping=True` y `pool_recycle=300`. Otros drivers explícitos no se reescriben.
No hay cambios de esquema ni dependencias nuevas.

## Ruta común verificada

Revisión estática de la base `ff771136d7cc7021caa65239ccf89d84ac943019`:

- `alembic/env.py` importa `SQLALCHEMY_DATABASE_URL` de `app.database`;
  escapa `%` para ConfigParser antes de construir su propio engine.
- `scripts/migrate.py`, `scripts/backfill.py`, `scripts/recover.py` y `sync.py`
  importan el engine o la sesión de `app.database`.
- `scripts/db_fingerprint.py` solo calcula una identidad no sensible mediante
  `app.db_identity`; no crea conexiones ni selecciona un driver.
- No se encontró otro constructor de conexiones en los scripts.

No se ejecutaron `sync.py`, recuperación ni backfill para evitar llamadas a
fuentes externas. No se habilitaron ni despacharon workflows operativos.

## Evidencia CLI: antes / después

Máquina aislada, Python 3.12 y PostgreSQL **15.20** local desechable. Se utilizó
la misma URL sintética en ambos casos, con esquema `postgresql+psycopg`,
contraseña con caracteres reservados codificados y `sslmode=require`.
La contraseña nunca se imprimió. `scripts/migrate.py` es idéntico al de la base.

**Antes**, archivo `app/database.py` de `ff77113`:

```text
$ python scripts/migrate.py
ModuleNotFoundError: No module named 'psycopg'
BASE_EXIT_CODE=1
```

**Después**, con la normalización:

```text
$ python scripts/migrate.py
🧬 Migraciones: base vacia -> alembic upgrade head
✅ Migraciones OK
HEAD_MIGRATE_1_EXIT_CODE=0
$ python scripts/migrate.py
🧬 Migraciones: base versionada -> alembic upgrade head
✅ Migraciones OK
HEAD_MIGRATE_2_EXIT_CODE=0
POSTGRES_VERSION=15.20 (Debian 15.20-0+deb12u1)
TLS_ACTIVE=True
ALEMBIC_REVISION=d9e0f1a2b3c4
$ python -m alembic check
No new upgrade operations detected.
ALEMBIC_CHECK_EXIT_CODE=0
```

Además de conservar `sslmode=require` en las pruebas unitarias, se verificó una
conexión TLS activa consultando `pg_stat_ssl` en la base local.

## Pruebas automatizadas

Las seis pruebas nuevas se cargaron también contra el archivo original:
**3 fallan y 3 pasan**; una falla por el driver ausente y dos por no tener aún
el prefijo explícito esperado. No significa que los esquemas antiguos no
conectaran antes: ya elegían psycopg2 implícitamente.

Resultados con el cambio:

```text
$ python -m pytest tests/test_database_urls.py
6 passed, 1 warning in 0.21s
$ python -m pytest --cov=app --cov-branch --cov-report=term-missing
259 passed, 1 warning in 33.26s
TOTAL: 68% (líneas y ramas)
app/database.py: 100% (18 sentencias y 6 ramas)
$ ruff check .
All checks passed!
$ mypy app/
Success: no issues found in 41 source files
```

Las pruebas comprueban las tres formas solicitadas, psycopg2 explícito,
contraseña reservada, parámetros TLS y repetidos, integridad literal de la URL,
selección real del módulo `psycopg2`, ausencia de salida y no mutación del
entorno. El módulo se carga aisladamente sin reemplazar el engine SQLite que
comparte el resto de la suite.

## Límites

La corrección elimina el fallo local de carga del driver; no demuestra que
producción vuelva a sincronizar ni que las fuentes externas estén disponibles.
La forma exacta del secreto sigue sin verificarse. No se modificaron producción,
los secretos, `sync.yml` ni `backfill.yml`; habilitar o ejecutar la sincronización
requiere una autorización independiente. No hay cambio visual: la evidencia
correspondiente es CLI, no capturas de pantalla.
