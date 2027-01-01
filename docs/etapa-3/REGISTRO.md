# Registro de cierre de la etapa 3

**Corte:** 1 de enero de 2027, 02:45 UTC. Preparado por Viktor, asistente de IA.
El mantenedor autorizó las integraciones y la versión; este registro no acredita
que revisara cada línea. Punto de partida: `main` en
[`7f31f22`](https://github.com/CAILLOU77/ligamx-api/commit/7f31f2206d768190ceacbd8aacc49e374a27442b).

## Cambios integrados, en orden

| Orden | PR | Commit en `main` | Alcance |
|---|---|---|---|
| 1 | [#42](https://github.com/CAILLOU77/ligamx-api/pull/42) | `142888c` | Prueba de `/season` con reloj fijo |
| 2 | [#40](https://github.com/CAILLOU77/ligamx-api/pull/40) | `a744606` | Instalación con pip y comprobación del wheel |
| 3 | [#41](https://github.com/CAILLOU77/ligamx-api/pull/41) | `4eb9b2d` | Clasificación contra SQL y lector UTC de Survivor |
| 4 | [#44](https://github.com/CAILLOU77/ligamx-api/pull/44) | `52617e9` | Matriz de calidad de proveedores |
| 5 | [#48](https://github.com/CAILLOU77/ligamx-api/pull/48) | `cd19bdc` | Resultado final oculto de 365Scores |
| 6 | [#49](https://github.com/CAILLOU77/ligamx-api/pull/49) | `36c8441` | Jornadas dobles al inferir `week_number` |
| 7 | [#43](https://github.com/CAILLOU77/ligamx-api/pull/43) | `e7a33f6` | Evidencia pública y cliente sintético |
| 8 | [#50](https://github.com/CAILLOU77/ligamx-api/pull/50) | `05cf03b` | Paquete comprobado en macOS y Windows en cada cambio |

Cada PR se actualizó con `main` y se integró solo cuando sus cinco flujos pasaron.

## Pruebas en `main`

Código final de la etapa, en `main`:
[`05cf03b`](https://github.com/CAILLOU77/ligamx-api/commit/05cf03b1b95357a2706016c368940a0f8bc19a08).
El commit de este registro solo cambia documentos; las
[notas de v1.0.0](https://github.com/CAILLOU77/ligamx-api/releases/tag/v1.0.0)
enlazan las ejecuciones del commit publicado.

| Flujo | Resultado |
|---|---|
| [Tests](https://github.com/CAILLOU77/ligamx-api/actions/runs/53076376652) | 611 aprobadas, 0 fallidas, 25 omitidas por requerir PostgreSQL |
| [Integridad de sync (PostgreSQL)](https://github.com/CAILLOU77/ligamx-api/actions/runs/53076376306) | 38 aprobadas |
| [Instalación limpia](https://github.com/CAILLOU77/ligamx-api/actions/runs/53076376276) | 13 aprobadas en Linux; paquete correcto fuera del clon en Linux, macOS y Windows |
| [Guía rápida](https://github.com/CAILLOU77/ligamx-api/actions/runs/53076376364) | Correcta en Linux, macOS y Windows |
| [Modo sintético sin red](https://github.com/CAILLOU77/ligamx-api/actions/runs/53076376507) | 217 de 217 operaciones |

Las cifras de flujos distintos se solapan y no deben sumarse.

- **Cobertura** (líneas y ramas, Linux, Python 3.12): 83.97 % en `7f31f22` y
  87.13 % en `05cf03b`. Los mínimos por módulo se cumplen.
- **`main` antes de #42:** `test_season_endpoint` falla desde el 01-01-2027 UTC
  porque esperaba el torneo de 2026.
- **Clasificación:** la consulta SQL independiente da 4, 1 y 0 puntos a A, B y C.
  Las dos mutaciones de #41 fueron detectadas.
- **Survivor:** 3 pruebas del lector real en `59b723c`. No se ejecutó el bot.

## Incidencias

| Incidencia | Resultado | Estado |
|---|---|---|
| [#45](https://github.com/CAILLOU77/ligamx-api/issues/45) | El paquete instalado funciona en macOS y Windows con Python 3.12; #50 lo comprueba en cada cambio | Cerrada |
| [#46](https://github.com/CAILLOU77/ligamx-api/issues/46) | #49 separa las jornadas dobles completas, con los límites de abajo | Cerrada |
| [#47](https://github.com/CAILLOU77/ligamx-api/issues/47) | #48 recupera el final válido | Cerrada |

### #46 con datos ficticios

Jornadas 1 (7 y 9 de agosto), 2 (14 y 16), 3 entre semana (18 y 19) y 4 (21 y 23).

| Jornada real | 1 | 2 | 3 | 4 |
|---|---|---|---|---|
| Antes, inferida solo por fecha | 1 | 2 | **2** | **3** |
| Después, inferida por fecha y equipos | 1 | 2 | 3 | 4 |

Límites: el número sigue siendo aproximado con partidos aplazados o calendarios
incompletos. Los partidos ya guardados conservan su número. Fechas, marcadores y
puntos no dependen de él.

## Efecto de #48 y reversión

- `sync.py` usa ESPN como fuente primaria. En ese flujo, #48 puede añadir o
  reemplazar filas de `player_match_stats` y completar `matches.referee` si está
  vacío. No cambia marcador ni estado. Estos solo pueden cambiar si alguien
  elige 365Scores como fuente primaria.
- Un final incompleto o con otros equipos no reemplaza la fila pendiente: se
  registra un aviso y el resto del lote continúa.
- **Reversión:** revertir #48 mediante un PR. Esto no deshace lo ya escrito. Para
  eso hace falta una copia de Neon anterior a la primera sincronización con #48,
  porque las filas no guardan fecha de escritura. No hay constancia de que exista.

## Sin verificar

- El SHA desplegado en Render y el contenido de la base de producción.
- La regularidad de la sincronización programada. La
  [del 01-01-2027 02:19 UTC](https://github.com/CAILLOU77/ligamx-api/actions/runs/53075011043)
  terminó bien con `52617e9`, anterior a #48. La ejecución por horario previa es
  del 01-12-2026 y falló. No se conoce la causa de ese intervalo sin ejecuciones.
- La primera sincronización programada con #48: al corte no había ninguna.
- Uso independiente del proyecto.
