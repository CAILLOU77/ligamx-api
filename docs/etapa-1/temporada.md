# Etapa 1 — Cambio de temporada (bloque 6)

Base inspeccionada: `ff771136d7cc7021caa65239ccf89d84ac943019` (2026-12-31).
Rama: `calidad/etapa-1-cambio-temporada`. No se modifica producción ni se ejecutan workflows de escritura.

## Contrato y decisiones

- La heurística de fecha usa **UTC**: aware se convierte a UTC; naive representa UTC, como las fechas que ya entrega el scraper. Meses 1–5 → Clausura, 6–12 → Apertura. No se adopta una zona local del servidor o de México.
- Las fechas NO constituyen identidad oficial. Una final a las 20:00 del 31 de mayo en México es 1 de junio UTC; un partido a las 20:00 del 31 de diciembre es 1 de enero UTC. Se conservan en el torneo de la mayoría del lote, sin descartarlos ni moverlos por una única fecha discordante.
- Mayoría **estrictamente >50% de las fechas presentes**, no simple pluralidad. Por ejemplo, 2/3 acepta y registra la fecha distinta; 1/2 o 2/4 no identifican de forma suficiente un único torneo y abortan antes de escribir. El resultado no depende del orden en caso de empate. Sin fechas se conserva el fallback al reloj UTC.
- El log de discrepancias incluye torneo seleccionado, cantidad de fechas distintas y las primeras diez fechas originales con offset si lo había. No contiene URL, cabeceras ni credenciales.
- `/season` reutiliza `latest_season`: año descendente y Apertura antes de Clausura del mismo año, **no ID de inserción**. Todos sus conteos y fecha inicial se limitan a esa temporada. Se conserva el esquema de respuesta.
- No se modifican los contratos ya presentes: `/matches` sin filtro sigue incluyendo todo el histórico; `/calendar`, `/standings` y stats sin filtro siguen usando la temporada más reciente cargada. Una etiqueta exacta conserva acceso al histórico y un año resuelve su torneo más reciente.

## Reproducción

En el worker aislado, con Python 3.12 y dependencias del repositorio:

```bash
.venv/bin/python -m pytest tests/test_season_rollover.py --override-ini addopts='-q --tb=short'
.venv/bin/ruff check .
.venv/bin/mypy app/
DATABASE_URL=sqlite:////tmp/temporada-migrations/check.db .venv/bin/alembic upgrade head
DATABASE_URL=sqlite:////tmp/temporada-migrations/check.db .venv/bin/alembic upgrade head
.venv/bin/python -m pytest --cov=app --cov-branch --cov-report=term-missing --cov-report=xml:/tmp/temporada-coverage.xml
```

Resultados reales:

| Comprobación | Base | Rama |
| --- | --- | --- |
| Mismo archivo nuevo de regresión contra ambos estados de los dos módulos | 17 fallos / 11 aprobadas | 28 aprobadas |
| Suite completa | 253 aprobadas, 68% combinado (línea base registrada por coordinador) | 281 aprobadas, 72% combinado |
| Líneas / ramas globales | — | 2962/3942 (75.14%) / 581/1004 (57.87%) |
| `app/season.py` | — | 100% líneas y ramas |
| `app/dependencies.py`, reutilizado sin modificar | — | 100% líneas y ramas |
| Ruff / mypy | — | Sin errores / 41 archivos sin errores |
| Migraciones SQLite a head dos veces | — | Aprobadas; sin cambios de esquema en esta PR |

Los warnings observados son de deprecación de pytest-asyncio / Starlette-httpx, no fallos. La prueba integral ejecuta `run_sync`, escritura, enriquecimiento de estadísticas y consultas HTTP reales sobre fuentes sintéticas. Las sustituciones están solo en las fuentes externas; hay un guard para impedir HTTP de red. No se inventan resultados deportivos reales.

## Lista de aceptación, sección 6

- [x] Límites mayo/junio, diciembre/enero, offsets positivos/negativos y naive: ocho casos parametrizados. Las conversiones genéricas UTC ya estaban cubiertas por `tests/test_season.py` (PR #16 y #17); se mantienen pasando en la suite completa.
- [x] Regla explícita y justificada: UTC mantiene la representación del scraper. Se uniforman llamadas directas con offset. Mayoría tolerante con partidos de borde y advertencias; rechazo solo sin mayoría estricta.
- [x] Apertura 2026 y Clausura 2027: pruebas integrales de sync repetido, identidad estable, estadísticas por equipo/jugador, goleadores, jornadas y filtros, en rutas raíz y `/v1`. El futuro 0–0 sigue `scheduled` y no suma jugados en tabla.
- [x] Histórico y caché: se calientan lecturas antes del cambio y se verifican ambos torneos después; las claves con argumento de temporada no se cruzan. El backfill de Apertura posterior a Clausura no cambia la temporada cargada y conserva partidos jugados en enero bajo la identidad explícita indicada por el operador.
- [ ] Identidad oficial y aplazados automáticos: **pendiente**. ESPN scoreboard y standings respondieron 403 a las dos únicas lecturas públicas. No se añade ningún supuesto campo oficial. La heurística no distingue un aplazado aislado que aparece en la ventana del torneo siguiente.

## Hallazgo delegado a Fuentes externas

`run_sync` asignaba a la temporada de los partidos la tabla devuelta por `get_standings`, sin comprobar identidad. Se reprodujo con un fixture: Apertura con un resultado válido, luego Clausura con solo partidos futuros y la tabla anterior; se escribían filas con `played=1` en Clausura. El bloque Fuentes externas (`calidad/etapa-1-fuentes-externas`) es dueño de `app/scrapers/*` y de esa parte de `sync_service.py`, y fue avisado para añadir el arreglo y su regresión. Solución necesaria: verificar identidad de tabla o reconstruirla desde partidos del torneo; no atribuir sin evidencia una tabla antigua al torneo nuevo.

No queda una prueba xfail de ese defecto en esta PR: las ramas son independientes y un xfail estricto se volvería fallo cuando el otro bloque lo corrigiera.

## Cierre, sección 7

- [x] Ruff, mypy, migraciones SQLite y suite completa con cobertura ejecutados.
- [x] Contrato revisado: rutas y campos intactos; cambian los valores incorrectos de `/season`, la normalización aware de helpers y el rechazo de lotes sin mayoría. No se cambia a fecha local ni se modifica el esquema.
- [x] Diff revisado: solo los dos módulos asignados, un archivo nuevo de pruebas y este documento. Sin credenciales, bases de datos, logs locales o cambios de workflow en el commit.
- [ ] Integración de seis ramas, migraciones PostgreSQL y revisión/CI final: coordinador y bloques correspondientes; no se certifica aquí su resultado.
- [ ] Cierre total de Etapa 1: no declarado mientras falten identidad oficial, revisión de aplazados y evidencias de los demás bloques.

No hay UI web afectada: la evidencia Before/After es la ejecución base/head, no capturas. No se hizo merge.
