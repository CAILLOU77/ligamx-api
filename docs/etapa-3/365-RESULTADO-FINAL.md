# 365Scores: resultado final frente a calendario atrasado

## Efecto al incorporarse a producción

**Este cambio sí puede modificar los datos que se obtengan al ejecutar el
código de `main`.** Si 365Scores da el mismo id pendiente/en vivo en calendario
y finalizado en resultados, se conserva el resultado final válido. En el sync
habitual basado en ESPN esto puede habilitar estadísticas de jugadores o
árbitro antes omitidos. Si se elige 365Scores como fuente primaria, también
pueden actualizarse estado y marcador.

`sync.yml` ejecuta `main` contra producción cada dos horas sin requerir un
despliegue de Render. Este trabajo **no hizo merge, no ejecutó ese flujo ni
backfill y no tocó producción, secretos o configuración remota**.

Preparado por **Viktor, asistente de IA, a solicitud del mantenedor**.
Incidencia real: [#47](https://github.com/CAILLOU77/ligamx-api/issues/47),
prioridad **media (P2)**. Se observó en datos inventados; no se afirma que haya
ocurrido en producción ni que Brandon haya revisado el parche.

## Diagnóstico y decisión

El adaptador acumulaba filas en un diccionario, recorriendo primero calendario
y después resultados. `if gid in matches: continue` descartaba cualquier segunda
fila del mismo encuentro, aunque aportara un resultado final válido.

La corrección mínima conserva la estrategia existente y añade una excepción:

| Fila conservada | Nueva fila, mismo id y torneo | Decisión |
| --- | --- | --- |
| Pendiente o en vivo | Final válida | Sustituir la fila por la final |
| Final válida | Pendiente o en vivo | Conservar la final |
| Final válida | Otra final | Conservar la primera; no resolver disputas entre finales |
| Cualquiera | Fila de otro torneo | No incorporarla al torneo solicitado |
| No finalizada | Final incompleta o con otros equipos | Conservar la pendiente, registrar un aviso y seguir con el lote |
| Ninguna | Final incompleta | Rechazar el lote; no inventar marcador |

Se reutilizan las validaciones de identidad, fecha, equipos y marcador antes
de asignar el resultado. La asignación sobre la misma clave del diccionario
mantiene la posición original del id: no se reordena ni duplica la salida.
No se cambia el emparejamiento entre proveedores ni la autoridad de ESPN.

Alternativa descartada: recorrer resultados primero. Ese cambio alteraría
innecesariamente el orden de todos los encuentros y la precedencia entre
filas que no tienen este defecto.

## Regresión comprobada antes y después

Se cambia la prueba de #44 que documentaba el comportamiento anterior por una
expectativa corregida y se añaden los casos inversos y de seguridad. El commit
`22696e7` contiene **solo pruebas** y aún reproduce el defecto.

```bash
python -m pytest tests/test_calidad_proveedores.py \
  -k 'resultado_final_supera or final_recuperado'
```

- **Antes, con código de #44:** 3 fallidas. Para el mismo id 9001, devuelve
  `('scheduled', None, None)` o `('live', None, None)` en vez de
  `('finished', 0, 0)`; el enriquecimiento no puede cargar sus detalles.
- **Después:** 3 aprobadas con las mismas entradas.
- La prueba de integración con SQLite carga 2 estadísticas de jugador y repite
  la operación sin duplicarlas. El `Match.id`, estado y marcador ESPN siguen
  intactos.
- Otras regresiones comprueban orden `[9001, 9002]`, no degradación de una final,
  dos finales distintas, separación por temporada y que una final inválida por
  marcador, fecha, equipo o cruce no sustituya la pendiente ni pierda el lote.

Todos los casos nuevos usan los JSON originales de #44 y el bloqueo de red de
su arnés. No hacen peticiones a proveedores ni requieren credenciales.

## Ajuste posterior

La primera versión (`b1a1048`) rechazaba todo el lote si la final de un partido
pendiente venía incompleta. Antes de #48 solo se ignoraba esa final, así que un
único dato defectuoso habría impedido actualizar árbitros y estadísticas. Ahora
se conserva la fila pendiente y se aprovecha el resto. También se descarta una
final cuyo cruce no coincide con el calendario.

## Verificación

Las cifras y los registros siguientes corresponden a `b1a1048`. El ajuste se
comprueba en el CI de #48.


- Suite completa: **618 aprobadas, 0 fallidas, 0 omitidas**, cobertura global
  con ramas **87.71 %**.
- Selección de proveedores: **130 aprobadas**.
- Ruff sin errores; mypy sin errores en **49 archivos**. Se recreó su caché
  incremental local tras un resultado inconsistente del entorno reutilizado;
  no se cambió configuración ni se suprimieron errores.
- Linux 7.3.4 x86_64, Python 3.12.16, PostgreSQL 15.20 y Redis 7.0.15
  exclusivamente locales; fecha de ejecución 2027-01-01 UTC.

La evidencia original de #44 se conserva como antecedente en
[`PROVEEDORES.md`](PROVEEDORES.md), no como cifra nueva de esta corrección.
Sus afirmaciones sobre el comportamiento anterior corresponden al commit
`32a63e0`, antes de este parche. El PR #44 permanece intacto y abierto.

Registros de la corrección:
[regresión antes](evidencia-365-final/antes.log),
[regresión después](evidencia-365-final/despues.log),
[selección de proveedores](evidencia-365-final/dirigidas.log),
[suite completa](evidencia-365-final/completa.log),
[Ruff](evidencia-365-final/ruff.log) y
[mypy](evidencia-365-final/mypy.log).

El archivo [ejecución](evidencia-365-final/ejecucion.json) fija el SHA probado,
entorno, servicios y resultados. Para repetir la suite completa se usan los
mismos comandos y destinos locales desechables descritos en
[`PROVEEDORES.md`](PROVEEDORES.md), con bases nuevas y sin conexión a recursos
compartidos.

No se modifican las exclusiones ni los mínimos de cobertura. La revisión
humana y la decisión de incorporar el cambio siguen pendientes.
