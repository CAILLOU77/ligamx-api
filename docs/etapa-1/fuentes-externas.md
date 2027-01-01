# Etapa 1 · Resistencia a fuentes externas

## Alcance y límites

Base revisada: `ff771136d7cc7021caa65239ccf89d84ac943019`, 31-12-2026.
Rama: `calidad/etapa-1-fuentes-externas`. Datos sintéticos y SQLite aislado;
ninguna llamada a fuentes deportivas, producción ni workflows manuales.
No cambia modelos, migraciones, rutas ni campos existentes.

### Criterios del bloque 2

- [x] **Timeout, desconexión, 429/500/503, JSON inválido, campos ausentes y vacío**:
  `tests/test_external_resilience.py`, con transporte simulado de ESPN/365Scores,
  feeds RSS en bytes y fixtures de snapshots persistidos.
- [x] **Timeout explícito y reintentos limitados**: `source_http.fetch` concentra
  las peticiones de ESPN, 365Scores, extras, SofaScore y RSS. Timeout por operación
  de socket de 20 s; máximo tres intentos incluso si el llamador pide más;
  backoff de 1 y 2 s. Reintenta desconexión, timeout y HTTP
  408/429/500/502/503/504; otros 4xx y JSON inválido son terminales.
  `Retry-After` admite segundos y fecha HTTP. Espera el mayor de backoff y cabecera;
  si pide más de 60 s, aborta sin reintentar antes del plazo. No es un límite
  de tiempo global del sync ni de la descarga completa con un servidor que gotea bytes.
- [x] **Conservar datos válidos**:
  - Un mes fallido de ESPN o un endpoint fallido de fixtures/resultados de
    365Scores aborta el lote; nunca se devuelve esa temporada parcial.
  - Una tabla vacía, incompleta o con campos obligatorios ausentes no vacía
    standings. Se comprueba también que no desaparezcan equipos ya persistidos.
  - La escritura principal ya no borra MatchStat, PlayerStat ni TopScorer.
    El agregado se sustituye solo cuando están disponibles todos los partidos
    finalizados conocidos de la temporada y todos sus resúmenes válidos:
    dos equipos, métricas utilizables, eventos de gol coherentes con el marcador
    y participantes identificados. Un fallo conserva el agregado entero.
  - 365Scores sustituye PlayerMatchStat por partido, después de validar ambos
    equipos, identidades y minutos. Los suplentes sin participación se omiten.
    No borra datos de otros partidos ni acepta desaparición de participantes
    previamente identificados; campos opcionales ausentes conservan su valor.
  - Eventos y alineaciones se preparan antes de borrar; cada sustitución por
    partido/tipo está protegida por SAVEPOINT, incluido fallo al insertar.
    Vacío o incompleto conserva el snapshot anterior.
  - Noticias hacen upsert por enlace, no borrado global: un feed fallido o
    parcial no elimina los artículos del otro.
- [x] **Fuente, error, duración y resultado sin secretos**: transporte y
  fases registran nombre de fuente, tipo de excepción, estado HTTP cuando existe,
  resultado current/stale y duración monotónica. No registran URL, parámetros,
  cabeceras, payload ni texto de excepciones HTTP.
  `run_sync` añade `data_status` y `stale_sources`; fallos opcionales se listan
  sin envejecer el núcleo. Tabla no actualizable marca el núcleo stale.
  Fallo crítico de fetch aborta y mantiene el camino de error existente.
- [x] **Recuperación sin Internet**: se verifica fallo → conservación exacta
  de filas/valores → respuesta válida → sustitución, sin duplicar; incluye
  resúmenes, detalles 365Scores, eventos, alineaciones y noticias.

### Tabla al cambiar de torneo

Una tabla con más partidos jugados que los finalizados del equipo en el lote
completo no se etiqueta como el nuevo torneo. Antes de superar una vuelta
(equipos − 1), se reconstruye desde los partidos. Si el lote ya puede incluir
Liguilla, se conserva la tabla previa y se marca stale. Temporada nueva sin
partidos jugados: tabla vacía válida/current. No se presume ningún campo de
temporada oficial de ESPN no verificado. Un mes fallido aborta antes de escribir.

