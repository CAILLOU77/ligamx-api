# Etapa 1 · Caché, Redis y rendimiento

## Resumen

- Redis inaccesible al arrancar ya no queda desactivado para siempre. Se conecta
  al primer uso y, tras un error, vuelve a intentarlo después de cinco segundos.
- La degradación conserva resultados en memoria y evita repetir la fuente en
  cada petición. Se mantienen TTL desde la respuesta y bypass con TTL ≤ 0.
- Evidencia PostgreSQL: `/matches` y `/standings` pasan de 20 a 2 consultas por
  respuesta; `/seasons`, de 22 a 3 con veinte torneos. No cambia el JSON público.
- Los datos deportivos del benchmark son **completamente sintéticos**. Estas
  cifras no son latencias de producción ni una medición de ESPN/365Scores.

## Problema y solución

Base: `ff771136d7cc7021caa65239ccf89d84ac943019`.
Código medido: `36efc1f81875f39e8c0c3abecd2b54c27e804853`.

Antes, un fallo de Redis durante la importación eliminaba el cliente y cualquier
posibilidad de recuperación. Un fallo posterior ejecutaba la fuente en cada
petición, pese a que el módulo prometía fallback. Además, la caché en memoria
entregaba objetos compartidos que los routers podían modificar y una descarga
en curso podía volver a guardar datos después de `clear_cache()`.

Ahora:

1. El cliente se crea sin `ping` al importar, con timeout de conexión/lectura de
   200 ms y sin reintentos internos de redis-py. Un error abre un circuito local
   durante cinco segundos; después la siguiente petición prueba Redis.
2. Se conserva copia de los resultados descargados, con reloj monotónico y TTL
   contado desde la respuesta. Redis sano sigue siendo autoritativo: un miss
   compartido no lee una copia local potencialmente antigua.
3. Las respuestas de memoria son copias profundas; los valores expirados se
   purgan al escribir. Una generación por proceso evita repoblar la caché con
   una descarga anterior a una invalidación local.
4. Las claves conservan función, argumentos y filtros ordenados; añaden el día
   local, coherente con los endpoints existentes que usan `datetime.now()`.
   Así, un valor implícito de «hoy»/año no cruza medianoche ni año. Los filtros
   explícitos de temporada, jornada, estado e identidad siguen separados.
5. Solo se optimizan los N+1 medidos: carga anticipada del estadio de los equipos
   al serializar `/matches` y `/standings`, y conteo agrupado en `/seasons`.
   No se modifica el orden, filtros, paginación, esquema, rutas ni códigos HTTP.

Los mensajes nuevos de Redis registran operación y clase de error, no URLs ni
mensajes arbitrarios que puedan contener credenciales.

## Prueba Antes / Después

No hay interfaz visual en este cambio; la prueba es la ejecución, no capturas.

```bash
.venv/bin/pytest tests/test_cache*.py tests/test_seasons_query_count.py \
  --override-ini addopts='-q --tb=short'
```

Con los tests de regresión iniciales sobre base: **11 fallos, 15 aprobados**.
Los fallos reproducen fallback, lentitud, error de escritura, métricas,
medianoche, mutación, arranque inaccesible, invalidación en vuelo y tres N+1.
Después, el conjunto ampliado que incluye seguridad del benchmark y bypass en
Redis real:

```bash
.venv/bin/pytest tests/test_cache*.py tests/test_seasons_query_count.py \
  tests/test_benchmark_cache_safety.py
# 33 passed, 1 warning in 6.74s
```

Los casos Redis arrancan una instancia real desechable por socket Unix. No hay
dobles de Redis en los tests nuevos: se usan socket inexistente, `CLIENT PAUSE`,
rechazo real de escritura por `maxmemory` y recuperación del mismo cliente tras
la pausa. Solo se simulan las fuentes deportivas. Sin `redis-server`, los casos
que lo necesitan quedan **skipped**, no aprobados; instalarlo para reproducir
esta evidencia.

