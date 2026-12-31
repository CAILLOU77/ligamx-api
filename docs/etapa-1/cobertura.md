# Etapa 1 — Cobertura y regresiones

## Resultado final con la etapa integrada (31-12-2026)

Medido con los PR #19 a #25 en `main` y este PR encima. Sustituye los umbrales
de la medición aislada que sigue más abajo, conservada como historial.

| Medida | Base | Etapa integrada |
|---|---:|---:|
| Pruebas aprobadas | 253 | 448, más 23 que requieren PostgreSQL/Redis |
| Cobertura combinada, líneas + ramas | 67.69% | 81.94% |
| Mínimo global exigido en CI | ninguno | 80% |

CI instala `redis-server`: sin él se omiten las pruebas de caché contra Redis real
y `app/cache.py` baja a 87.80%. Las 23 omitidas aquí se ejecutan en `postgres.yml` e `instalacion.yml`.

| Módulo crítico | Cobertura | Mínimo en CI |
|---|---:|---:|
| `app/season.py` | 100% | 90% |
| `app/dependencies.py` | 100% | 90% |
| `app/scrapers/source_http.py` | 100% | 90% |
| `app/cache.py` | 96.75% | 90% |
| `app/scrapers/sync_all_stats.py` | 95.16% | 90% |
| `app/services/sync_service.py` | 82.43% | 80% |
| `app/scrapers/espn_requests_scraper.py` | 48.96% | sin mínimo propio |
| `app/scrapers/scores365_scraper.py` | 34.53% | sin mínimo propio |

**Excepción al 90%:** los tres últimos módulos no lo alcanzan. Sus rutas de fallo
y conservación de datos sí están probadas; falta el parseo de respuestas de
detalle (alineaciones, eventos, en vivo). Queda pendiente con muestras reales.

---

# Medición aislada del bloque (histórica)

Medición aislada del 31-12-2026, Python 3.12.16, SQLite, datos sintéticos y
transporte de fuentes simulado. Base: `ff771136d7cc7021caa65239ccf89d84ac943019`.
Head: commit de este informe en `calidad/etapa-1-cobertura`; no incluye las
otras cinco ramas de la etapa. No es una certificación de producción.

## Resultado reproducible

```sh
python -m pip install -r requirements-dev.txt
ruff check .
mypy app/
DATABASE_URL=sqlite:////tmp/cobertura-migraciones.db alembic upgrade head
# Repetir upgrade head verifica que el arranque del esquema es idempotente.
DATABASE_URL=sqlite:////tmp/cobertura-migraciones.db alembic upgrade head
python -m pytest --cov=app --cov-branch --cov-report=term-missing --cov-report=xml
for module in app/cache.py app/season.py app/dependencies.py app/scrapers/sync_all_stats.py; do
  python -m coverage report --include="$module" --fail-under=90 || exit 1
done
```

En la base fue necesario instalar pytest-cov por separado. Ahora pytest-cov
7.1.0 y coverage 7.18.1 están fijados en requirements-dev y el extra dev.
Se elimina `-x`: un fallo ya no oculta el resto de los resultados.

| Medida | Base | Head |
|---|---:|---:|
| Pruebas aprobadas | 253 | 286 |
| Líneas cubiertas / total | 2804 / 3929 (71.37%) | 3034 / 3929 (77.22%) |
| Ramas cubiertas / total | 531 / 998 (53.21%) | 625 / 998 (62.63%) |
| Cobertura combinada de coverage.py | 67.69% | 74.26% |
| Ruff / mypy | aprobados en la línea base registrada | aprobados / 41 archivos sin errores |
| Alembic SQLite vacío + segunda ejecución | suite existente | ambas aprobadas, head d9e0f1a2b3c4 |

La cobertura combinada es `(líneas cubiertas + ramas cubiertas) /
(líneas ejecutables + ramas)`, no el promedio de los dos porcentajes.
El denominador no cambia: no se excluyó código ni se modificó `app/`.
No hay módulos con menos líneas o ramas cubiertas que en la base.

## Umbrales y excepciones

- CI y la configuración local exigen **74% combinado global**: piso entero
  medido en esta rama, por encima del 67.69% inicial; no se finge cumplir 80%.
- CI exige **90% combinado por módulo**, no una media que pueda ocultar uno
  bajo: caché 91.18%, temporada 96.97%, dependencias/resolución 100% y agregador
  `sync_all_stats` 91.89%.
- **Pendiente 80% global y 90% en toda la lógica crítica.** No puede activarse
  honestamente todavía: sync_service sigue en 46.62%, ESPN en 37.94% y
  365Scores en 29.94%. Sus cambios de tolerancia a errores/integridad están
  en bloques independientes; esos módulos no se declaran protegidos al 90%.
  Recalcular y elevar pisos al integrar las ramas, sin reducir los actuales.
