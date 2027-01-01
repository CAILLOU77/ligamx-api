# PR C · Clasificación con SQL y compatibilidad del lector UTC

Preparado por **Viktor, un asistente de IA**. Brandon decide la revisión y el merge;
este registro no afirma que haya revisado o ejecutado estas pruebas.

## Entorno y alcance

- API: base `7f31f2206d768190ceacbd8aacc49e374a27442b`; código de estas pruebas
  en `6707e87`; validación final con el reloj fijado en `ec80106`.
  Ejecución: 2027-01-01 UTC, Linux x86_64, Python 3.12.16,
  pytest 8.3.5, SQLAlchemy 2.0.59, requests 2.34.2.
- Cliente real: `CAILLOU77/survivor-ligamx-bot`,
  **`59b723c88848283418531f187ade6cdb85407793`**, Python 3.12.16,
  en otra máquina aislada. No se modificó ni publicó nada en ese repositorio.
- SQLite nueva por prueba, ruta explícita bajo `tmp_path`; sin credenciales ni
  servicios PostgreSQL/Redis. Conexiones de red bloqueadas en las pruebas nuevas.
  No se ejecutaron sync/backfill, Telegram, planificador, Render ni Neon.
- El escenario compartido de demostración y las exclusiones de cobertura quedan intactos.

## A · Tres partidos, tres equipos, una sola fase regular

[Entrada original ficticia](liga-tres-partidos.json) ·
[Consulta SQL independiente](tabla-independiente.sql) ·
[Prueba automática](../../tests/test_tabla_sql_independiente.py)

Se cargan A–B finalizado 0-0, A–C finalizado 2-1 y B–C pendiente con ambos
marcadores nulos. Los IDs 101/102/103 son enteros válidos del esquema.
No son una muestra de proveedores ni representan resultados deportivos reales.

`/standings` **lee una tabla persistida** (`standings`), no agrega partidos en
cada petición. Habitualmente esa tabla puede proceder de un proveedor. Aquí se
ejecuta explícitamente la reconstrucción real
`compute_standings_from_matches`, se persiste con `_write_season_data` y se
consulta la API. No se llama a `run_sync` ni se consulta un proveedor.

El oráculo SQL lee exclusivamente `matches`, filtra por temporada, fase regular,
estado `finished` y marcadores no nulos. `UNION ALL` separa las contribuciones de
local y visitante y `CASE` suma victorias, empates y puntos. No lee `standings`
ni reutiliza el cálculo Python.

Se contrastan por **ID**, sin asumir el orden de respuesta:
SQL contra esperados fijos, reconstrucción contra SQL y API contra SQL.
La prueba parametrizada recorre `/standings` y `/v1/standings`.

| Equipo / ID | Jugados | Ganados | Empatados | Perdidos | GF | GC | Puntos |
|---|---:|---:|---:|---:|---:|---:|---:|
| A / 101 | 2 | 1 | 1 | 0 | 2 | 1 | 4 |
| B / 102 | 1 | 0 | 1 | 0 | 0 | 0 | 1 |
| C / 103 | 1 | 0 | 0 | 1 | 1 | 2 | 0 |

**Resultado observado:** los tres caminos coincidieron con esa matriz en ambas
rutas y en las dos cargas. Se comprobaron GF=3, GC=3 y jugados=4; al repetir la
carga permanecieron tres partidos, tres filas de clasificación y los mismos
IDs de partido. Es una ejecución comprobada, no solo el ejemplo aritmético.

```bash
python -m pytest tests/test_tabla_sql_independiente.py -v
# 2 passed
python scripts/probar_mutaciones_tabla.py
# contar_pendiente_como_0_0: pytest exit=1; 2 failed
# perder_empate_0_0: pytest exit=1; 2 failed
# Correcto: ambas mutaciones fueron rechazadas; el checkout original no se modificó.
```

[Salida normal](evidencia-pr-c/tabla.txt) ·
[Salida completa con los errores deliberados](evidencia-pr-c/mutaciones.txt)

El script de mutaciones trabaja en **copias temporales** del código:

1. Elimina el filtro de finalizados y convierte los marcadores desconocidos a cero:
   B recibe un segundo empate y C recibe uno indebido. El contraste falla.
2. Sustituye la comprobación `is None` por una de valor falso: pierde el 0-0
   legítimo y B desaparece del agregado. El contraste falla.

El script termina con éxito **solo si** ambos procesos pytest fallan por la
aserción del contraste, no por errores de importación o colección.
Estos defectos se introdujeron únicamente para demostrar la fuerza del test;
no se encontró ni corrigió ese defecto en el cálculo actual.

## B · Survivor: compatibilidad del lector, no del bot completo

Contrato: [FECHAS-UTC de Etapa 2](../etapa-2/FECHAS-UTC.md).
Antes solo había revisión estática; ahora se importó y ejecutó
**`src/ligamx_api.py` real** del SHA fijado. El script verifica tanto HEAD como
los bytes de ese archivo y de `team_normalizer.py` contra Git.

[Comprobación automatizada](../../scripts/verificar_lector_survivor.py) ·
[Salida real](evidencia-pr-c/lector.txt)

Se simulan respuestas de `requests.get`; `_get`, los lectores y sus parsers
son reales. Se bloquean las demás solicitudes HTTP y conexiones de socket.
Solo se importa el módulo cliente: no se arranca la aplicación del bot, sus
flujos, Telegram ni sus tareas programadas. El reloj del filtro de noticias
se fija en 2027-01-01 06:00 UTC.