TTL no positivo y reloj monotónico ya estaban cubiertos por
`tests/test_cache_backends.py` y `tests/test_cache_ttl.py` (PR #14 y #15).
Se conservaron sin cambios y vuelven a pasar. Las pruebas de cambio UTC de año
y de temporada de PR #16/#17 también pasan dentro de la suite completa.

## Entorno y método de rendimiento

- Worker aislado medium: asignación 4 CPU / 8 GB; `os.cpu_count()` ve 20 CPU del
  host, no una garantía de veinte CPU dedicadas. Linux x86_64, Python 3.12.16.
- PostgreSQL 15.20 y Redis 7.0.15 locales reales. FastAPI 0.170.9,
  SQLAlchemy 2.0.59, redis-py 8.2.1, httpx 0.28.1, psycopg2 2.9.13.
- 20 torneos, 18 equipos, 18 estadios, 6.120 partidos y 360 posiciones.
  Nombres, identidades y marcadores son fixtures sintéticas, no datos deportivos.
- FastAPI `TestClient` en proceso: incluye middleware, serialización y SQL; no
  incluye red HTTP, TLS, proxy ni el servidor ASGI de producción.
- Tres ejecuciones por revisión, 80 solicitudes por endpoint/backend/estado,
  concurrencia 4: **11.520 solicitudes medidas, cero errores HTTP inesperados**.
- Fría = invalidación antes de cada ola de cuatro solicitudes, con buffers de
  PostgreSQL/SO ya calientes. No significa arranque frío de PostgreSQL.
  Caliente = un precalentamiento excluido y luego 80 solicitudes.
- Solo `/matches/live` usa la caché de aplicación entre estos endpoints.
  Los restantes siempre leen PostgreSQL: «fría/caliente» no les añade caché.
- ESPN en `/matches/live` se sustituye por una fuente sintética con espera
  controlada de 10 ms. Toda otra llamada HTTP `requests` falla deliberadamente.
  No se mide el servicio externo. En caliente hay cero llamadas a la fuente;
  en frío aparecen 78–80 llamadas/80 solicitudes según la concurrencia.
- p50/p95 usan nearest-rank; las tablas resumen muestran la mediana de los tres
  p50/p95 de cada caso, no un percentil combinado. Los JSON conservan cada
  ejecución, errores, consultas, llamadas, versiones y `EXPLAIN ANALYZE`.

### Resultados calientes: mediana de tres ejecuciones (milisegundos)

| Backend | Endpoint | Base p50 / p95 | Head p50 / p95 | SQL/respuesta base → head |
|---|---|---:|---:|---:|
| Memoria | `/teams?limit=18` | 15,11 / 19,32 | 16,40 / 18,66 | 1 → 1 |
| Memoria | `/matches?limit=100&season=Apertura 2026` | 70,01 / 151,28 | 40,76 / 154,48 | 20 → 2 |
| Memoria | `/standings?season=Apertura 2026` | 46,25 / 52,22 | 16,37 / 20,82 | 20 → 2 |
| Memoria | `/seasons` | 39,46 / 50,49 | 16,41 / 19,08 | 22 → 3 |
| Memoria | `/calendar?season=Apertura 2026` | 77,02 / 211,02 | 78,64 / 212,65 | 3 → 3 |
| Memoria | `/matches/live` | 6,81 / 8,32 | 8,10 / 10,03 | 0 → 0 |
| Redis | `/teams?limit=18` | 15,77 / 21,00 | 18,11 / 25,15 | 1 → 1 |
| Redis | `/matches?limit=100&season=Apertura 2026` | 63,15 / 175,03 | 41,17 / 169,10 | 20 → 2 |
| Redis | `/standings?season=Apertura 2026` | 45,91 / 59,72 | 19,03 / 21,90 | 20 → 2 |
| Redis | `/seasons` | 40,52 / 47,00 | 21,95 / 25,04 | 22 → 3 |
| Redis | `/calendar?season=Apertura 2026` | 70,80 / 190,69 | 71,36 / 183,03 | 3 → 3 |
| Redis | `/matches/live` | 7,66 / 8,99 | 10,54 / 12,74 | 0 → 0 |

### Resultados fríos: mediana de tres p95 (milisegundos)

| Endpoint | Memoria base → head | Redis base → head |
|---|---:|---:|
| `/teams` | 20,75 → 21,78 | 21,07 → 19,07 |
| `/matches` | 154,43 → 140,25 | 202,38 → 119,14 |
| `/standings` | 59,65 → 25,71 | 51,78 → 21,89 |
| `/seasons` | 49,13 → 26,24 | 47,09 → 26,08 |
| `/calendar` | 185,40 → 203,34 | 183,94 → 219,44 |
| `/matches/live` | 20,17 → 19,68 | 21,97 → 22,44 |

Interpretación: la reducción SQL es determinista y está protegida por tests.
La latencia de `/standings` y `/seasons` mejora claramente. No todos los p95
mejoran: `/matches/live` caliente Redis sube de 8,99 a 12,74 ms; `/calendar`
frío Redis de 183,94 a 219,44 ms, aunque esa ruta no cambió y los rangos de
ejecución se solapan. No se ocultan esos aumentos ni se atribuyen automáticamente
al código: la máquina compartida y el transporte de tests presentan variación.
No es una certificación estadística de ausencia de regresiones en producción.

Objetivos iniciales **propuestos después de medir**, para este entorno y volumen:
mediana de tres p95 caliente ≤20 ms para `/matches/live`, ≤40 ms para
`/teams`/`/standings`/`/seasons`, y ≤250 ms para `/matches`/`/calendar`;
cero errores y ≤2 consultas en `/matches`/`/standings`, ≤3 en `/seasons`.
El head satisface estos objetivos; no son un SLO de producción ni un gate CI
acordado. Hay que repetir con servidor HTTP y carga representativa antes de
convertirlos en compromiso.

### Consultas lentas e índices

El plan sintético de selección de cien partidos por torneo hace sequential scan
de 6.120 filas y top-N sort (82 buffers compartidos). En la primera pareja,
`Execution Time` es 0,436 ms base y 1,161 ms head: muy por debajo de la latencia
HTTP medida; no justifica una migración de índices con este volumen y estadísticas
de un esquema recién sembrado. Se conserva el plan completo de todas las corridas.
No se afirma que los índices actuales basten para volúmenes de producción.

Quedan otros candidatos no medidos: serialización de estadios en
`/matches/upcoming`, `/matches/team/{id}`, `/matches/week/{n}`, `/h2h/{a}/{b}`,
detalle `/matches/{id}`, y `/teams/{id}/last-matches`. No se optimizan sin medir.
`/calendar` ya precarga equipos y estadio y mantiene tres consultas.

## Reproducción exacta en un entorno desechable

No usar producción ni un túnel hacia ella. El benchmark rechaza hosts no locales,
SQLite y Redis DB 0. **La DB Redis elegida debe ser desechable**: se limpia su
prefijo `ligamx:cache:`, nunca `FLUSHDB`. PostgreSQL crea un esquema aleatorio
propio y solo lo elimina al terminar, incluso si falla la medición.

```bash
python3.12 -m venv .venv
.venv/bin/pip install -r requirements-dev.txt pytest-cov
apt-get update && apt-get install -y postgresql redis-server
service postgresql start
# Contraseña de fixture local pública, no una credencial de un servicio real:
su postgres -c "psql -c \"CREATE USER benchmark WITH PASSWORD 'benchmark-local-only';\""
su postgres -c "createdb -O benchmark cache_benchmark"
redis-server --port 6381 --save '' --appendonly no --daemonize yes
export DATABASE_URL=postgresql://benchmark:benchmark-local-only@127.0.0.1/cache_benchmark
export REDIS_URL=redis://127.0.0.1:6381/15
RUN_SCHEDULER=false .venv/bin/python scripts/migrate.py
.venv/bin/alembic upgrade head
.venv/bin/alembic check
.venv/bin/python scripts/benchmark_cache.py --allow-local-services \
  --samples 80 --concurrency 4 --output /tmp/cache-head.json
```

Para comparar la base con el mismo instrumento, desde el checkout del PR:

```bash
git worktree add --detach /tmp/cache-benchmark-base ff771136d7cc7021caa65239ccf89d84ac943019
cp scripts/benchmark_cache.py /tmp/cache-benchmark-base/scripts/
PYTHON="$(pwd)/.venv/bin/python"
(cd /tmp/cache-benchmark-base && "$PYTHON" scripts/benchmark_cache.py \
  --allow-local-services --samples 80 --concurrency 4 --output /tmp/cache-base.json)
# Repetir base/head alternados dos veces más, conservando cada JSON por separado.
```

Si falla «CREATE USER/already exists», reutilizar exclusivamente la cuenta de
fixture de ESTE entorno o crear otro entorno; nunca borrar cuentas o bases ajenas.
Si falla una conexión: iniciar PostgreSQL/Redis y comprobar puerto/DB local.
Si falta `redis-server`, instalarlo: un skip de pytest no demuestra integración.
Las dependencias de producción no están fijadas por completo; comparar siempre
las versiones registradas en cada JSON.

## Cierre del bloque: checklist

### Sección 4

- [x] TTL positivo/cero/negativo, expiración, hits/misses e invalidación explícita:
  pruebas existentes y nuevas, memoria y Redis reales; fuente fallida no cacheada.
- [x] Redis inaccesible, lento, recuperado y error de escritura: pruebas reales,
  degradación a memoria y circuito; timeout 200 ms configurado.
- [x] Claves con filtros/temporada: aislamiento por argumentos, prueba HTTP
  raíz/v1 y separación de día/año; ningún endpoint de BD usa este decorador.
- [x] p50/p95, errores, consultas SQL, entorno, volumen y concurrencia: seis JSON
  de evidencia, tres parejas base/head y 11.520 solicitudes sin errores.
- [x] Revisar consultas, índices y N+1: 20→2 / 22→3 consultas con tests;
  `EXPLAIN ANALYZE` registrado, sin índices nuevos no justificados.
- [ ] Invalidación automática tras sincronizar: el bloque de integridad añade
  `clear_cache()` tras commit exitoso en sus wrappers; **no está en esta rama**.
  Hay que verificar las ramas integradas antes de cerrar la etapa.
- [ ] El sync programado corre en GitHub Actions, otro proceso: no puede limpiar
  la memoria del servidor. `sync.yml` no pasa `REDIS_URL` hoy; aun con Redis en
  web, no garantiza invalidación remota. Pendiente de configuración/autorización
  del responsable. No se modificó ni ejecutó ese workflow.

### Sección 7 y regresiones

- [x] `ruff check .`: aprobado.
- [x] `mypy app/`: sin errores en 41 archivos.
- [x] Migración desde PostgreSQL vacío y repetición hasta head; `alembic check`:
  `No new upgrade operations detected`.
- [x] Suite completa:
  `python -m pytest --cov=app --cov-branch --cov-report=term-missing --cov-report=xml`.
  **277 pruebas aprobadas**, 68% global líneas+ramas (base documentada: 253 / 68%),
  **97% en app/cache.py**. El umbral global y el resto de módulos pertenecen
  al bloque de cobertura, no se rebaja ningún gate en esta rama.
- [x] Contratos: mismas rutas, JSON, filtros y códigos; tests HTTP y suite verde.
  Se documentan abajo todos los cambios observables de caché.
- [x] Revisión de diff, `git diff --check`, secretos y artefactos: solo código,
  fixtures públicas sintéticas, documento y evidencia saneada. Ninguna URL real
  de PostgreSQL/Redis ni clave de sincronización en los JSON.
- [x] PR propio hacia main con problema, solución, pruebas y evidencia base/head;
  no merge. Estado de CI y enlace se registran en el PR.
- [ ] No se declara Etapa 1 completa: integración de los seis bloques, invalidación
  entre procesos y validación de rendimiento HTTP desplegado siguen pendientes.

## Cambios observables y límites

- Ante fallos de Redis, las peticiones pueden devolver el resultado local aún
  vigente en lugar de consultar cada vez la fuente. No se sirve stale fuera de TTL.
- Redis lento dispara fallback después de una operación con timeout de 200 ms,
  en vez de timeout de dos segundos más reintentos internos. No es una garantía
  de latencia total: DNS, colas y el tiempo de la fuente son otros costes.
- Tras recuperación, una petición después del intervalo de cinco segundos vuelve
  a usar Redis; puede volver a descargar la fuente si Redis no tiene la clave.
- `/metrics` conserva el esquema y reporta `backend=memory` durante el circuito.
  `/health/ready` puede reportar Redis configurado como error en vez de disabled
  si estaba caído al arrancar; Redis sigue siendo opcional para readiness.
- Nueva versión de clave: primer acceso tras desplegar y tras medianoche es miss.
  Las claves Redis viejas caducan por su TTL normal.
- Mutar el JSON de una respuesta no altera futuras respuestas cacheadas.
- Los N+1 corregidos solo cambian el coste SQL, no el contenido.
- Memoria es por proceso: invalidar en otro proceso no la limpia. Si Redis falla
  al invalidar, otros procesos pueden servir su valor hasta TTL, incluso tras
  recuperar Redis. No se promete invalidación distribuida fuerte.
- La generación protege invalidación y descarga concurrente solo en este proceso,
  no una descarga en vuelo en otro worker. Tampoco se añade single-flight:
  una ola de misses concurrentes puede llamar varias veces a la fuente.
- `cache_stats()`/`clear_cache()` aún recorren claves Redis; no se ensayaron millones
  de claves, múltiples workers, failover Redis, Internet real ni producción.