## Evidencia base/head

Reproductor sintético ejecutado antes y después, en este worker:

```text
Base ff77113:
BEFORE Standing=2 MatchStat=1 TopScorer=1 PlayerMatchStat=1 MatchEvent=2 MatchLineup=1 News=1
AFTER  Standing=0 MatchStat=0 TopScorer=0 PlayerMatchStat=0 MatchEvent=0 MatchLineup=0 News=0
HTTP 404 intentos 3 esperas [1, 2]
HTTP 429 intentos 3 esperas [1, 2]

Head:
BEFORE Standing=2 MatchStat=1 TopScorer=1 PlayerMatchStat=1 MatchEvent=2 MatchLineup=1 News=1
AFTER  Standing=2 MatchStat=1 TopScorer=1 PlayerMatchStat=1 MatchEvent=2 MatchLineup=1 News=1
HTTP 404 intentos 1 esperas []
HTTP 429 intentos 3 esperas [7.0, 7.0]
```

El reproductor imprime `LOG success` en ambas ramas: la persistencia de
`data_status` en `SyncLog.status/detail` pertenece al PR de **integridad de sync**.
Esta rama produce el diagnóstico, no modifica los wrappers compartidos.
En cambio, las 68 regresiones nuevas sí contienen assertions de conservación,
recuperación y frescura; no dependen únicamente de esa impresión.

## Comandos y resultados del cierre del bloque

Entorno: worker medium, Python 3.12.16, dependencias de `requirements-dev.txt`
más pytest-cov. Instalación:

```sh
python3.12 -m venv .venv 2>/dev/null || uv venv --seed -p 3.12 .venv
.venv/bin/pip install -q -r requirements-dev.txt pytest-cov
.venv/bin/python -m pytest tests/test_external_resilience.py -o addopts="-q --tb=short"
.venv/bin/python -m pytest --cov=app --cov-branch --cov-report=term-missing \
  --cov-report=xml --cov-report=json -o addopts="-q --tb=short"
.venv/bin/ruff check .
.venv/bin/mypy app/
DATABASE_URL=sqlite:////tmp/fuentes-evidence/migration.db .venv/bin/alembic upgrade head
DATABASE_URL=sqlite:////tmp/fuentes-evidence/migration.db .venv/bin/alembic upgrade head
DATABASE_URL=sqlite:////tmp/fuentes-evidence/migration.db .venv/bin/alembic check
git diff --check
```

Resultados:

| Comprobación | Resultado |
| --- | --- |
| Nuevas regresiones | 68 passed |
| Suite completa | 321 passed, 1 aviso preexistente Starlette/httpx |
| Cobertura líneas + ramas | 76,39 % global (base: 68 % redondeado) |
| Transporte `source_http.py` | 100 % líneas + ramas |
| `sync_all_stats.py` | 89,17 % líneas + ramas |
| `sync_service.py` | 77,31 % líneas + ramas |
| Ruff | All checks passed |
| mypy | Success: 42 archivos |
| Migraciones SQLite | head desde vacío, segunda aplicación idempotente, sin drift |
| Preservación de datos al migrar | Prueba existente `test_migrations.py`, incluida en 321 |

### Criterios del bloque 7

- [x] Ruff, mypy, suite completa con cobertura y migraciones locales.
- [x] Contratos revisados: campos existentes intactos; dos campos aditivos en
  `POST /sync.result`: `data_status` (`current`/`stale`) y `stale_sources` (lista).
  `/sync/status` y `scripts/healthcheck.py` toleran un log partial en fixture;
  siguen calculando edad desde el último success.
- [x] Diff revisado: sin credenciales reales, datos privados, archivos de entorno
  ni artefactos de pruebas en el commit. Las cadenas token de tests son señuelos.
- [x] PR acotado al bloque y evidencia base/head; sin merge.
- [ ] CI, revisión y prueba de composición con los otros PR: consultar el PR;
  no se certifica la etapa completa desde esta rama.