| Campo de entrada | Componente ejecutado | Resultado comprobado |
|---|---|---|
| `match_date` de partidos | `normalizar_partido_api`, `resultados_historicos` | `Z` y `+00:00` dan el mismo kickoff UTC; formato antiguo sin zona se asume UTC; el resultado histórico conserva el día UTC y la identidad |
| `date` de `/calendar` | `fixtures_planos` y normalizador | Mismo instante con `Z`, `+00:00` y formato antiguo; fecha nula omite el fixture |
| `published_at` de `/news` y `/365scores/news` | `noticias_de_equipos`, agregado y filtro de antigüedad | `Z`, `+00:00` y sin zona pasan como recientes; una noticia antigua se descarta; nulo conserva la política tolerante |
| `first_match_date` de `/season` | `estado_temporada` | Devuelve intactos `Z`, `+00:00`, sin zona y nulo; es una pasarela, **no** un parser |
| Cambio de año | Partidos/calendario y filtro de noticias | `2026-12-31T23:30:00-06:00` se convierte a `2027-01-01T05:30:00Z` en kickoff; la noticia correspondiente sigue siendo reciente |

Ejemplo de reproducción, sin cambiar el bot ni copiar el lector:

```bash
# En una carpeta temporal ajena al clon de la API:
git clone https://github.com/CAILLOU77/survivor-ligamx-bot.git survivor-lector
git -C survivor-lector checkout --detach 59b723c88848283418531f187ade6cdb85407793
python3.12 -m venv /tmp/venv-survivor-lector
/tmp/venv-survivor-lector/bin/pip install -r survivor-lector/requirements-dev.txt
# Desde la raíz del clon de la API, usando rutas adecuadas para ambos clones:
/tmp/venv-survivor-lector/bin/python scripts/verificar_lector_survivor.py /ruta/a/survivor-lector
# Ran 3 tests ... OK
# {"bot_sha": "59b723c88848283418531f187ade6cdb85407793",
#  "alcance": "compatibilidad del lector", "pruebas": 3, "correcto": true}
```

La descarga/instalación necesita red; la comprobación del lector la bloquea.
El script no descarga código ni emplea claves. No se introdujo una dependencia
del bot en la suite habitual de la API.

También se repitió el comprobador con el entorno ya instalado de la API
(incluye `requests`), sin instalar las dependencias completas del bot:
[3 pruebas aprobadas](evidencia-pr-c/lector-entorno-api.txt).
Este camino permite reutilizar la instalación de CI para el control de cierre.

**Límites:** no se ejecutaron el bot completo, Telegram, importación real de
calendario, modelo Poisson ni endpoints reales. Para `/sync/status` no se encontró
un parser en este cliente. Otros campos/rutas del contrato (por ejemplo
`/health`, `/dashboard`, `/odds`, noticias `created_at` y goleadores `updated_at`)
no quedan validados por esta prueba de compatibilidad. Las pruebas públicas de
fechas de la API existentes se conservan, sin confundirlas con una ejecución
del consumidor.

## Validación global y fallo preexistente

| Comando / entorno | Resultado de esta ejecución |
|---|---|
| `python -m pytest` en base `7f31f22` | 526 aprobadas, 33 omitidas, 1 fallo |
| `python -m pytest --cov=app --cov-branch --cov-report=term-missing --cov-report=xml -rs` con PR C inicial | 528 aprobadas, 33 omitidas, el mismo fallo; cobertura global 83.80 % |
| Mismo comando tras incorporar el arreglo de reloj de PR #42 | **530 aprobadas, 33 omitidas, sin fallos**, cobertura global 83.80 % |
| `ruff check .` | Correcto |
| `mypy app/` | Correcto, 49 archivos |
| Pruebas SQL específicas | 2 aprobadas |
| Mutaciones | Las dos rechazadas; comprobador exit=0 |
| Lector de Survivor en máquina separada | 3 pruebas aprobadas |

[Base](evidencia-pr-c/base-tests.txt) · [Suite con PR C](evidencia-pr-c/head-tests.txt) ·
[Suite final con reloj fijado](evidencia-pr-c/head-reloj-fijo.txt) ·
[Ruff](evidencia-pr-c/ruff.txt) · [mypy](evidencia-pr-c/mypy.txt)

El fallo ya reproducido **antes de los cambios** es
`tests/test_api.py::test_season_endpoint`: espera `Apertura` pero el reloj real
pasó a 2027-01-01 UTC y `/season` informa `Clausura`.
Se incorporó **sin alterar su contenido** el arreglo compartido de
[PR #42](https://github.com/CAILLOU77/ligamx-api/pull/42),
commit original `5545800c6c1975a2511377dcf536d643fa678ed7`,
mediante cherry-pick `ec80106`. Solo fija el reloj y parametriza ese test
para ambos lados del cambio de año; no cambia producción.
Por eso la cuenta final pasa de 529 casos (incluido el fallo) a 530.
Las 33 omisiones son por Redis no instalado y
PostgreSQL local no configurado en esta máquina; el desglose está en la salida.

La medición de cobertura de este PR es de esta ejecución local, sin esos
servicios: **no es comparable directamente** con los antecedentes de Etapa 2.
La ejecución base aquí no midió cobertura; no se atribuye una mejora porcentual
a estas pruebas.

Los tests SQL quedan incluidos automáticamente en el workflow `Tests` por su
descubrimiento habitual de pytest. La ejecución entre repositorios del lector
y el comprobador de mutaciones se entregan reproducibles para integrarlos en
los controles de cierre, sin duplicar un workflow en este PR.
