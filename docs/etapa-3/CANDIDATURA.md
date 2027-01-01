# Evidencias públicas para evaluar Liga MX API

**Corte de revisión:** 1 de enero de 2027 (UTC). Base leída:
[`7f31f22`](https://github.com/CAILLOU77/ligamx-api/tree/7f31f2206d768190ceacbd8aacc49e374a27442b).
Proyecto personal de Brandon Farid Leon Espinoza. Preparado por Viktor, asistente
de IA; no sustituye una revisión del mantenedor ni una evaluación de OpenAI.

## Recorrido para quien evalúa

1. **Reutilizar sin cuentas ni datos deportivos reales.**
   [Modo sintético](../MODO_SINTETICO.md) y
   [cliente ejecutable fuera del repositorio](PRUEBA_VOLUNTARIA.md).
   Sirve para desarrollar un cliente de estadísticas de fútbol en español:
   arrays de equipos, identificadores, estados y fechas, con una procedencia
   explícita. No acredita la exactitud ni los permisos de fuentes reales.
2. **Entender una decisión.** [Arquitectura de proveedores](../ARQUITECTURA.md)
   y [contrato UTC](../etapa-2/FECHAS-UTC.md): el modo sintético conserva las
   interfaces; `Z` hace explícito UTC sin cambiar el instante.
3. **Revisar pruebas, no solo afirmaciones.**
   [Regresión UTC](../../tests/test_fechas_utc_publicas.py),
   [ausencia de conexiones](../../scripts/probar_sin_red.py) y
   [cliente independiente](../../tests/test_cliente_sintetico.py).
   El [caso de rendimiento anterior](../etapa-1/cache.md) separa consultas SQL
   de latencia y de producción.
4. **Comprobar una ejecución concreta.**
   [Tests en la base](https://github.com/CAILLOU77/ligamx-api/actions/runs/53055399571)
   y [recorrido sin red en la base](https://github.com/CAILLOU77/ligamx-api/actions/runs/53055399554).
   Son antecedentes de la etapa 2, no resultados de esta propuesta.
   El [flujo vigente](https://github.com/CAILLOU77/ligamx-api/actions/workflows/tests.yml)
   permite localizar el SHA que se esté revisando; un badge verde de otra rama
   no prueba este PR.

La [licencia MIT](../../LICENSE) abarca código y documentación propios, no
datos o marcas de terceros ([NOTICE](../../NOTICE.md)). Hay
[README en inglés](../../README.en.md), [reglas de contribución](../../CONTRIBUTING.md)
y [política de seguridad](../../SECURITY.md).

## Decisiones y asistencia: PR 35 y 39

| Caso | Qué quedó preparado y comprobado por asistentes | Decisión y evidencia pública | Qué no demuestra |
|---|---|---|---|
| [#35: UTC explícito](https://github.com/CAILLOU77/ligamx-api/pull/35) | Viktor preparó normalización con `Z`, pruebas de endpoints raíz y `/v1`, nulos y cambio de año; el PR documenta comandos y resultados. | GitHub registra fusión bajo la cuenta `CAILLOU77` el 31-12-2026, commit `60000d3`. El cambio de contrato está advertido en el PR y en la guía UTC. | La identidad de la cuenta de fusión no demuestra quién leyó el código ni quién ejecutó las pruebas. La compatibilidad con Survivor allí fue revisión estática, no ejecución del bot. |
| [#39: modo sintético](https://github.com/CAILLOU77/ligamx-api/pull/39) | Viktor preparó adaptadores, escenario original, SQLite dedicada y controles offline/Swagger; el PR conserva métodos, alcance y limitaciones. | GitHub registra fusión bajo `CAILLOU77` el 31-12-2026, commit `7f31f22`. Se conservan las integraciones y el modo productivo predeterminado. | No prueba uso independiente, permiso de redistribuir datos de proveedores, revisión humana de cada línea ni funcionamiento real de todos los proveedores. |

**Declaración de Brandon, creador y mantenedor principal, autorizada para esta
documentación:**

> Soy el creador y mantenedor principal del proyecto Liga MX API. He dirigido
> su desarrollo, definido sus objetivos y funcionalidades, supervisado las
> mejoras, tomado decisiones técnicas, autorizado las integraciones y realizado
> despliegues manuales en Render. He utilizado herramientas de inteligencia
> artificial como Kiro, GitHub Copilot y Viktor bajo mi dirección y supervisión.
> Quiero que mi participación se describa de manera profesional, transparente
> y respaldada por evidencias, sin atribuirme revisiones manuales o pruebas que
> no haya realizado personalmente.

Los enlaces de #35 y #39 acreditan el contenido técnico y las fusiones bajo su
cuenta. La dirección de asistentes y los despliegues en Render se recogen como
**declaración del mantenedor**, no como una auditoría de Render ni como revisión
manual o ejecución personal de los tests. No se publica ni enlaza el chat privado.

Las revisiones automatizadas de Copilot son asistencia de IA, no un usuario
externo ni una aprobación humana. La
[declaración general de IA](../FUENTES.md#uso-de-asistentes-de-ia) sigue vigente.

## Registro fechado de señales públicas

Consulta del 01-01-2027 UTC, antes de abrir los PR de esta etapa. Son
observaciones puntuales, no métricas de personas activas.

| Referencia pública | Qué se observó | Qué acredita y límite |
|---|---|---|
| [Perfil](https://github.com/CAILLOU77) y [repositorio](https://github.com/CAILLOU77/ligamx-api) | Visibles sin iniciar sesión; licencia, guía EN, demo y contribución accesibles. 1 estrella y 0 forks. | Accesibilidad e interés puntual; una estrella no es un usuario, una organización ni una integración activa. |
| [Issues](https://github.com/CAILLOU77/ligamx-api/issues?q=is%3Aissue), primera consulta | **Dato histórico:** 0 issues, también al consultar los cerrados. Quedó desactualizado ese mismo día; ver la sección siguiente. | No había comentarios externos documentados por esta vía; no prueba ausencia universal de uso o de fallos. |
| [PR históricos](https://github.com/CAILLOU77/ligamx-api/pulls?q=is%3Apr+is%3Aclosed) | Los autores son `CAILLOU77` y Copilot (PR #3 y #8). No se identificaron contribuciones humanas independientes. | Actividad de mantenimiento y asistencia; no adopción externa ni revisión humana independiente. |
| [Releases](https://github.com/CAILLOU77/ligamx-api/releases) y [tags](https://github.com/CAILLOU77/ligamx-api/tags) | No se encontraron releases publicadas ni tags en la fecha de consulta. | Dato fechado: los enlaces muestran si después se publicó una versión. Una versión publicada no acredita uso externo. |
| [Cliente Survivor, SHA 59b723c](https://github.com/CAILLOU77/survivor-ligamx-bot/blob/59b723c88848283418531f187ade6cdb85407793/src/ligamx_api.py) | Código cliente que declara consumir este proyecto hermano y consulta calendario, resultados y otros endpoints. | Integración de **otro proyecto del mismo autor**; lectura de código, no prueba de una ejecución actual del bot ni usuario independiente. |
| [CI de la base](https://github.com/CAILLOU77/ligamx-api/actions/runs/53055399571) | Ejecución enlazada en el punto de partida. | Evidencia técnica de mantenimiento en ese SHA; las cifras anteriores no se atribuyen a una ejecución nueva. |
| Búsqueda web por `"CAILLOU77/ligamx-api"` el 01-01-2027 | No se identificó una referencia independiente verificable en los resultados revisados. Los resultados de proyectos de nombre similar no se cuentan. | Revisión limitada, no búsqueda exhaustiva. **Uso externo verificable: pendiente.** |

### Actualización de incidencias

Consulta del 01-01-2027, 01:56 UTC: **3 issues abiertos y ninguno cerrado**.

| Incidencia | Abierta (UTC) | Asunto | Origen |
|---|---|---|---|
| [#45](https://github.com/CAILLOU77/ligamx-api/issues/45) | 01-01-2027 00:24 | El paquete instalado no se había probado en macOS ni Windows | Interno |
| [#46](https://github.com/CAILLOU77/ligamx-api/issues/46) | 01-01-2027 00:24 | `week_number` puede ser incorrecto en jornadas dobles | Interno |
| [#47](https://github.com/CAILLOU77/ligamx-api/issues/47) | 01-01-2027 00:25 | Un calendario pendiente de 365Scores oculta el resultado final | Interno; corrección propuesta en [#48](https://github.com/CAILLOU77/ligamx-api/pull/48) |

Las tres figuran bajo la cuenta `CAILLOU77`. Las registró Viktor, asistente de
IA, a petición del mantenedor. Son **reportes internos**: no acreditan usuarios,
aportaciones externas ni adopción. El enlace de issues muestra el estado vigente.

**Después, el mismo 01-01-2027:** las tres quedaron cerradas al integrar
[#48](https://github.com/CAILLOU77/ligamx-api/pull/48),
[#49](https://github.com/CAILLOU77/ligamx-api/pull/49) y
[#50](https://github.com/CAILLOU77/ligamx-api/pull/50). Commits, pruebas y límites
están en el [registro de cierre](REGISTRO.md). La primera versión es
[v1.0.0](https://github.com/CAILLOU77/ligamx-api/releases/tag/v1.0.0).

No se fabricaron issues, pruebas de usuarios, estrellas, contactos, permisos ni
resultados. No se contactó a nadie. Una prueba puntual futura se registrará
como tal, separada de una integración en uso.

## Cómo añadir evidencia real sin inflarla

La [prueba voluntaria](PRUEBA_VOLUNTARIA.md) está preparada, **no realizada por
una persona externa**. Solo con autorización se invita a alguien. Si acepta,
se registran fecha, SHA, sistema, pasos, resultado, atasco y permiso para citar.
Si comunica un defecto reproducible, se enlazan diagnóstico, prioridad,
corrección y regresión antes/después. No abrir un issue vacío para completar
esta tabla.

La candidatura y el material de CV son privados: no forman parte del
repositorio. La selección depende de OpenAI. La calidad técnica y el
mantenimiento tienen evidencia; la adopción independiente sigue siendo la
principal limitación.
