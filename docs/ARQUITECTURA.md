# Arquitectura de proveedores y modo sintético

## Objetivo y frontera

Ejecutar las funcionalidades de la API con **datos originales, ficticios y
reproducibles**, sin acceso a internet después de instalar dependencias. No es
un espejo de Liga MX, una caché de proveedores ni una técnica para sortear sus
restricciones. Los nombres de rutas heredadas (`/365scores`, `/sofascore` e ids
`espn_*`) se mantienen por compatibilidad; en modo sintético **no identifican
el origen de los datos**.

El modo predeterminado sigue siendo `providers`: mismos proveedores, selección
`source=espn` en sync y mismas formas de respuesta. La corrección independiente
`fix/demo-sin-red` evita que el sync de la fuente `demo` ejecute enriquecimientos
externos. No vuelve independientes de internet las demás rutas del modo
predeterminado. El modo completo es **opt-in**: `LIGAMX_DATA_MODE=synthetic`.

## Antes: acoplamientos actuales

```mermaid
flowchart LR
  R[Routers de equipos, partidos, live y extras] --> E[Scrapers concretos]
  S[Sync: fuente principal] --> E
  S --> N[Enriquecimientos sin depender de source]
  N --> P[ESPN / 365Scores / SofaScore / RSS / TheSportsDB]
  E --> P
  E --> D[(BD)]
```

El `factory` original solo seleccionaba la fuente principal del sync. Los
routers y los enriquecimientos elegían proveedores directamente. Por eso un
sync `demo` podía terminar «bien» con la red caída, aunque intentara conectarse
21 veces contra cinco dominios: los errores de enriquecimiento se capturan.

## Ahora: puertos por responsabilidad, sin eliminar integraciones

```mermaid
flowchart LR
  R[Routers / SSE / sync / backfill] --> F[Registro de adaptadores por rol]
  C[Configuración validada] --> F
  F --> L[Adaptadores legacy: integraciones intactas]
  F --> A[Adaptadores locales sintéticos]
  L --> P[Proveedores externos actuales]
  A --> O[Escenario original versionado]
  O --> V[Verificación de propiedad de BD]
  V --> D[(SQLite dedicada)]
  R --> D
  X[Transporte HTTP] -. prohibido en synthetic .-> P
```

### Responsabilidades del código

| Módulo | Responsabilidad |
| --- | --- |
| `app/providers/config.py` | Modo, roles y prohibición de mezclar adaptadores reales y sintéticos. |
| `app/providers/__init__.py` | Registro cerrado de factories por rol; no importa módulos arbitrarios desde el entorno. |
| `app/providers/extras.py` | Fachada compatible para proveedores complementarios. |
| `app/providers/dataset.py` | Único escenario integral original: clubes, atletas, canchas, temporadas y datos derivados. |
| `app/providers/synthetic.py` | Proyecta ese escenario a cada contrato público existente. No reproduce payloads de proveedores. |
| `app/providers/storage.py` | Carga atómica de filas, marca de propiedad y rechazo de BD ajenas o mezcladas. |
| `app/providers/assets.py` | Video ilustrativo original embebido; no contiene imágenes de partidos reales. |
| `scripts/probar_sin_red.py` | Importa, arranca, carga y recorre todas las operaciones de OpenAPI después del corte de red. |

`get_scraper` conserva su interfaz pública e invoca el registro para las fuentes
reales. Los nombres `ESPNRequestsScraper` y `Scores365Scraper` en los consumidores
son factories de compatibilidad; sus implementaciones legacy no se modifican.
El puerto `aggregate_snapshot` también extrae del servicio la URL del resumen
legacy; una fuente nueva puede implementar `get_aggregate_snapshot(event_id)`
sin ejecutar HTTP a ESPN. La referencia directa a la clase ESPN en sync se conserva **solo** para comprobar
si el adaptador legacy admite el detalle estricto mediante `isinstance`.

## Contrato de adaptador

El puerto es Python síncrono; los métodos devuelven listas/diccionarios con los
mismos campos que consume hoy cada router o servicio. Las fechas internas son
`datetime` UTC sin zona, según el almacenamiento existente; FastAPI conserva
su serialización actual. No se cambia un listado por un objeto envolvente para
etiquetar datos. Los métodos pueden recibir los argumentos opcionales ya
existentes (`limit`, año, categoría, modo estricto).

