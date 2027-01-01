# Registro de cierre de la etapa 3

**Corte:** 1 de enero de 2027, 02:00 UTC. Preparado por Viktor, asistente de IA.
No sustituye la revisión del mantenedor. Base: `main` en
[`7f31f22`](https://github.com/CAILLOU77/ligamx-api/commit/7f31f2206d768190ceacbd8aacc49e374a27442b).

## Cambios, en orden de integración

| Orden | PR | SHA probado | Alcance |
|---|---|---|---|
| 1 | [#42](https://github.com/CAILLOU77/ligamx-api/pull/42) | `5545800` | Prueba de `/season` con reloj fijo |
| 2 | [#40](https://github.com/CAILLOU77/ligamx-api/pull/40) | `7e2babb` | Instalación con pip y comprobación del wheel |
| 3 | [#41](https://github.com/CAILLOU77/ligamx-api/pull/41) | `4f3c81b` | Clasificación contra SQL y lector UTC de Survivor |
| 4 | [#44](https://github.com/CAILLOU77/ligamx-api/pull/44) | `32a63e0` | Matriz de calidad de proveedores |
| 5 | [#48](https://github.com/CAILLOU77/ligamx-api/pull/48) | `b1a1048` | Resultado final oculto de 365Scores |
| 6 | [#43](https://github.com/CAILLOU77/ligamx-api/pull/43) | `04e7ac8` | Evidencia pública y cliente sintético |

El estado vigente de cada PR está en su enlace. #48 contiene los commits de #44:
si #44 se integra con *squash*, #48 entra en conflicto en `PROVEEDORES.md` y
`test_calidad_proveedores.py`. Con un *merge commit* en #44 no hay conflicto.

## Prueba conjunta

Combinación de los seis: rama `integracion/etapa-3-cierre`, SHA
[`aebf9f6`](https://github.com/CAILLOU77/ligamx-api/commit/aebf9f6). No es el SHA
final de `main`, que necesita su propia ejecución.

| Flujo | Resultado |
|---|---|
| [Tests](https://github.com/CAILLOU77/ligamx-api/actions/runs/53072511827) | 605 aprobadas, 0 fallidas, 25 omitidas por requerir PostgreSQL |
| [Integridad de sync (PostgreSQL)](https://github.com/CAILLOU77/ligamx-api/actions/runs/53072511844) | 38 aprobadas |
| [Instalación limpia](https://github.com/CAILLOU77/ligamx-api/actions/runs/53072511797) | 13 aprobadas; paquete correcto fuera del clon |
| [Guía rápida](https://github.com/CAILLOU77/ligamx-api/actions/runs/53072511889) | Correcta en Linux, macOS y Windows |
| [Modo sintético sin red](https://github.com/CAILLOU77/ligamx-api/actions/runs/53072511792) | 217 de 217 operaciones |

Las cifras de flujos distintos se solapan y no deben sumarse.

- **Cobertura** (líneas y ramas, Linux, Python 3.12.16, mismo entorno): 83.97 %
  en `7f31f22` y 87.02 % en la combinación. Los mínimos por módulo se cumplen.
- **`main` antes de #42:** `test_season_endpoint` falla desde el 01-01-2027 UTC
  porque esperaba el torneo de 2026.
- **Clasificación:** la consulta SQL independiente da 4, 1 y 0 puntos a A, B y C.
  Las dos mutaciones de #41 fueron detectadas.
- **Survivor:** 3 pruebas del lector real en `59b723c`. No se ejecutó el bot.

## Incidencias

| Incidencia | Resultado | Estado propuesto |
|---|---|---|
| [#45](https://github.com/CAILLOU77/ligamx-api/issues/45) | `probar_paquete.py` [correcto](https://github.com/CAILLOU77/ligamx-api/actions/runs/53072515429) en macOS 26.7.3 arm64 y Windows Server 2025, Python 3.12.10, SHA `5c08854` | Cerrar cuando #40 esté en `main` |
| [#46](https://github.com/CAILLOU77/ligamx-api/issues/46) | Reproducida; ver abajo | Abierta: falta decidir la fuente de la jornada |
| [#47](https://github.com/CAILLOU77/ligamx-api/issues/47) | #48 recupera el final | Cerrar cuando #48 esté en `main` |

### #46 con datos ficticios

Jornadas 1 (7 y 9 de agosto), 2 (14 y 16), 3 entre semana (18 y 19) y 4 (21 y 23).

| Jornada real | 1 | 2 | 3 | 4 |
|---|---|---|---|---|
| Inferida solo por fecha | 1 | 2 | **2** | **3** |
| Cuando la fuente publica el número | 1 | 2 | 3 | 4 |

El error también desplaza las jornadas posteriores. Fechas, marcadores y puntos
no dependen de este número.

## Efecto de #48 y reversión

- `sync.py` usa ESPN como fuente primaria. En ese flujo, #48 puede añadir o
  reemplazar filas de `player_match_stats` y completar `matches.referee` si está
  vacío. No cambia marcador ni estado. Estos solo pueden cambiar si alguien
  elige 365Scores como fuente primaria.
- **Coste conocido:** si 365Scores marca un partido como final sin marcador y
  el calendario aún lo tiene pendiente, se rechaza todo el lote. Antes se omitía
  solo ese partido. En esa sincronización no se actualizan árbitros ni
  estadísticas; los datos guardados se conservan.
- **Antes de integrar:** crear una rama o punto de restauración en Neon y anotar
  la hora.
- **Reversión:** revertir #48 mediante un PR. Esto no deshace lo ya escrito. Para
  eso se comparan o restauran `player_match_stats` y `matches.referee` desde la
  copia, porque las filas no guardan fecha de escritura.

## Sin verificar

- El SHA desplegado en Render y el contenido de la base de producción.
- La sincronización programada: la última ejecución por horario visible es del
  01-12-2026 y falló. La última manual, del 31-12-2026 20:55 UTC, terminó bien.
- Uso independiente del proyecto.
