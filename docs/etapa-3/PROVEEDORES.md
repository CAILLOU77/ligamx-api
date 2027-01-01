# Proveedores simulados: matriz y cobertura comparable

> **Nota posterior:** este documento conserva las mediciones y el
> comportamiento de #44 (`32a63e0`). El defecto de precedencia 365Scores
> documentado aquí se corrige por separado en
> [365-RESULTADO-FINAL.md](365-RESULTADO-FINAL.md), con regresión antes/después.

**Estado: verificado dentro del alcance de pruebas; pendiente de revisión humana.**
Preparado por Viktor, asistente de IA. No implica que Brandon haya revisado las
expectativas ni que se hayan consultado proveedores.

Este PR **no modifica código de producción, datos deportivos, adaptadores ni
exclusiones de cobertura**. Los JSON son originales, pequeños y ficticios.
El cambio compartido de reloj de [PR #42](https://github.com/CAILLOU77/ligamx-api/pull/42)
también es exclusivamente de pruebas.

## Contratos examinados

- [`test_external_resilience.py`](../../tests/test_external_resilience.py):
  reintentos acotados, snapshots incompletos, conservación y recuperación ya
  existían. Se añade únicamente una secuencia completa con repetición.
- [`test_espn_formato_actual.py`](../../tests/test_espn_formato_actual.py):
  ventanas mensuales `YYYYMM`, jornada inferida, tabla vigente y correcciones
  de goles ya estaban probadas. ESPN no proporciona jornada en su scoreboard:
  no se presenta una jornada inventada como dato oficial.
- [`sync_service.py`](../../app/services/sync_service.py): identidad por
  `espn_event_id`; detalles 365Scores complementarios, sin sobrescribir el
  marcador ni el estado primario; las métricas opcionales desconocidas
  conservan el valor anterior, mientras que cero sí lo reemplaza.
- [`test_season_rollover.py`](../../tests/test_season_rollover.py):
  carga de dos torneos con los mismos clubes, filtros, invalidación entre
  cargas y separación de claves de caché ya existían. Se reutilizan esas
  comprobaciones, no se crea otra implementación de la caché.

## Entradas, expectativas y resultados observados

Entrada común: [`proveedores_ficticios.json`](../../tests/fixtures/proveedores_ficticios.json).
Las variantes son copias independientes creadas por
[`test_calidad_proveedores.py`](../../tests/test_calidad_proveedores.py).
Las fechas se fijan explícitamente; `2026-08-02T18:00:00-06:00` equivale a
`2026-08-03T00:00:00Z`. No se congela el reloj del sistema para medir cobertura.

| Caso | Entrada controlada | Resultado esperado | Resultado observado / prueba asociada |
| --- | --- | --- | --- |
| Resultado válido | Por cada adaptador: finalizado 0-0 y pendiente sin marcador, mismos dos clubes | Cada club tiene 1 jugado, 1 empate, 1 punto y 0 goles; el pendiente conserva `None` | Coincide en ambos adaptadores y en `compute_standings_from_matches`: `test_cero_cero_finalizado_y_pendiente_sin_marcador` |
| Identidad | `FICT-ESP-01` con fecha corregida o jornada corregida; después repetir la carga | Un único encuentro por id; mismo `Match.id`, referencias conservadas y tabla sin acumular puntos | Coincide en las dos variantes: `test_identidad_espn_sobrevive_correccion_y_repeticion`; el caso de jornada inferida de un aplazado sigue en `test_aplazado_conserva_su_jornada_si_la_nueva_es_deducida` |
| Valor faltante | ESPN: cero numérico/texto, nulo, ausente, `N/D`, decimal; 365Scores: gol opcional 0, nulo o ausente frente a snapshot anterior 5 | ESPN conserva cero y devuelve `None` para desconocido; 365Scores sustituye por 0, pero conserva 5 ante nulo/ausencia, sin duplicar filas | Coincide: `test_espn_estadistica_cero_nula_ausente_y_no_numerica`, `test_365_cero_reemplaza_pero_nulo_y_ausente_conservan_snapshot`; minutos válidos pasan a 90 en las tres variantes |
| Datos contradictorios | Estado primario ESPN finalizado / 365Scores pendiente, y la discrepancia inversa | El enriquecimiento no cambia estado, marcador ni identidad primaria y no crea encuentros | Coincide en ambas direcciones: `test_estado_primario_no_lo_sobrescribe_enriquecimiento_365`. Alcance: escritura y enriquecimiento reales con transporte sustituido; no es una conciliación automática de proveedores |
| Recuperación | Lote válido; resumen y alineaciones ausentes con eventos válidos; lote completo; repetición completa | Conservar agregados y alineaciones válidas, aceptar los eventos válidos, recuperar lo ausente y no duplicar eventos ni totales | Coincide: `test_lote_valido_fallo_parcial_recuperacion_y_repeticion` en `test_external_resilience.py`; al terminar hay 1 partido, 1 evento, 2 alineaciones, 2 estadísticas de equipo, 2 estadísticas de jugador y 3 goles agregados |
| Torneos | 365Scores 701 y 700 con los mismos clubes; además, las dos cargas existentes Apertura 2026 / Clausura 2027 | Separar ids, marcadores, filtros y caché sin eliminar el torneo anterior | Coincide: `test_365_filtra_temporadas_con_los_mismos_clubes` devuelve `{9001, 9002}` frente a `{8001}`; se reutilizan `test_sync_integral_separa_torneos_y_preserva_historico` y `test_cache_con_argumento_temporada_no_cruza_datos` de `test_season_rollover.py` |

Además, los casos incompletos rechazan el lote en vez de inventar un resultado;
se comprueban los tipos de eventos (amarilla, roja, tarjeta genérica, cambio,
gol y otro), la identidad de titulares/suplentes y el dorsal cero.
Las nuevas pruebas bloquean `requests.Session.request`, conexiones de sockets y
`socket.create_connection`. Solo usan la SQLite temporal del arnés existente.

## Precedencias y límites que no se ocultan

1. El `source` seleccionado es primario. En el recorrido habitual ESPN decide
   estado y marcador; 365Scores enriquece estadísticas y árbitro. No hay un
   árbitro de conflictos entre fuentes ni un aviso específico para toda
   discrepancia. La prueba no afirma que la fuente primaria tenga razón.
2. **Riesgo vigente, sin corrección de comportamiento en este PR:** dentro de
   365Scores, `get_matches` procesa primero calendario y después resultados,
   conservando la primera fila por id. Si el calendario está atrasado y dice
   pendiente, un resultado posterior con el mismo id no lo reemplaza.
   `test_365_duplicado_de_calendario_y_resultados_tiene_precedencia_explicita`
   fija el comportamiento observado: 9001 queda pendiente y con marcadores
   desconocidos aunque el otro endpoint diga finalizado 0-0. Cambiar esa política
   requiere otra decisión y regresión; modificarla aquí podría alterar datos
   cuando `sync.yml` ejecute el código de `main`.
3. La identidad sin id oficial depende de fecha/jornada/fase y rechaza
   ambigüedades; este PR no promete resolver una corrección simultánea de todos
   esos campos en 365Scores.
4. Se reutiliza la prueba de claves de caché con etiquetas explícitas. Las
   estadísticas remotas de equipo de ESPN siguen siendo anuales: separar claves
   no transforma una respuesta anual en una tabla oficial por torneo.
5. No se probaron esquemas desconocidos futuros, la integridad semántica de
   todas las métricas, todas las funciones accesorias ni respuestas reales.
   No se prueba frescura ni exactitud deportiva en producción. Los goles de
   Liguilla siguen contando en goleadores; este PR no cambia esa regla.

## Entorno y reproducción

Ambas mediciones completas se hicieron en **la misma máquina Linux x86_64
7.3.4 / glibc 2.36**, Python **3.12.16**, pytest **8.3.5**, pytest-cov
**7.1.0**, coverage **7.18.1** y SQLAlchemy **2.0.59**.
PostgreSQL **15.20** y Redis **7.0.15** estaban disponibles localmente en ambas.
No se usaron cuentas, claves, bases compartidas ni servicios remotos.
La suite principal usa SQLite; integridad usa un esquema temporal PostgreSQL;
instalación usa otro esquema temporal PostgreSQL y Redis local.

- Antes: `7f31f2206d768190ceacbd8aacc49e374a27442b`.
- Después: árbol de pruebas de `788a562` (commit de las nuevas pruebas), que
  incluye el cherry-pick sin cambios del parche `5545800` del PR #42.
- Fecha de ejecución: **2027-01-01 UTC**, reloj real. Antes: **565 aprobadas,
  1 fallida, 0 omitidas**. Falló el test previo de `/season`: esperaba Apertura
  por el reloj de diciembre, pero ya era Clausura. No es un fallo del adaptador.
- Después: **610 aprobadas, 0 fallidas, 0 omitidas**. Son 43 casos añadidos por
  este bloque y un caso adicional del parche de reloj compartido.
- Dirigidas: **122 aprobadas**. Ruff: **sin errores**. mypy:
  **sin errores en 49 archivos**.

Los intentos exploratorios con `faketime` se descartaron por errores del arnés;
también se repitió una ejecución interrumpida. **Ninguno se usa en la
comparación**. Los dos registros enlazados abajo son las ejecuciones completas
con reloj real y servicios equivalentes.

En un clon del SHA correspondiente, tras instalar los requisitos y disponer
de bases locales **nuevas y desechables**, comprobar el destino efectivo antes
de escribir. Las URL siguientes son plantillas, no credenciales reales:

```bash
export TEST_POSTGRES_URL='postgresql://USUARIO:CLAVE@127.0.0.1/BD_NUEVA_INTEGRIDAD'
export INSTALL_DATABASE_URL='postgresql://USUARIO:CLAVE@127.0.0.1/BD_NUEVA_INSTALACION'
export INSTALL_REDIS_URL='redis://127.0.0.1:6379/14'
export RUN_SCHEDULER=false

python -m pytest tests/test_calidad_proveedores.py tests/test_external_resilience.py tests/test_espn_formato_actual.py
ruff check .
mypy app/
python -m pytest --cov=app --cov-branch --cov-report=term-missing --cov-report=xml
python -m coverage json -o cobertura.json
# Desglosar solo después de la suite completa:
python -m coverage report --show-missing
```

El primer archivo dirigido no existe en la base: para el «antes» se ejecuta la
suite completa, no esa selección nueva. `conftest.py` fuerza la SQLite nueva
del clon de pruebas (`_pytest.db`); no utilizar un directorio de servicio real.

## Cobertura: líneas, ramas y combinación

Porcentajes calculados con los contadores sin redondear; cambios en **puntos
porcentuales**, no porcentajes relativos. «Combinada» es la cifra de coverage
con ramas habilitadas. No se cambiaron denominadores, exclusiones ni umbrales.

| Módulo | Líneas antes → después | Δ pp | Ramas antes → después | Δ pp | Combinada antes → después | Δ pp |
| --- | --- | ---: | --- | ---: | --- | ---: |
| `espn_requests_scraper.py` | 50.00 → 71.92 % | +21.92 | 43.48 → 73.91 % | +30.43 | 48.44 → 72.40 % | +23.96 |
| `scores365_scraper.py` | 36.94 → 53.56 % | +16.62 | 27.05 → 50.82 % | +23.77 | 34.53 → 52.89 % | +18.36 |
| `sync_service.py` | 88.11 → 88.11 % | +0.00 | 85.76 → 86.08 % | +0.32 | 87.46 → 87.54 % | +0.09 |
| Global | 86.65 → 89.28 % | +2.62 | 77.63 → 81.87 % | +4.24 | 84.66 → 87.64 % | +2.98 |

El aumento mínimo del servicio es esperable: muchas de sus líneas ya se
ejecutaban; ahora se comprueba una secuencia más estricta. La mayor cobertura
no demuestra por sí sola corrección. Las aserciones de la matriz son la
evidencia funcional.

Registros de esta ejecución, no cifras recicladas de la etapa 2:
[antes](evidencia-proveedores/antes.log),
[después](evidencia-proveedores/despues.log),
[contadores por módulo](evidencia-proveedores/cobertura.json),
[dirigidas](evidencia-proveedores/dirigidas.log),
[Ruff](evidencia-proveedores/ruff.log) y [mypy](evidencia-proveedores/mypy.log).
Las líneas y ramas aún no recorridas quedan visibles en los dos registros
completos. No se añaden ni se eliminan controles de CI en este bloque.