| Rol | Operaciones requeridas |
| --- | --- |
| `espn` | `source_name`, `get_teams`, `get_stadiums`, `get_players`, `get_matches`, `get_standings`, `get_live_matches`, `get_matches_by_date`, `get_match_stats`, `get_match_events`, `get_match_cards`, `get_match_lineups`, `get_match_live`, `get_team_season_stats`. |
| `365scores` | Datos base y de partido, `get_match_info`, `get_match_lineups`, `get_probable_lineup`, `get_match_events`, `get_match_cards`, `get_match_player_stats`, `get_player_season_leaders`, `get_team_season_leaders`, `get_news`, `get_goalkeepers`, `get_match_shots`, `get_match_top_performers`, `get_match_heatmaps`, `get_transfers`. |
| `sofascore` | `get_events`, `get_match_details`, `get_match_incidents`, `get_lineups`, `get_player_stats`. |
| `extras` | `get_highlights`, `get_upcoming_events`, `get_team_assets`, `get_team_assets_by_espn`. TheSportsDB y su fallback Scorebat siguen dentro del adaptador legacy de este rol. |
| `news` | `fetch_news(limit=...)`. El adaptador legacy conserva sus feeds RSS. El feed 365Scores sigue separado en su propio rol. |

Reglas para implementaciones nuevas:

1. No hacer I/O al importar o construir un adaptador; hacerlo en sus métodos.
2. Entregar datos normalizados, con ids estables y procedencia verificable. Un
   resultado vacío no debe simular una descarga íntegra cuando hubo un error.
3. Reutilizar `InvalidSourceData` y las reglas de integridad de sync; no escribir
   desde un adaptador ni borrar filas por una caída de la fuente.
4. Respetar autorizaciones, licencias, cuotas, 403, 429 y `Retry-After`. Ningún
   adaptador introduce evasión de bloqueos, cookies ajenas ni rotación de IP.
5. Añadir pruebas de contrato con fixtures permitidas y propias, sin secretos ni
   payloads redistribuidos sin permiso. Probar fallos y conservación de datos.

El agregado histórico conserva su snapshot de compatibilidad ya validado:
`boxscore.teams` (dos equipos con `team.displayName` y lista `statistics` de
`name`/`displayValue`) y `keyEvents` (tipo, equipo, reloj y participantes con
ids/nombres). Se valida integridad y número de goles antes de escribir. No es
un payload que haya que copiar de un proveedor: una fuente autorizada debe
proyectar sus datos permitidos a esos campos en `get_aggregate_snapshot`. Se
mantiene este parser legado para no cambiar los resultados productivos; su
migración a otro modelo canónico sería otro cambio con pruebas y autorización.
Synthetic persiste directamente sus agregados propios del mismo escenario y
no usa ese resumen legacy.

Estos son contratos de compatibilidad **por rol**, no una promesa de que los
esquemas externos de los proveedores sean iguales entre sí. Las pruebas del
modo predeterminado y las del escenario local ejercitan ambos caminos.

## Configuración

Las variables se fijan **antes de importar o arrancar** la aplicación. Cambiar
el entorno de un proceso ya iniciado no es un mecanismo admitido de cambio de
modo. Los nombres y valores distinguen mayúsculas/minúsculas.

| Variable | Sin definir | Modo sintético | Regla |
| --- | --- | --- | --- |
| `LIGAMX_DATA_MODE` | `providers` | `synthetic` | Otro valor falla; nunca hay fallback silencioso. |
| `LIGAMX_PROVIDER_ESPN` | `legacy` | `synthetic` | Rol ESPN. |
| `LIGAMX_PROVIDER_365SCORES` | `legacy` | `synthetic` | Rol 365Scores. |
| `LIGAMX_PROVIDER_SOFASCORE` | `legacy` | `synthetic` | Rol SofaScore. |
| `LIGAMX_PROVIDER_EXTRAS` | `legacy` | `synthetic` | TheSportsDB/Scorebat. |
| `LIGAMX_PROVIDER_NEWS` | `legacy` | `synthetic` | RSS. |
| `DATABASE_URL` | `sqlite:///./ligamx.db` | `sqlite:///./synthetic.db` | En synthetic solo se acepta SQLite local; si se indica una BD, debe estar vacía o pertenecer al mismo escenario. |
| `REDIS_URL` | Comportamiento actual | Se ignora | Se usa caché en memoria, sin crear cliente Redis. |
| `RUN_SCHEDULER` | Comportamiento actual (`false`) | Debe ser `false` | `true` aborta antes de arrancar. |
| `SYNC_API_KEY` | Comportamiento actual | Clave local elegida por quien ejecuta | Las escrituras no pierden autenticación. |
| `RATE_LIMIT_ENABLED` | Comportamiento actual | Recomendado `false` solo para la prueba exhaustiva | El modo no desactiva seguridad de forma implícita. |