- [ ] PostgreSQL no se vuelve a ejecutar en este bloque sin cambios de esquema:
  queda para el bloque de integridad y su CI; SQLite sí se verificó aquí.

## Cambios observables y riesgos pendientes

- Ante datos incompletos se sirven los valores anteriores, no una tabla vacía
  ni totales reducidos; un solo resumen inválido puede mantener antiguo todo el
  agregado de temporada. Los diagnósticos distinguen esa situación de current.
- Un fetch crítico inválido/fallido ahora aborta también si falta solo un mes;
  las actualizaciones de esa corrida no se aplican. JSON inválido y 4xx
  permanentes fallan antes, sin tres intentos inútiles.
- Timeout de SofaScore pasa de 30 a 20 s; RSS ahora se descarga con timeout y
  reintentos, y feedparser solo recibe bytes, nunca una URL.
- Reemplazo de detalle: atomicidad por partido/tipo, no todo el enriquecimiento.
  El WRITE principal conserva su atomicidad y las referencias de partidos.
- Se conservan campos opcionales ausentes y participantes 365Scores previos.
  Esta política conservadora puede impedir aplicar eliminaciones/correcciones
  legítimas: no existe un tombstone autoritativo. Una lista vacía de eventos
  podría ser legítima, pero no se usa como orden de borrar.
- Noticias se acumulan por enlace: no hay una nueva política de retención;
  aumenta el historial y deberá definirse una política de poda por separado.
- Validación estructural/coherencia no demuestra completitud semántica de una
  fuente que devuelve un JSON plausible pero silenciosamente incompleto.
  No se hicieron llamadas deportivas reales ni se probaron bloqueos de producción.
- Integración pendiente: los wrappers del otro PR deben persistir partial solo
  para núcleo stale, listar fuentes opcionales antiguas incluso en success e
  invalidar caché tras una escritura parcial. No se añade ningún parámetro a
  `_write_season_data`; comprobar en composición que el nuevo
  `preserve_existing_season` del otro PR excluya del recálculo partidos que
  permanecen en su temporada original.
- Este bloque no impone ni rebaja umbrales de cobertura. El 80 % global / 90 %
  crítico propuesto corresponde al bloque de cobertura y aún no se alcanza aquí.

## Cambios de ESPN detectados con datos reales (31-12-2026)

La primera corrida de `sync.yml` con esta etapa en `main` llegó a ESPN y recibió
HTTP 400. No escribió partidos ni tabla. Causas corregidas:

- **Fechas:** ESPN rechaza `dates=AAAAMMDD-AAAAMMDD`. Se pide cada mes con
  `dates=AAAAMM&limit=500`. El Apertura 2026 devuelve 167 partidos: 153 de fase
  regular y 14 de Liguilla.
- **Tabla en ceros:** ESPN ya publica la del Clausura 2027. Habría reemplazado la
  del Apertura 2026. Si `played` difiere de los partidos regulares terminados en
  más de uno, o los supera, la tabla se reconstruye desde los resultados.
- **Fase oficial:** `season.slug` separa `torneo-*` de Play-In y Liguilla. La
  inferencia por número de partidos queda como respaldo si falta ese dato.
- **Goles repetidos:** el partido 401876940 trae dos veces cada gol tras una
  corrección. Se conserva la versión más reciente solo si así cuadra con el
  marcador oficial; si no, el lote se sigue rechazando.
- **Aplazados:** ESPN no informa la jornada. Una jornada deducida de la fecha ya
  no reemplaza la guardada.

Ensayo: PostgreSQL 15 con los 153 partidos y la tabla de producción, ESPN real,
dos corridas. Resultado idéntico en ambas: 167 partidos, los 153 ids conservados,
18 equipos con 17 jugados, 355 filas de estadísticas y 196 goleadores.

Límites: la numeración de jornadas sigue siendo aproximada en la jornada doble
(la 12 agrupa 18 partidos y las siguientes quedan una por debajo). Ese límite se
corrigió después para partidos nuevos; los ya guardados conservan su número. Los goleadores
incluyen los goles de Liguilla, como antes. SofaScore respondió 403 en el ensayo.