- El gate global detecta pérdidas grandes, no garantiza detectar cada línea
  perdida ni cada regresión funcional. Los tests de contrato complementan
  el umbral. La cobertura tampoco demuestra exactitud de datos deportivos.

## Regresiones añadidas (33 casos)

- RSS real: deduplicación entre feeds, orden, límite, fechas opcionales,
  título/resumen normalizados, imagen y medio real; un feed caído no oculta
  entradas válidas de otro.
- TheSportsDB/Scorebat: normalización de marcadores, ceros frente a ausentes,
  metadatos, assets con números opcionales, búsqueda por id y selección de
  highlights por competición y disponibilidad de multimedia.
- Sofascore: rondas hasta vacía, 404 frente a otros errores HTTP, rutas de
  detalle, goles/asistencias/tarjetas y partidos únicos por jugador.
- Agregador histórico: resumen válido hasta filas reales en SQLite,
  porcentajes/decimales/miles, jugadores, asistencias, tarjetas y exclusión
  de partidos futuros. No se fija como contrato ningún borrado tras fallos.
- HTTP de extras: status 200, JSON y estructura de respuesta; validación
  HTTP 422 de límites SSE; generador SSE con cambios, keepalive, cierre
  temporal y desconexión sin consultas extra, sin esperar segundos reales.