Con `synthetic`, **todos** los roles son locales; cualquier override legacy se
rechaza. Con `providers`, usar `synthetic` en un solo rol se rechaza: para datos
propios hay que elegir el modo completo y otra BD. Un nombre no registrado
produce un error, no activa otro proveedor. No hay variables nuevas necesarias
para producción ni cambios en `sync.yml` o `render.yaml`.

### Etiqueta de procedencia sin romper contratos

Todas las respuestas HTTP del modo propio, incluso SSE y errores manejados,
incluyen `X-Data-Source: synthetic` y
`X-Synthetic-Dataset: liga-imaginaria-v1`. `/health` añade `data_source`,
`dataset` y `fictional`. La descripción de OpenAPI anuncia el modo. En
`providers`, estas cabeceras/campos nuevos no aparecen. Los arrays siguen siendo
arrays, los campos y rutas existentes no se renombran.

## Escenario y almacenamiento

El escenario `liga-imaginaria-v1` contiene 10 clubes, 120 atletas, 10 canchas,
dos temporadas (Clausura y Apertura 2099), 102 partidos y las tablas, eventos,
alineaciones, estadísticas colectivas/individuales, noticias y momios derivados.
Hay partidos finalizados, uno en vivo y uno programado, además de series de
cuartos, semifinal y final. No se toma la fecha del equipo para generar datos:
el conjunto es idéntico en cada carga. Ningún nombre de club, atleta o cancha
procede de una integración. No hay escudos, fotos ni marcas deportivas reales.

La marca `_ligamx_synthetic` se crea **solo** en una BD sintética. Antes de crear
tablas o insertar se comprueba que no haya datos ajenos. En cargas posteriores
se verifican tablas, ids y contenido contra el escenario, incluidos campos de
imágenes que deben estar vacíos. Una BD no marcada, incompleta o mezclada se
rechaza; no se vacía, adopta ni migra automáticamente. Ni siquiera se escribe
un log de error en una BD rechazada.

Las escrituras autenticadas revalidan propiedad: los momios solo admiten clubes
ficticios y `source=synthetic`; el enlace manual solo ids de atletas del
escenario. Se permiten nuevos snapshots propios y enlaces manuales propios;
no se sustituyen al repetir la carga. La marca es una protección operativa
contra mezclas accidentales, **no** una defensa contra un operador malicioso
que controle el archivo SQLite y el código. Una actualización de versión del
escenario requiere otro archivo, no la sobreescritura del anterior.

### Reutilización de `examples/cargar_datos.py`

Es el punto de entrada para ambas guías: con `LIGAMX_DATA_MODE=synthetic` carga
el escenario integral de `app/providers/dataset.py`. Sin la variable conserva
el fixture mínimo publicado en `docs/CONSUMO.md` (tres equipos y cuatro
partidos). Se conserva **solo** para no romper sus ejemplos JSON ya probados y
el quick start de Etapa 2: no es una alternativa para demostrar toda la API.
El antiguo scraper `demo`, también preservado por compatibilidad, tampoco es
el modo integral. Cualquier futura retirada del fixture mínimo debe actualizar
los ejemplos y sus pruebas en una PR autorizada, no introducir otro dataset.

## Incorporar un proveedor autorizado (diseño, no implementación)

La investigación de permisos y alternativas vive en el trabajo separado
`docs/PROVEEDORES.md`. No se presume que una API accesible permita scraping o
redistribución. Antes de añadir una fuente:

1. Obtener autorización/licencia aplicable para acceso, almacenamiento,
   demostración y redistribución; registrar términos, atribución y límites.
2. Elegir el rol y crear, por ejemplo,
   `app/providers/proveedor_autorizado.py`, implementando su contrato. El ejemplo
   es un nombre de diseño: **esta PR no implementa ni habilita ese proveedor**.
3. Añadir una factory explícita a `REGISTRY[rol]["autorizado"]`, con módulo y
   constructor de código revisado. No aceptar un import desde una variable.
   Para el rol principal, implementar también `get_aggregate_snapshot` con el
   snapshot de compatibilidad anterior si debe alimentar agregados históricos;
   no delegar al transporte ESPN de fallback.
4. Probar el contrato y las degradaciones con datos redistribuibles. Las pruebas
   de todos los roles deben seguir funcionando en synthetic y sin credenciales.
5. Seleccionarlo de forma explícita con `LIGAMX_PROVIDER_<ROL>=autorizado` en una
   instancia de pruebas **providers**, con BD no productiva. El modo sintético
   no debe cambiar ni permitir mezclarlo con el escenario.