Se mantienen los casos existentes de caché (`test_cache*.py`), temporada
(`test_season.py`, incluidos #16/#17), HTTP y sincronización/jornadas
(`test_api.py`, `test_week_numbers*.py`). La ampliación de fallos de ESPN/
365Scores, recuperación Redis e integridad de sync corresponde a las otras
ramas, no a este informe.

## Evidencia de que falla de verdad

1. Simular eliminación accidental de las nuevas pruebas:

   ```sh
   python -m pytest --ignore=tests/test_cobertura_fuentes.py \
     --ignore=tests/test_cobertura_contratos.py \
     --ignore=tests/test_cobertura_estadisticas.py \
     --cov=app --cov-branch --cov-report=term
   ```

   Resultado real: **253 passed**, pero **exit 1**:
   `FAIL Required test coverage of 74.0% not reached. Total coverage: 67.69%`.
   El CI habría fallado aunque todas las pruebas ejecutadas pasaran.

2. Invertir temporalmente `reverse=True` a `reverse=False` en el orden RSS:
   `python -m pytest tests/test_cobertura_fuentes.py::test_rss_deduplica_ordena_y_conserva_metadatos`
   produjo **1 failed**, exit 1. Se restauró el archivo exacto y
   `git diff --exit-code -- app/scrapers/news_scraper.py` quedó vacío.

3. Sin omisiones ni mutaciones: **286 passed**, **74.26%**; todos los gates
   individuales al 90% aprobados. Dirigidas: **33 passed**. La suite incluye
   las correcciones previas #14–#17.

## Informe completo de head: líneas y ramas pendientes

```text
Name                                    Stmts   Miss Branch BrPart   Cover   Missing
------------------------------------------------------------------------------------
app/__init__.py                             0      0      0      0 100.00%
app/cache.py                               58      5     10      1  91.18%   30-34
app/database.py                            16      2      4      2  80.00%   10, 16
app/db_identity.py                         25      2      6      2  87.10%   20, 22
app/dependencies.py                        45      0     14      0 100.00%
app/main.py                                72      8     10      3  86.59%   34->41, 49-51, 54-55, 101-102, 121
app/metrics.py                             34      2      4      0  94.74%   58-59
app/models.py                             230      0      0      0 100.00%
app/rate_limit.py                           7      0      0      0 100.00%
app/routers/__init__.py                     0      0      0      0 100.00%
app/routers/analytics.py                  297     23     98     18  88.61%   39, 40->43, 75->77, 81->93, 125, 144-145, 175, 178->196, 189-192, 204->206, 231, 267-274, 467->470, 524, 526, 528, 530, 557
app/routers/extras.py                      20      0      0      0 100.00%
app/routers/health.py                      49      8      2      1  82.35%   31-33, 35-39
app/routers/live.py                        40      3      6      0  93.48%   27, 51-52
app/routers/matches.py                    226     20     46      8  88.24%   55, 57, 192, 208-209, 227-230, 258, 307, 317, 321, 331, 429->432, 486-491
app/routers/news.py                         8      0      0      0 100.00%
app/routers/odds.py                        30      2     10      2  90.00%   68, 70
app/routers/overview.py                    32      1      8      4  87.50%   15, 40->48, 44->48, 54->57
app/routers/players.py                    271     15     92     16  90.36%   51-56, 67, 80->79, 153, 279->308, 357, 359, 366, 368, 371, 389, 409->411, 471->490, 486->481, 488->481, 519
app/routers/scores365.py                  136     14     28      7  84.76%   25-30, 36, 42, 49, 71, 77, 101, 172->180, 182->188, 184->188, 189->199, 196, 203, 253->251
app/routers/search.py                      24      0      0      0 100.00%
app/routers/sofascore.py                   18      5      0      0  72.22%   14, 18, 22, 26, 30
app/routers/stadiums.py                    12      0      0      0 100.00%
app/routers/standings.py                  184     10     66     12  90.40%   103, 109, 113, 132, 191->193, 195, 212-215, 251, 286->292, 289->292, 331->333, 335
app/routers/stats.py                       10      0      0      0 100.00%
app/routers/sync.py                        69     13     12      2  81.48%   19-20, 37-41, 56-58, 125-126, 134
app/routers/teams.py                      154      4     38      6  93.75%   82, 90->86, 130-133, 164->186, 254->263, 257->263
app/schemas.py                            202      2      8      3  97.62%   10, 11->13, 36
app/scrapers/__init__.py                    0      0      0      0 100.00%
app/scrapers/base.py                       22      6      0      0  72.73%   11, 15, 19, 23, 27, 31
app/scrapers/demo_scraper.py               16      0      0      0 100.00%
app/scrapers/espn_requests_scraper.py     285    170     84      7  37.94%   11-19, 63, 69, 101->100, 103, 133-134, 140, 146-148, 171-233, 236-266, 275-297, 306-345, 356, 358-384, 394, 396-426, 435-456, 480-486
app/scrapers/extras_scraper.py             71     11     16      0  87.36%   60-62, 93-94, 106-108, 117-119
app/scrapers/factory.py                     8      0      2      0 100.00%
app/scrapers/news_scraper.py               51      0     20      0 100.00%
app/scrapers/scores365_scraper.py         379    260    112      2  29.94%   56-61, 65-73, 87, 90-104, 108, 111-129, 132-152, 157-167, 174-175, 180-225, 229, 234, 242-252, 269-297, 360-384, 387, 400-432, 435-452, 459-462, 466-469, 477-530, 540-560, 566-581, 588-615, 640-642, 680, 682->688, 701-726
app/scrapers/sofascore_scraper.py          80      5     30      5  90.91%   18->30, 60-62, 74, 78->63, 82, 88->63
app/scrapers/sync_all_stats.py             77      3     34      6  91.89%   27->exit, 30->exit, 45-47, 68->74, 71->74, 75->74, 80->62
app/season.py                              25      1      8      0  96.97%   54
app/services/player_identity.py            92      9     44      8  87.50%   66, 77, 81, 83, 96, 115->117, 152-153, 157-158
app/services/sync_service.py              554    291    186     20  46.62%   43-63, 89-90, 93->82, 96->82, 142, 155-157, 175-179, 188, 193->185, 201-228, 244, 262-269, 278-361, 368-393, 398-401, 414-415, 423-438, 444-462, 477, 484, 505, 507, 510, 522, 530, 538->520, 595, 601-602, 667-821, 833-869, 883, 892-894, 897, 915-918, 933-968
------------------------------------------------------------------------------------
TOTAL                                    3929    895    998    135  74.26%
```

## Cierre del bloque y límites

- [x] Suite completa con líneas y ramas, XML, total y faltantes registrados.
- [x] Pruebas útiles añadidas; las de caché/temporada ya existentes se conservan.
- [x] Piso medido global y gates críticos documentados e incorporados a CI.
- [x] Fallo deliberado demostrado y revertido; suite verde posterior.
- [x] Ruff, mypy y migraciones SQLite aplicadas dos veces.
- [x] Sin cambios en endpoints, esquemas, payloads o comportamiento del cliente.
- [x] Diff revisado: sin secretos, datos privados ni bases/logs locales.
- [ ] 80% global y 90% para sync_service/fuentes principales: brecha medida arriba.
- [ ] PostgreSQL y combinación de las seis ramas: evidencia del bloque de
  instalación/integridad y verificación final del coordinador, no ejecutadas aquí.
- [ ] Etapa 1 completa: no se declara; requiere los otros bloques y revisión.

El XML queda como artefacto del job Tests (incluso tras fallo, si se generó),
no como fichero local en git. La prueba de mutación y los informes completos
se ejecutaron en un worker aislado, sin producción ni dispatch de workflows.
Este diff no tiene interfaz visual: la prueba antes/después es la ejecución
y las métricas, no capturas de pantalla.