6. Solo después de revisión y autorización de Brandon se puede cambiar una
   configuración o valor predeterminado de producción. Conservar la selección
   anterior para rollback y documentar atribución, coste y retención.

## Prueba reproducible y rutas

La guía ejecutable está en [MODO_SINTETICO.md](MODO_SINTETICO.md).
`python scripts/probar_sin_red.py --kernel --output prueba-sin-red.json` (Linux)
bloquea por seccomp la creación de sockets IPv4/IPv6 **antes** de importar la
app. Añade contadores HTTP, DNS y connect para detectar intentos capturados por
código de enriquecimiento; un status 200 por sí solo no prueba ausencia de red.
El recorrido usa SQLite nueva, auth local, los dos prefijos y SSE finito, y
comprueba que JS/CSS de Swagger se sirven localmente. La CI añade el gate
`Modo sintético sin red` con el inventario por ruta como artefacto. Además,
`scripts/probar_swagger_sin_red.py` abre Chromium con las salidas externas
bloqueadas y usa los controles reales «Try it out» y «Execute» de `/health`;
esto detecta assets presentes pero incompatibles con la versión de OpenAPI.
Playwright/Chromium son herramientas opcionales de CI, no dependencias runtime.

La prueba cubre las 217 operaciones del catálogo OpenAPI actual (109 sin
prefijo y 108 bajo `/v1`; `/version` solo existe sin prefijo). Una ruta añadida
se incorpora automáticamente al recorrido; parámetros nuevos no reconocidos
hacen fallar la prueba para exigir un caso, no se omiten.

### Límites explícitos

- No hay rutas documentadas excluidas de la prueba offline. Para backfill el
  escenario solo permite sus dos temporadas de 2099; otro año devuelve 422
  por ausencia de datos propios, no consulta una fuente.
- SSE transmite un snapshot estático y keepalives: no simula un partido que
  avanza de verdad. Los estados y fechas son pedagógicos, no un calendario
  deportivo real ni una temporada oficial.
- `/matches/today` requiere `date=2099-12-15` para mostrar el partido vivo del
  escenario. Los filtros temporales de BD conservan su reloj del sistema;
  pueden devolver vacío según fecha/filtros. No se altera el reloj productivo.
- La Liguilla contiene series ilustrativas, no un torneo completo con todas sus
  llaves. El bracket conserva el formato de la API y las diez posiciones.
- xG, tiros, heatmaps, ratings, transferencias, momios y video son muestras
  inventadas, no métricas validadas, recomendaciones financieras ni videos de
  Liga MX. El video es un rótulo original de demostración de un segundo.
- Las categorías de líderes propias son goles y asistencias; otras categorías
  se responden con lista vacía. No se finge una cobertura que no existe.
- No se prueban acceso, permisos, disponibilidad ni resultados actuales de
  proveedores reales. No se cambian sus límites ni se intenta evadirlos.
- `/docs` sirve Swagger local; `/redoc` redirige a esa documentación offline.
  Este cambio solo aplica a synthetic. La instalación debe completarse **antes**
  del corte, incluido `swagger-ui-py`; no requiere Node, Redis o PostgreSQL.

## Despliegue y reversión: requieren autorización de Brandon

Esta PR y `fix/demo-sin-red` se preparan para revisión, **no se fusionan**. El
workflow productivo `sync.yml` ejecuta main contra la BD real cada dos horas:
fusionar código ya cambia producción aunque Render no despliegue.

Orden que Brandon debe autorizar expresamente:

1. Revisar los resultados de CI y el artefacto por ruta; resolver comentarios.
2. Autorizar la fusión de la corrección pequeña y después del modo integral.
3. Probar en instancia aislada con SQLite nueva, sin secretos productivos.
4. Para mantener producción igual, **no definir las variables nuevas**. Verificar
   que la configuración existente de fuentes, sync y BD permanece intacta.
5. Si desea desplegar el servicio, Brandon decide y ejecuta Manual Deploy de
   Render; este trabajo no tiene acceso a ese control ni lo ha usado.

Rollback, también sujeto a su autorización: revertir los commits mediante PR
(o volver la selección explícita de un futuro adaptador al anterior), validar
CI y, si cambió el servicio, autorizar su despliegue. Para abandonar una demo,
detener el proceso y quitar las variables **antes de usar otra BD**. Nunca
apuntar providers al archivo propio ni synthetic a la BD real. El archivo
sintético es descartable, pero solo su propietario decide borrarlo. Este cambio
no requiere migraciones ni modificaciones en la BD productiva.
