# Auditoría de proveedores deportivos

**Lectura de fuentes: 31 de diciembre de 2026, UTC.** Inventario técnico contrastado
con `main`, commit [`b97f4489db0f96cb397ed5f62f25401e65ee4703`](https://github.com/CAILLOU77/ligamx-api/commit/b97f4489db0f96cb397ed5f62f25401e65ee4703).
Las fechas de actualización de los documentos no son las fechas de lectura.

Es una auditoría técnica documental, **no asesoría legal** ni un dictamen sobre
excepciones legales, exigibilidad contractual o titularidad de cada dato.
No se contactó a proveedores, compró un plan, retiró una integración ni modificó
producción. La licencia del código **no concede derechos sobre datos ajenos**.

## Resultado y calendario oficial

**Se verificó la publicación del calendario Apertura 2026 en la cuenta verificada
de Liga MX en X y un PDF externo idéntico al del repositorio.** No se verificó una
página de ese calendario que respondiera en `ligamx.net` o `fmf.mx`.
Se abrieron estos sitios en navegador normal, sin proxy ni evasión:

| URL oficial abierta | Fecha | HTTP / resultado observado | Qué acredita | Estado |
|---|---|---|---|---|
| [Liga MX, portada](https://ligamx.net/) | 2026-12-31 | Timeout de navegación a los 20 s; **sin estado HTTP verificable** | No se pudo leer el sitio; no demuestra que el calendario no exista | pendiente |
| [Liga MX, ruta de calendario](https://ligamx.net/cancha/calendario) | 2026-12-31 | Timeout a los 20 s; **sin estado HTTP verificable** | Ruta intentada, no validada como calendario de ese torneo | pendiente |
| [FMF, portada](https://fmf.mx/) | 2026-12-31 | **200**; se abrió también su navegación | Cita exacta del bloque de calendario: «SELECCIONES NACIONALES CALENDARIO». No es el calendario de Liga MX | pendiente |
| [Liga BBVA MX, publicación en X](https://x.com/LigaBBVAMX/status/2064526630467338490) | 2026-12-31 | **200**, texto visible tras la carga normal; botón «Verified account», `@LigaBBVAMX` | «🚨 OFICIAL», «Calendario del Torneo #Apertura2026. 📅», «#LaLigaDeLaAfición»; fecha visible 9-jun-2026, dos medios adjuntos | pendiente de derechos de reproducción; **enlace de anuncio verificado** |
| [Ficha de la app de Liga MX](https://play.google.com/store/apps/details?id=com.ligamx.app&hl=es_MX) | 2026-12-31 | **200** | Desarrollador «Federación Mexicana de Fútbol Asociación A.C.» y «App oficial de la Liga BBVA MX»; no muestra en la ficha el calendario específico | pendiente como sustituto del calendario |
| [PDF en CDN](https://d1ezr1jf3kzw59.cloudfront.net/docs/publicaciones/ligamx/2026-2027/1/calendario-liga-mx-torneo-apertura-2026.pdf) | 2026-12-31 | **200**, 2.079.819 bytes; se descargó solo para comprobar identidad y texto | Texto extraído: «J1», «16, 17, 18 DE JULIO», «J2», «21, 24, 25, 26 DE JULIO»; mismo SHA-256 que la copia del repo | pendiente de permiso para redistribuir; **enlace al archivo verificado** |

Las búsquedas en `ligamx.net` y `fmf.mx` no localizaron una página de Apertura 2026
verificable en esos dominios. Los resultados de un buscador no se usaron como si
fueran lecturas de la página. No se confundió un calendario de 2025, un reglamento
2026–2027 ni el calendario de selecciones con el solicitado.

**Mejor enlace de procedencia oficial directamente visible:** la publicación de
`@LigaBBVAMX` en X, no la portada FMF ni la ficha de la app.
**Enlace directo al archivo:** el PDF del CDN, sin alojar otra copia en el repo.
Su hash y el de la copia existente al comprobarlo fueron
`9a0d99c89151881b336be6c7731d175ed4abd35b36f0250c07a3dc82061e514f`.
Que ese servidor CDN sea gestionado por Liga MX es **inferencia de procedencia**,
no prueba de propiedad del host: la ruta dice `publicaciones/ligamx` y la
[página TUDN que cita FUENTES.md](https://www.tudn.com/futbol/liga-mx/liga-mx-revela-calendario-apertura-2026)
lo enlaza como calendario completo. Esa página de un medio no sustituye la
verificación oficial de X ni concede derechos. El hash acredita identidad de
archivos, **no** licencia, exactitud deportiva ni titularidad. No se transcribieron
los medios adjuntos de X ni se instalaron aplicaciones.

### Veredicto por proveedor actualmente integrado

El estado califica **el uso concreto de ligamx-api**, no cualquier uso posible del
servicio. La consulta, el almacenamiento y la redistribución se desglosan más abajo.

| Proveedor | Veredicto para la API pública actual | Evidencia decisiva / límite |
|---|---|---|
| ESPN JSON | **pendiente** de confirmar aplicabilidad a los dos hosts y autorización específica. El uso automatizado para construir bases y redistribuir es **prohibido por los términos** LATAM si estos resultan aplicables | D1–D5: texto español LATAM incluye ESPN y prohíbe extracción/DB sin permiso escrito; no nombra los hosts. No se toma el acceso técnico como licencia |
| 365Scores | **pendiente**; términos generales incompatibles con prestar servicios a terceros sin autorización | C1–C4: términos oficiales legibles en su iframe; no se encontró concesión para `webws.365scores.com` |
| TheSportsDB | **permitido con límites** para desarrollo/pruebas y almacenamiento conforme al plan; **pendiente** para key `3` en producción y redistribución mediante esta API | T1–T8: documentación actual anuncia `123`, foro histórico llama `3` clave de prueba; imágenes y API pública requieren análisis separado |
| SofaScore | **pendiente**; no hay autorización verificada | S1–S2: términos inaccesibles por captcha; FAQ oficial no ofrece datos como endpoints API |
| Google Noticias RSS | **pendiente** | G1–G2: condiciones oficiales antiguas restrictivas; no se verificó licencia moderna de redistribución del feed actual ni derechos de cada editor |
| ESPN México RSS | **pendiente** para almacenar y redistribuir por ligamx-api | R1 y D1–D5: permiso limitado de **visualización** en ESPN.com; aplicación al feed regional y sublicencia JSON no confirmadas |
| ScoreBat | **pendiente** | B1: términos y documentación bloqueados por verificación humana; no se comprobó licencia para v3 |

**No queda acreditada una autorización integral para servir los datos actuales de
todos los proveedores a terceros.** `pendiente` no significa permitido, ni prueba
por sí solo que el uso sea ilegal. No se autorizan cambios de producción desde
este documento. Cualquier decisión de pausar, sustituir o retirar una fuente debe
ser aprobada por el titular; no se implementan formas de sortear restricciones.

## Método y significado de los estados

- **permitido:** existe una concesión que cubre el uso descrito, con el alcance
  expresamente indicado; no garantiza derechos ajenos que el proveedor no controle.
- **permitido con límites:** existe una concesión condicionada por plan, propósito,
  atribución, derechos de terceros o límites de acceso.
- **prohibido por los términos:** el texto leído prohíbe el comportamiento indicado,
  salvo autorización aparte o una excepción legal aplicable no evaluada aquí.
- **pendiente:** evidencia insuficiente, aplicación al endpoint no confirmada,
  licencia de redistribución no encontrada o página inaccesible.

**Texto observado** y **aplicación/inferencia** se distinguen en cada apartado.
Las citas son fragmentos exactos cortos, no traducciones presentadas como originales.
Cada identificador de evidencia remite a URL oficial, fecha y cita; las matrices
de endpoints remiten a esos identificadores para no repetir cláusulas completas.
Cuando una página no pudo leerse, no hay cita contractual: se registra el error
o el texto de la barrera, sin inventar contenido. No se utilizaron proxies,
resolución de captchas ni archivos históricos como si fueran términos vigentes.

Se revisaron las URL y llamadas construidas en `app/scrapers/`, sus consumidores
en `app/routers/` y la persistencia en `app/services/sync_service.py`. Los endpoints
deportivos de las tablas son **inventario del código**, no una afirmación de
haberlos ejecutado durante esta auditoría. No se descargó una nueva base deportiva.
Una respuesta 200, una clave pública, no exigir autenticación o no aparecer en
`robots.txt` no se consideran una licencia.

### Evidencia técnica del inventario

Fuentes oficiales del propio proyecto, leídas el **2026-12-31** en el commit arriba
indicado. Los enlaces son inmutables, no dependen de cambios posteriores de `main`.

| ID | Código leído y cita exacta corta | Qué acredita |
|---|---|---|
| I1 | [ESPN](https://github.com/CAILLOU77/ligamx-api/blob/b97f4489db0f96cb397ed5f62f25401e65ee4703/app/scrapers/espn_requests_scraper.py): `https://site.api.espn.com/apis/site/v2/sports/soccer/mex.1/teams` | Familias JSON de ESPN y parámetros de región/idioma |
| I2 | [365Scores](https://github.com/CAILLOU77/ligamx-api/blob/b97f4489db0f96cb397ed5f62f25401e65ee4703/app/scrapers/scores365_scraper.py): `BASE = "https://webws.365scores.com/web"` | Rutas construidas, competencia `141`, parámetros comunes y campos extraídos |
| I3 | [Extras](https://github.com/CAILLOU77/ligamx-api/blob/b97f4489db0f96cb397ed5f62f25401e65ee4703/app/scrapers/extras_scraper.py): `THESPORTSDB_KEY = "3"` | Uso real de `/3`, liga `4350`, tres endpoints TSDB y respaldo ScoreBat |
| I4 | [SofaScore](https://github.com/CAILLOU77/ligamx-api/blob/b97f4489db0f96cb397ed5f62f25401e65ee4703/app/scrapers/sofascore_scraper.py): `TOURNAMENT_ID = 11621`, `SEASON_ID = 96191` | Eventos por jornada, detalle, incidentes y alineaciones; **no** consulta standings |
| I5 | [RSS](https://github.com/CAILLOU77/ligamx-api/blob/b97f4489db0f96cb397ed5f62f25401e65ee4703/app/scrapers/news_scraper.py): `"description": _clean(entry.get("summary", ""))[:500] or title` | Dos búsquedas Google y feed ESPN México; títulos, enlaces, resúmenes y miniaturas |
| I6 | [Sincronización](https://github.com/CAILLOU77/ligamx-api/blob/b97f4489db0f96cb397ed5f62f25401e65ee4703/app/services/sync_service.py): `team.logo_url = a["badge"]` | Además de fundación/capacidad, TSDB **puede persistir la URL de escudo** si falta; también se persisten datos ESPN, 365Scores, noticias e IDs SofaScore |
| I7 | [Routers](https://github.com/CAILLOU77/ligamx-api/tree/b97f4489db0f96cb397ed5f62f25401e65ee4703/app/routers), por ejemplo [extras](https://github.com/CAILLOU77/ligamx-api/blob/b97f4489db0f96cb397ed5f62f25401e65ee4703/app/routers/extras.py): `return extras_scraper.get_highlights()` | Exposición pública de resultados; las familias de rutas se detallan abajo |

En las matrices, **BD** es persistencia; **caché** también es almacenamiento, aunque
temporal. «Sin BD» no significa que no se reproduzca contenido en memoria/caché.
Se guardan o devuelven **URL** de imágenes/videos, no sus archivos multimedia en
estos scrapers. Eso no prueba permiso para mostrarlos, enlazarlos automáticamente
desde una app, descargarlos o permitir su reuso a clientes.

## ESPN y Disney: versión latinoamericana y aplicación a hosts JSON

### Evidencia oficial leída

Todas estas lecturas se hicieron el **2026-12-31**. D1–D4 provienen de la misma
[versión española de Latinoamérica](https://disneytermsofuse.com/spanish-latin-american/),
HTTP **200**, encabezado «Ultima actualización: mayo 2024». No se sustituyó esta
lectura por los términos de Estados Unidos.

| ID | Texto observado, cita exacta corta | Uso que limita / estado |
|---|---|---|
| D1 | [Definición de servicios](https://disneytermsofuse.com/spanish-latin-american/): «en cualquier medio, formato o canal»; «pertenecientes a las marcas Disney, ABC, ESPN» | Definición amplia que **incluye ESPN**. Inferencia: un servicio JSON de ESPN puede quedar comprendido; no identifica hosts |
| D2 | [Alcance y condiciones específicas](https://disneytermsofuse.com/spanish-latin-american/): «en el sitio en el cual estos Términos son publicados»; «cualesquiera términos y condiciones complementarios específicos prevalecerán sobre estos Términos» | Aplicación contractual a cada API **pendiente**; debe comprobarse incorporación y cualquier contrato/licencia complementaria |
| D3 | [Uso y licencia](https://disneytermsofuse.com/spanish-latin-american/): «Los Servicios Disney son para su uso personal y no comercial»; «sin derecho a reproducir, distribuir, comunicar al público, poner a disposición del público o transformar cualquier Servicio de Disney» | Redistribución fuera de concesión específica: **prohibido por los términos**, si aplican |
| D4 | [Restricciones de extracción](https://disneytermsofuse.com/spanish-latin-american/): «extracción de datos, o web scraping»; «compilar, construir, crear, o contribuir a la recolección de datos, conjunto de datos o base de datos»; «sin nuestra autorización expresa por escrito» | Extracción para construir DB sin permiso escrito: **prohibido por los términos**, si aplican. La excepción allí descrita de spiders de buscadores públicos no es una autorización para esta API |
| D5 | [ESPN México](https://www.espn.com.mx/), HTTP **200**: enlace de pie «Terms of Use» a [English – United States](https://disneytermsofuse.com/english/) | Se comprobó el enlace real regional: **apunta a EE. UU.**, no acredita por sí solo incorporación de LATAM a ambos hosts |

**Separación entre texto e inferencia.** Los términos LATAM definen servicios de
ESPN en cualquier medio e incluyen sus elementos; esa amplitud hace razonable
considerar comprendida una API JSON de ESPN. **No dicen literalmente**
`site.api.espn.com` ni `sports.core.api.espn.com`, no contienen una autorización de
API pública y la lectura no verificó un contrato particular ni la incorporación
de estos términos en las respuestas de esos hosts. El enlace regional observado
a la versión estadounidense añade incertidumbre territorial; el documento LATAM
no contiene una sección específica titulada México. Por ello **la aplicación
contractual exacta a esos hosts permanece pendiente**, no se afirma como hecho
resuelto ni se interpreta la incertidumbre como permiso.

La prohibición leída no se limita a descargar páginas HTML ni depende de que haya
un bloqueo técnico: menciona extracción, datasets y bases. Por tanto, **si rige**,
afecta a la sincronización automatizada, la BD histórica y la exposición a terceros,
no solo al scraping de noticias. Se requiere confirmación escrita del proveedor
para el uso completo y, si es preciso, revisión jurídica en México.

### Endpoints reales ESPN

Fuente técnica I1/I6/I7, lectura **2026-12-31**. Para abreviar:
**ES** = `https://site.api.espn.com`; **EC** = `https://sports.core.api.espn.com`.
Las citas técnicas son las rutas literales o sus segmentos en I1.
Cada fila aplica D1–D5: no se encontró excepción por endpoint.

| Endpoint oficial construido por el código | Uso y salida de ligamx-api | Consulta | Almacenamiento | Redistribución | Evidencia |
|---|---|---|---|---|---|
| ES `/apis/site/v2/sports/soccer/mex.1/teams`, `region=mx&lang=es` | Equipos/estadios; BD y rutas `/teams`, perfiles y agregados | pendiente | pendiente | pendiente | I1, I6–I7, D1–D5 |
| ES `/apis/v2/sports/soccer/mex.1/standings`, `region=mx&lang=es` | Tabla de posiciones; BD y `/standings` | pendiente | pendiente | pendiente | I1, I6–I7, D1–D5 |
| ES `/apis/site/v2/sports/soccer/mex.1/teams/{tid}/roster`, `region=mx&lang=es` | Plantillas/jugadores, URL de fotos/banderas; BD y rutas de jugadores/equipos | pendiente | pendiente | pendiente | I1, I6–I7, D1–D5 |
| ES `/apis/site/v2/sports/soccer/mex.1/scoreboard`, `region=mx&lang=es&dates=…` | `YYYYMM` con `limit=500` para calendario; día actual o fecha solicitada para vivo y `/matches/today`/`/matches/live`, `/live/stream`; partidos en BD y respuestas/caché | pendiente | pendiente | pendiente | I1, I6–I7, D1–D5 |
| ES `/apis/site/v2/sports/soccer/mex.1/summary?event={event_id}` | Estadísticas, alineaciones, eventos/tarjetas y marcador; BD, caché y `/matches/{id}/stats`, `/lineups`, `/events`, `/cards`, `/full`; también `sync_all_stats.py` | pendiente | pendiente | pendiente | I1, I6–I7, D1–D5 |
| EC `/v2/sports/soccer/leagues/mex.1/seasons/{year}/types/1/teams/{team_id}/statistics` | `/teams/{team_id}/season-stats`; respuesta y caché, sin persistencia específica identificada de esa respuesta | pendiente | pendiente | pendiente | I1, I7, D1–D5 |

**Las tres columnas pendientes no neutralizan D3/D4:** falta resolver el vínculo
contractual y el permiso particular, mientras que las conductas automatizadas/DB
y de redistribución descritas están expresamente restringidas en el texto LATAM.

## 365Scores

### Evidencia oficial leída

**Lectura 2026-12-31.** Se abrió la [página oficial de términos](https://www.365scores.com/pages/terms)
y se leyó el documento que **esa misma página incorpora en un iframe**, no una
copia de terceros. Título «365SCORES TERMS AND CONDITIONS», fecha declarada
«Last updated on December 7, 2026».
[Documento incrustado](https://docs.google.com/document/d/e/2PACX-1vTdJhTVVDaozuy-6wbD6Ln9ixQmZfG9uD2zUxIdTOaAGOZrnNQ9kfPEwtj5ZdWMx5K6i4LKJmIEUkxn/pub?embedded=true).

| ID | Cita exacta corta de esos términos oficiales | Estado del comportamiento descrito |
|---|---|---|
| C1 | §4.4: “You must not use the Services to provide services to third parties;” | **prohibido por los términos**, salvo autorización/excepción aplicable contemplada por el documento |
| C2 | §5: “The Services are not intended for your commercial use, or any other non-personal use.” | **prohibido por los términos** para uso comercial/no personal no autorizado |
| C3 | §9.1: “may not be used without express written permission from us, other than for attribution.” | **pendiente** de permiso para contenido protegido; incluye datos/imágenes en su definición de Content |
| C4 | §9.3: “you have no right to modify, edit, copy, reproduce, create derivative works of” | **prohibido por los términos** fuera de lo expresamente permitido o de excepciones aplicables |

**Aplicación/inferencia:** una API que presta a terceros servicios basados en sus
datos presenta una incompatibilidad directa con C1/C2. No se encontró una licencia
específica para `webws.365scores.com` ni prueba de que un contrato separado autorice
a este proyecto. Se mantiene **pendiente** el permiso concreto de los endpoints,
sin afirmar que no pueda existir tal contrato. Una suscripción de consumidor no
se presume suficiente para almacenamiento o redistribución.

### Endpoints reales 365Scores

Base **`https://webws.365scores.com/web`**, competencia **`141`**. I2/I6/I7, lectura
**2026-12-31**; parámetros comunes literales:
`appTypeId=5`, `langId=29`, `timezoneName=America/Mexico_City`.
Todas las filas remiten a C1–C4 y a la página oficial anterior.

| Ruta y parámetro | Uso comprobado en el código | Consulta | Almacenamiento | Redistribución |
|---|---|---|---|---|
| `/standings/?competitions=141` | Equipos/tabla/estadios; sincronización y `/365scores/standings`, `/365scores/teams`; BD y caché | pendiente | pendiente | pendiente |
| `/games/results/?competitions=141` | Partidos y sedes; BD/cruces y `/365scores/matches`; caché | pendiente | pendiente | pendiente |
| `/games/fixtures/?competitions=141` | Partidos próximos/en vivo; `/365scores/matches`, cruces de sincronización, caché | pendiente | pendiente | pendiente |
| `/game/?gameId={game_id}` | Ficha/árbitro, XI, probable XI, eventos, tarjetas, stats por jugador, heatmaps, tiros y top performers; rutas `/365scores/matches/{game_id}/…`, `/lineup-impact`; BD de árbitros y stats por jugador, caché | pendiente | pendiente | pendiente |
| `/stats/?competitions=141` | `/365scores/leaders`, `/team-leaders`, `/goalkeepers`; respuestas/caché | pendiente | pendiente | pendiente |
| `/news/?competitions=141` | Títulos, URL, miniatura y fecha; noticias en BD, `/news`, `/365scores/news`, agregados y caché | pendiente | pendiente | pendiente |
| `/transfers/?competitions=141` | Altas/bajas/rumores en `/365scores/transfers`; respuestas/caché | pendiente | pendiente | pendiente |

## TheSportsDB: clave de prueba, plan y derechos multimedia

### Evidencia oficial leída

Todas las lecturas son del **2026-12-31**. Los
[términos oficiales](https://www.thesportsdb.com/docs_terms_of_use.php) declaran
«Last updated: 14/12/2026».

| ID | URL oficial y cita exacta corta | Conclusión y estado |
|---|---|---|
| T1 | [Términos](https://www.thesportsdb.com/docs_terms_of_use.php): “You may use the free API to look up data and artwork while developing and testing your projects.” | Desarrollo/pruebas: **permitido con límites**. No acredita este despliegue público con `/3` |
| T2 | [Foro oficial, administrador, publicación 03-02-2017](https://www.thesportsdb.com/forum_topic.php?t=1813): `Developers may use the "3" test API key when building the app`; “you do not need a separate key until you actually release something in public.” | `3` es **clave histórica de prueba**; permiso actual para producción: **pendiente** |
| T3 | [Documentación actual](https://www.thesportsdb.com/docs/api): “The current free API key is: 123” | La guía actual no anuncia `3`. No se deduce que `/3` haya dejado de funcionar ni se cambia la clave en esta auditoría |
| T4 | [Términos](https://www.thesportsdb.com/docs_terms_of_use.php): “You can scrape, copy and modify content returned from the API using the official end points”; “store it locally, including in your application's database or cache” | Copia/modificación y almacenamiento local: **permitido con límites** del plan y derechos ajenos. No se identificó ahí un TTL obligatorio concreto |
| T5 | [Términos](https://www.thesportsdb.com/docs_terms_of_use.php): “may use TheSportsDB API and its data for any personal or commercial purpose, except reselling the API itself.” | Planes Single Developer/Small Business: producto propio **permitido con límites**; no concesión de reventa del API |
| T6 | [Términos](https://www.thesportsdb.com/docs_terms_of_use.php): “You may not resell access to TheSportsDB API, including by selling API keys or charging others to access our API through a proxy.” | Reventa de acceso/claves/proxy cobrado: **prohibido por los términos**. No equiparar automáticamente cualquier producto transformado con reventa |
| T7 | [Términos](https://www.thesportsdb.com/docs_terms_of_use.php): “any third parties you give access to the API comply with the terms of use.”; “Attribution to TheSportsDB is welcome but never required for using our API or data.” | No se encontró una sublicencia inequívoca para un espejo/proxy público gratuito: **pendiente** para ligamx-api. La atribución de datos TSDB no es obligatoria según esta cláusula; imágenes pueden exigirla |
| T8 | [Términos](https://www.thesportsdb.com/docs_terms_of_use.php): “Publishing an app that uses the API on an app store requires a Premium or Business subscription.” | Publicar en tienda sin ese requisito: **prohibido por los términos**. No extrapolar la frase como si dijera que toda web gratuita exige exactamente el mismo plan |

**Plan efectivo de Brandon: pendiente.** El código solo demuestra la clave literal
`3`; no se revisó una cuenta, contrato ni factura, y no se presupone suscripción.
La [página oficial de precios](https://www.thesportsdb.com/docs_pricing), leída
2026-12-31, muestra Free “$0 /mo”, “30 requests per minute”; Single Developer
“$9 /mo”, “100 requests per minute”; Small Business “$20 /mo”,
“120 requests per minute”. Son los importes con símbolo `$` publicados, no una
compra ni una cotización fiscal. **Permitido con límites** del nivel y los términos;
pagar no despeja por sí solo la redistribución pública.

### Imágenes: licencia individual, no permiso por campo o por plan

Fuente oficial de todas las citas: [términos TSDB](https://www.thesportsdb.com/docs_terms_of_use.php),
lectura **2026-12-31**:

| Evidencia | Cita exacta | Estado / aplicación |
|---|---|---|
| T9 | “Check the specific licence and version attached to each image or its original source.” | **pendiente** por imagen hasta comprobar autor, fuente, licencia/versión y atribución |
| T10 | Sobre `strCreativeCommons`: “It is a status flag, not the licence text or proof that every image on that record has the same licence” | **pendiente**; `Yes` no acredita licencia uniforme de escudo, camiseta, estadio y foto |
| T11 | “Artwork marked unknown must not be used in app store submissions or publicly” | Publicar arte de licencia desconocida: **prohibido por los términos** |
| T12 | “Any trademarked sports logos must be used 'As is' and should not be modified in any way. This does not grant permission to use a third-party trademark.” | Modificar esos logos: **prohibido por los términos**; autorización de marca: **pendiente** del titular |
| T13 | “You cannot use third-party content in the API unless you have the owner's permission or are legally permitted to do so.” | Derechos ajenos: **pendiente** por recurso; prohibido usarlo sin una base de derechos |

**Aplicación al código:** I3/I6 muestran URLs de escudos, camisetas, estadio,
miniaturas, videos y descripciones. `search_all_teams.php` puede llenar
`Team.logo_url` si falta; no solo se guardan año de fundación y capacidad. No se
verificaron licencias de cada recurso ni de cada descripción, y no se puede
prometer a los clientes que todas las imágenes o textos son reutilizables.

### Endpoints reales TheSportsDB

Base literal **`https://www.thesportsdb.com/api/v1/json/3`**; fuentes técnicas I3,
I6–I7, lectura **2026-12-31**. Datos de desarrollo/almacenamiento según T1/T4;
producción/key según T2/T3; redistribución según T5–T7; multimedia según T9–T13.

| Endpoint | Uso y almacenamiento real | Consulta actual de producción | Almacenamiento de datos bajo plan autorizado | Redistribución por ligamx-api |
|---|---|---|---|---|
| `/search_all_teams.php?l=Mexican%20Primera%20League` | `/extras/teams/assets`, `/extras/teams/{espn_team_id}/assets`; BD: fundación, capacidad y URL de escudo si faltan; caché; también descripción/URLs en respuesta | pendiente | permitido con límites | pendiente |
| `/eventspastleague.php?id=4350` | Fuente principal de `/extras/highlights`, títulos/enlaces/miniaturas; caché, sin BD identificada de estos eventos | pendiente | permitido con límites | pendiente |
| `/eventsnextleague.php?id=4350` | `/extras/calendar`, fechas/sede y URLs de eventos; caché, sin BD identificada de esta respuesta | pendiente | permitido con límites | pendiente |

El permiso condicionado de la columna de almacenamiento **no regulariza** una
consulta de producción con clave/plan no acreditados ni cubre imágenes ajenas.
No se debe sustituir `3` por `123` como supuesto remedio contractual.

## SofaScore

**S1, lectura 2026-12-31:** [términos oficiales](https://www.sofascore.com/terms-and-conditions)
redirigieron a `/captcha.html?...`; texto observado: **“Verifying you are human…”**.
El HTTP inicial 200 no era el contenido de los términos. Se detuvo la lectura:
no se resolvió captcha ni se usó proxy. No se eleva una copia de terceros a
evidencia de una prohibición contractual específica.

**S2, lectura 2026-12-31:** [FAQ oficial de disponibilidad API](https://sofascore.helpscoutdocs.com/article/129-sports-data-api-availability),
actualizado el 6 de noviembre de 2025:
**“due to agreements with our data providers, we are unable to share the data
sources in the form of API endpoints.”**
El FAQ propone widgets; no concede acceso externo, almacenamiento ni
redistribución de JSON. **Inferencia:** conocer sus rutas internas no equivale
a una licencia. **Estado: pendiente**. Las restricciones de extracción/reproducción
se deben confirmar en el texto contractual accesible o por escrito: no se
presentan como cláusula directamente comprobada aquí.

### Endpoints reales SofaScore

Base **`https://www.sofascore.com`**; I4/I6/I7, lectura **2026-12-31**.
Valores actuales en código: torneo **11621**, temporada **96191**, rondas **1–29**.
No se auditó un endpoint de standings porque el código no lo consume.

| Endpoint | Uso real | Consulta | Almacenamiento | Redistribución | Evidencia |
|---|---|---|---|---|---|
| `/api/v1/unique-tournament/11621/season/96191/events/round/{round_num}` | `/sofascore/matches`, base de estadísticas; sync persiste ID de evento por partido | pendiente | pendiente | pendiente | I4/I6–I7, S1–S2 |
| `/api/v1/event/{event_id}` | `/sofascore/matches/{event_id}` y `/matches/{match_id}/sofascore`; respuesta en memoria, sin BD identificada de ese contenido | pendiente | pendiente | pendiente | I4/I7, S1–S2 |
| `/api/v1/event/{event_id}/incidents` | `/sofascore/matches/{event_id}/incidents`, `/sofascore/player-stats` agrega goles/asistencias/tarjetas; respuesta/agregación en memoria | pendiente | pendiente | pendiente | I4/I7, S1–S2 |
| `/api/v1/event/{event_id}/lineups` | `/sofascore/matches/{event_id}/lineups`; respuesta en memoria, sin BD identificada de ese contenido | pendiente | pendiente | pendiente | I4/I7, S1–S2 |

## RSS: Google Noticias y ESPN México

### Evidencia oficial leída

Lectura de todas las siguientes fuentes: **2026-12-31**.

| ID | URL oficial, fecha del documento y cita exacta corta | Conclusión / límite |
|---|---|---|
| G1 | [Google News Terms](https://www.google.com/intl/en_us/terms_google_news.html), “Last updated January 17, 2006.”: “You may only display the content of the Service for your own personal use (i.e., non-commercial use)”; “may not otherwise copy, reproduce, alter, modify, create derivative works, or publicly display any content.” | **prohibido por los términos** para los actos descritos fuera del permiso; aplicabilidad al RSS actual **pendiente** por antigüedad/alcance no confirmado |
| G2 | [Términos generales Google, versión EE. UU.](https://policies.google.com/terms?hl=en-US), “Effective July 30, 2026”, Other content: “You may not use this content without that person or organization’s permission, or as otherwise allowed by law.” | Derechos de editores sobre noticias/imágenes **pendientes**. No se comprobó versión mexicana ni una licencia moderna específica de este RSS |
| R1 | [Condiciones RSS oficiales ESPN.com](https://www.espn.com/espn/news/story/_/id/3437834), página Jan 7, 2020: “If you choose to display an ESPN RSS feed on a website or app, you are only permitted to display the content that is provided in the feed”; “you must link to the full article on espn.com using the URLs provided in the feed”; “you must indicate that the content has been provided by ESPN.” | Visualización en web/app: **permitido con límites** en el alcance descrito por esa página; aplicación específica a ESPN.com.mx y redistribución JSON: **pendiente** |
| R2 | [Misma página ESPN](https://www.espn.com/espn/news/story/_/id/3437834): “You may not incorporate advertising into any ESPN RSS content.”; “You may not modify any content provided in the feed, including but not limited to story headlines, story summaries, or URLs.” | Modificar el contenido o insertar publicidad **dentro del RSS**: **prohibido por los términos**. No se extrapola a toda publicidad en una web |

**Aplicación/inferencia:** entregar snippets/miniaturas por un feed no equivale a
sublicenciarlos para otra API o a despejar los derechos del editor. El código
limpia espacios y limita resúmenes a 500 caracteres (I5); eso debe contrastarse
con R2 antes de asumir cumplimiento, además de comprobar su alcance regional.
El permiso de **mostrar** RSS no prueba permiso de retención indefinida,
redistribución como JSON, modificación ni explotación separada de imágenes.
Las cláusulas generales Disney no deben anularse ni imponerse aisladamente sobre
una autorización RSS específica: D2 prevé prioridad de términos complementarios.

### Endpoints RSS reales

I5–I7, lectura **2026-12-31**. Se persisten título, enlace, fuente, fecha,
resumen —hasta 500 caracteres— y URL de miniatura si existe. Se sirven por
`/news` y agregados que leen esa tabla. No se abrió un nuevo feed deportivo
durante esta comprobación; la evidencia de términos es G1/G2/R1/R2/D1–D5.

| URL literal en el código | Consulta | Almacenamiento | Redistribución | Base del estado |
|---|---|---|---|---|
| `https://news.google.com/rss/search?q=Liga+MX+cuando:7d&hl=es-419&gl=MX&ceid=MX:es-419` | pendiente | pendiente | pendiente | G1–G2; falta permiso específico vigente y derechos de editores |
| `https://news.google.com/rss/search?q=%22Liga+MX%22+Apertura&hl=es-419&gl=MX&ceid=MX:es-419` | pendiente | pendiente | pendiente | G1–G2; mismo límite, distinto filtro |
| `https://www.espn.com.mx/espn/rss/futbol/mexico/news` | pendiente | pendiente | pendiente | R1–R2 no verifican por sí solos el feed mexicano ni una API redistribuidora; D1–D5 |

`cuando:7d` se reproduce tal como está en el código: no se corrigió el filtro
ni se certificó aquí su funcionamiento.

## ScoreBat y enlaces sin consulta

**B1, lectura 2026-12-31:** [términos](https://www.scorebat.com/terms/) devolvieron
«Security check — ScoreBat» y **“Please verify you’re human to continue.”**
La [documentación pública](https://www.scorebat.com/video-api/docs/) solicitada
en la misma tanda también mostró esa barrera. Se detuvo el acceso al proveedor,
sin proxy/captcha. No hay cita contractual sustantiva verificable.

| Endpoint real — I3/I7, lectura 2026-12-31 | Uso real | Consulta | Almacenamiento | Redistribución |
|---|---|---|---|---|
| `https://www.scorebat.com/video-api/v3/` | Respaldo de `/extras/highlights` cuando TSDB no aporta videos; filtra México/Liga MX; devuelve título, competencia, fecha, thumbnail y `matchviewUrl`; sin BD, con caché | pendiente | pendiente | pendiente |

No se comprobó la vigencia de v3 ni se considera una guía de embeds, una URL
de reproducción o un iframe como licencia para redistribuir el JSON, descargar,
realojar o sublicenciar videos. Todo ello queda **pendiente**.

El inventario de routers y sus [esquemas](https://github.com/CAILLOU77/ligamx-api/blob/b97f4489db0f96cb397ed5f62f25401e65ee4703/app/schemas.py),
lectura 2026-12-31, cita literal `https://www.google.com/maps/search/?api=1&query=`,
solo construye un enlace de Google Maps; **no consulta una API de Maps**.
Es una observación técnica, no un dictamen de licencia para mapas, imágenes o
geodatos. Los momios enviados a `POST /odds` proceden del operador: no hay
proveedor externo consultado en ese endpoint y sus derechos deben acreditarse
por separado. No se añade una autorización general para esos materiales.

## Alternativas: cobertura, precio y redistribución

**Lectura de todas las fuentes de esta sección: 2026-12-31 UTC.** Son ofertas y
términos observados, no compras ni garantías de cobertura futura. Una licencia
del SDK, de ejemplos o del código no se trata como licencia de los datos.
Los precios son los publicados y pueden cambiar. No se verificaron planes
contratados por Brandon ni se inició ninguna prueba que genere cargos.

### Comparación para una API pública open-source

| Alternativa | Liga MX comprobada | Precio/cuota gratuita verificados | Almacenar y redistribuir datos por una API pública | Recomendación |
|---|---|---|---|---|
| openfootball | TXT 2010/11–2024/25; JSON 2018/19, 2019/20, 2020/21 y 2024/25; no temporada actual acreditada | Gratis, sin key; no cuota numérica ni SLA comprobados | **permitido**, respecto de datos expresamente CC0; marcas/terceros aparte | **Viable para histórico**, tras validar calidad; no sustituto del vivo |
| OpenLigaDB | No se encontró Liga MX en el catálogo revisado | Gratis actualmente; frecuencia recomendada y condiciones de acceso | **permitido con límites** ODbL, atribución/share-alike de base derivada | Jurídicamente viable; **no cubre Liga MX comprobada** |
| football-data.org | Sí, desde Tier 3 / Advanced; temporadas/apertura-clausura por confirmar | Free €0, 10 llamadas/min, pero **sin Liga MX**; Advanced €99/mes | **pendiente** de almacenamiento y licencia de redistribución API | Candidato comercial para consultar por escrito; no aprobado para reexposición |
| Sportmonks | FAQ incluye Liga MX; temporada/plan exacto pendiente | Gratis 180/h: Dinamarca/Escocia más dos ligas rotativas; no Liga MX gratuita comprobada. Starter €29/mes | **pendiente**, términos inaccesibles; pagar no basta | Pedir confirmación de plan/campos y contrato de redistribución |
| API-Football / API-Sports | pendiente por 403 | pendiente por 403 | **pendiente** | No recomendar como autorizado hasta poder leer cobertura, oferta y licencia |
| Wikidata | pendiente por 403 | pendiente | **pendiente** en esta lectura | No afirmar autorización/cobertura ni imágenes libres sin fuente comprobada |
| StatsBomb Open Data | Ninguna Liga MX en catálogo abierto revisado | Gratis para investigación/análisis descritos; no cuota numérica comprobada | **prohibido por los términos** suministrar datos a terceros bajo acuerdo leído | No apto para poblar esta API pública con su dataset |

### openfootball: sí para histórico, no promesa de actualidad

| ID | URL oficial y cita exacta corta | Estado / alcance |
|---|---|---|
| A1 | [README world](https://raw.githubusercontent.com/openfootball/world/master/README.md): “Free open public domain match fixtures & results datasets”; “Liga MX, Liga de Expansión MX” | Cobertura histórica de calendarios/resultados **comprobada**; no prueba eventos, XI ni estadísticas avanzadas |
| A2 | [Liga MX 2010/11](https://raw.githubusercontent.com/openfootball/world/master/north-america/mexico/2010-11_mx1.txt): “= Liga MX 2010/11”; [2024/25](https://raw.githubusercontent.com/openfootball/world/master/north-america/mexico/2024-25_mx1.txt): “= Liga MX 2024/25” | Se abrieron los 15 archivos `mx1` anuales 2010/11–2024/25; existencia comprobada, integridad deportiva **pendiente** de validación |
| A3 | [README football.json](https://raw.githubusercontent.com/openfootball/football.json/master/README.md): “Free open public domain football (match fixtures & results) data”; “How to Use the Public JSON API Service - No API Key Required ;-)” | Acceso gratuito sin key: **permitido** conforme a derechos declarados; no se afirma número ilimitado de peticiones al hosting |
| A4 | [README world](https://raw.githubusercontent.com/openfootball/world/master/README.md): “The football.db schema, data and scripts are dedicated to the public domain. Use as you please with no restrictions whatsoever.”; [licencia world](https://raw.githubusercontent.com/openfootball/world/master/LICENSE.md) y [licencia JSON](https://raw.githubusercontent.com/openfootball/football.json/master/LICENSE.md): “CC0 1.0 Universal” | Incluye **data** expresamente: almacenamiento, transformación y redistribución **permitido**, respecto de derechos declarados por el proyecto |
| A5 | [README JSON](https://raw.githubusercontent.com/openfootball/football.json/master/README.md): “for the upstream Football.TXT datasets for now there's no automatic (daily) update” | Actualidad **pendiente**; generar JSON diariamente no garantiza actualizar Liga MX |
| A6 | [CC0 del proyecto](https://raw.githubusercontent.com/openfootball/world/master/LICENSE.md), §4.a: “No trademark or patent rights held by Affirmer are waived, abandoned, surrendered, licensed or otherwise affected by this document.”; §4.c: “Affirmer disclaims responsibility for clearing rights of other persons” | Escudos/fotos/marcas: **pendiente** por recurso; no extender CC0 a imágenes externas |

Se revisaron los árboles completos oficiales de
[world](https://api.github.com/repos/openfootball/world/git/trees/master?recursive=1)
y [football.json](https://api.github.com/repos/openfootball/football.json/git/trees/master?recursive=1),
ambos sin truncamiento, y se abrieron los archivos MX encontrados.
En JSON se verificaron [2018/19](https://raw.githubusercontent.com/openfootball/football.json/master/2018-19/mx.1.json),
[2019/20](https://raw.githubusercontent.com/openfootball/football.json/master/2019-20/mx.1.json),
[2020/21](https://raw.githubusercontent.com/openfootball/football.json/master/2020-21/mx.1.json)
y [2024/25](https://raw.githubusercontent.com/openfootball/football.json/master/2024-25/mx.1.json);
cita del último: `"name": "Liga MX 2024/25"`. **No se encontraron** archivos de
Liga MX 2025/26 o 2026/27 en esos dos árboles. Es una observación acotada a esos
repositorios/fecha, no prueba de inexistencia de datos en toda la organización.

### OpenLigaDB: ODbL no equivale a MIT del backend

| ID | URL oficial y cita exacta corta | Estado / alcance |
|---|---|---|
| A7 | [Licencia](https://www.openligadb.de/lizenz): “Open Database License v1.0”; “Sie dürfen die Daten kostenfrei nutzen, kopieren, verändern und weiterverbreiten – auch kommerziell” | Usar/copiar/modificar/redistribuir, incluso comercial: **permitido con límites** ODbL y atribución |
| A8 | [Licencia](https://www.openligadb.de/lizenz): “Daten von OpenLigaDB (www.openligadb.de), lizenziert unter ODbL 1.0”; “Eine rein interne Speicherung löst nichts aus.” | Atribución exigida; almacenamiento puramente interno no activa por sí solo share-alike |
| A9 | [ODbL oficial](https://opendatacommons.org/licenses/odbl/1-0/), §4.4: “Any Derivative Database that You Publicly Use must be only under the terms of”; §4.6: “a copy in a machine readable form” | Base derivada usada públicamente: **permitido con límites** de compartir bajo ODbL/compatible y ofrecer base o alteraciones según el contrato; no impone automáticamente ODbL a todo el código |
| A10 | [Condiciones](https://www.openligadb.de/nutzungsbedingungen): “Der Zugang zur API ist derzeit kostenfrei und ohne Registrierung möglich.”; “ein Abruf alle 30 bis 60 Sekunden je Liga”; “wenige Abrufe pro Tag” | Actualmente gratis/sin registro; durante partidos una consulta cada 30–60 s **por liga**, fuera pocas al día; **permitido con límites** |
| A11 | [Condiciones](https://www.openligadb.de/nutzungsbedingungen): `getlastchangedate`, “User-Agent”, “kein Anspruch auf Verfügbarkeit” | Usar comprobación de cambios, caché y cliente identificado; sin SLA. No prometer acceso ilimitado |
| A12 | [Licencia](https://www.openligadb.de/lizenz), `TeamIconUrl`: “Diese Bilder sind nicht Teil der Datenbank, stehen nicht unter der ODbL, und es werden daran keine Rechte eingeräumt.” | Imágenes fuera de ODbL: **pendiente**. Tampoco cubre automáticamente nombres de clubes, escudos y logos |

El [catálogo oficial](https://api.openligadb.de/getavailableleagues) revisado
contenía 854 entradas; no se encontraron nombres con `mex`, `Liga MX` o
`liga-mx`. Ejemplo literal de su estructura:
`"leagueName":"1. Fußball-Bundesliga 2007/2008"`.
La [licencia](https://www.openligadb.de/lizenz) advierte:
“Die Abdeckung ist selektiv und hängt von der Community ab”.
**Cobertura Liga MX/temporadas: pendiente**, no se promete que exista hoy.
La eventual aportación comunitaria de un calendario requeriría una fuente con
derechos: no permite trasladar sin autorización un feed de los proveedores anteriores.

### football-data.org: Liga MX no está en el plan gratuito

| ID | URL oficial y cita exacta corta | Estado / alcance |
|---|---|---|
| A13 | [Cobertura](https://www.football-data.org/coverage), HTTP 200: “Mexico”, “Liga MX”, “LEAGUE” | La fila tiene marca en Tier 3 / 99 € y Tier 4 / 199 €, no Free ni Tier 2 / 49 €. Se comprobaron encabezados y celdas HTML. Competición sí; temporadas/campos **pendientes** |
| A14 | [Precios](https://www.football-data.org/pricing), HTTP 200: “Free”, “€0,00”, “12 competitions”, “10 calls/minute”, “Scores delayed”, “Schedules delayed” | Free **sin Liga MX**, resultados/calendarios diferidos; consumo bajo sus límites |
| A15 | [Precios](https://www.football-data.org/pricing): “Advanced”, “€99,-”, “50 competitions”, “100 calls/minute”; “* VAT charges may apply” | Plan mínimo identificado para Liga MX: Advanced €99/mes, posible IVA; no se contrató |
| A16 | [Registro oficial, modal Terms & Conditions](https://www.football-data.org/client/register), “Last updated: June 1, 2018”, §2.3: “The API Key applies to a single Application”; §6.1: “Developer credentials may not be stored in code repositories of open source projects.” | Una aplicación por key; publicar credenciales en repos open-source: **prohibido por los términos** |
| A17 | [Mismos términos](https://www.football-data.org/client/register), §7.1: “Football data provided by the Football-Data.org API”; §9.1: “After cancellation of the subscription to the Service, the Customer is not permitted to reference the football data” | Atribución requerida; seguir referenciando sus datos en sitio/servicio tras cancelar: **prohibido por los términos**. No se inventa una obligación de borrado que esa frase no expresa |
| A18 | [Mismos términos](https://www.football-data.org/client/register), §9.2: “You'll have to obtain consent from the respective owners in order to use them in your application or website.” | Logos/fotos: **pendiente** de titulares, independiente del plan |

No se envió el formulario de registro. **Almacenamiento durante la suscripción y
redistribución de registros/dataset por una API pública: pendiente**; el texto
leído no aporta una concesión expresa suficiente. La oferta comercial permite
evaluar una aplicación propia bajo plan/condiciones, no presumir sublicencia API.

### Sportmonks: cobertura anunciada, plan y licencia de API redistribuidora pendientes

| ID | URL oficial y cita exacta corta | Estado / alcance |
|---|---|---|
| A19 | [FAQ](https://www.sportmonks.com/faq/), HTTP 200: “North American football is covered end to end alongside MLS, including the U.S. Open Cup, Leagues Cup, Canadian Championship, USL Championship, MLS Next Pro, NWSL, and Liga MX.”; “All accessible from the same API token under a worldwide or Enterprise plan.” | Liga MX anunciada; no certifica temporada 2026/27 ni inclusión en Starter. Plan exacto **pendiente** |
| A20 | [Cobertura](https://www.sportmonks.com/football-api/coverage/): “Find your league. See exactly what data you get.”; “Opens in MySportmonks. Log in, or create a free account.” | El Coverage Finder redirigió a login; no se creó cuenta ni comprobó campos/temporadas |
| A21 | [Planes](https://www.sportmonks.com/football-api/plans-pricing/), HTTP 200: “€ 29”, “paid monthly”; “€ 23”, “per month paid yearly”; “Pick any 5 leagues worldwide”; “2,000 API calls per entity per hour” | Starter €29 mensual / €23 por mes pagando anual; no equivale a probar Liga MX en ese plan |
| A22 | [Plan gratuito](https://www.sportmonks.com/football-api/free-plan/), HTTP 200: “EUR 0 · forever”, “180 requests an hour”, “No credit card”; “the Danish Superliga and the Scottish Premiership, play-offs included, plus two top leagues that rotate every two weeks.” | Gratis con cuatro ligas, dos rotativas; no se comprobó Liga MX en rotación. La FAQ genérica aún dice solo Dinamarca/Escocia: discrepancia documentada, no promesa de cobertura gratis |
| A23 | [Planes](https://www.sportmonks.com/football-api/plans-pricing/): “Historical data older than three seasons is available as a one-time add-on for Starter, Growth, and Pro plans.”; “After 14 days, your credit card will be charged, unless you choose to cancel your subscription in time.” | Histórico antiguo puede exigir extra; prueba con cargo posterior. No se inició. [Plan gratuito](https://www.sportmonks.com/football-api/free-plan/): “Prices in EUR, exclusive of VAT.” |
| A24 | [FAQ](https://www.sportmonks.com/faq/): “All logo’s and profile photos are copyrighted by their legal owner.”; “you have to arrange the proof of intellectual property yourself.” | Imágenes: **pendiente** de titulares |

Los [términos de servicio](https://www.sportmonks.com/terms-of-service/) y la
[otra ruta de términos intentada](https://www.sportmonks.com/terms-and-conditions/)
respondieron **403**, igual que la página específica de
[Liga MX](https://www.sportmonks.com/football-api/liga-mx-api/).
Se detuvo cada página; no hay cita contractual verificable de almacenamiento o
redistribución. **Ambos permisos pendientes**, no aprobación por precio ni por
declaración genérica de uso comercial.

### API-Football / API-Sports y Wikidata: pendientes por bloqueo

| Proveedor y páginas oficiales solicitadas | Resultado de lectura 2026-12-31 | Estado |
|---|---|---|
| API-Football: [cobertura](https://www.api-football.com/coverage), [precios](https://www.api-football.com/pricing), [términos](https://www.api-football.com/terms); [API-Sports](https://api-sports.io/) | **403** en cada página; se detuvo la lectura. Sin cita contractual sustantiva | **pendiente**: Liga MX/temporadas, precio, free tier, almacenamiento, redistribución e imágenes |
| Wikidata: [licencia](https://www.wikidata.org/wiki/Wikidata:Licensing), [acceso](https://www.wikidata.org/wiki/Wikidata:Data_access), [política API](https://foundation.wikimedia.org/wiki/Policy:Wikimedia_Foundation_API_Usage_Guidelines), [reuso de imágenes Commons](https://commons.wikimedia.org/wiki/Commons:Reusing_content_outside_Wikimedia) | **403**; respuesta exacta: “Please set a user-agent and respect our robot policy https://w.wiki/4wJS. See also https://phabricator.wikimedia.org/T400119.” | **pendiente** en esta auditoría: cobertura, licencia, precio, límites, almacenamiento, redistribución e imágenes |

No se publican precios/cuotas recordados de otras fechas ni se da por comprobado
CC0 de Wikidata sin haber podido leer su fuente de licencia. El 403 es un resultado
técnico, no una prohibición contractual. No se modificó la identidad del cliente
ni se reintentó mediante proxy para franquearlo.

### StatsBomb Open Data: abierto no significa redistribuible como API

| ID | URL oficial y cita exacta corta | Estado / alcance |
|---|---|---|
| A25 | [README oficial](https://raw.githubusercontent.com/statsbomb/open-data/master/README.md): “freely available for public use for research projects and genuine interest in football analytics.” | Investigación/análisis: **permitido con límites** del acuerdo, no servicio comercial abierto |
| A26 | [Acuerdo oficial completo](https://github.com/statsbomb/open-data/blob/master/LICENSE.pdf), descargado desde [raw oficial](https://raw.githubusercontent.com/statsbomb/open-data/master/LICENSE.pdf), “StatsBomb Public Data User Agreement”, “8 September 2023”, §1.1: “to be used for analysis, research and to facilitate the shared ideas & understanding of the data” | Procesamiento/almacenamiento privado para ese fin: **permitido con límites**; no permiso general de archivo redistribuible |
| A27 | [Acuerdo](https://raw.githubusercontent.com/statsbomb/open-data/master/LICENSE.pdf), §1.2.1: “edit, distort, distribute, reproduce, sell or in any way provide the data to any external or third party”; §1.2.2: “commercially exploit the data or any analysis derived from the use of the Service” | Suministrar datos a terceros/comercializar fuera de autorización: **prohibido por los términos**. No poblar endpoints públicos con ese dataset |
| A28 | [Acuerdo](https://raw.githubusercontent.com/statsbomb/open-data/master/LICENSE.pdf), §1.4: “accredit any publication of analysis formed from StatsBomb Data with the StatsBomb brand logo.”; §2.1: “full rights to withhold the Service at any time without prior warning” | Publicar análisis exige atribución/logo; no se comprobó cuota numérica ni SLA. No cubre fotos/escudos de terceros |

Se abrió el [catálogo oficial de competiciones](https://raw.githubusercontent.com/statsbomb/open-data/master/data/competitions.json):
80 entradas competición/temporada revisadas, ninguna de México/Liga MX.
Ejemplo que **no** debe confundirse con Liga MX:
`"competition_name" : "North American League"`, `"season_name" : "1977"`.
**Cobertura de Liga MX: no verificada en este catálogo**. La ausencia es resultado
de esa revisión, no una declaración universal del proveedor. No se confunde el
README gratuito con una licencia permisiva de redistribución del acuerdo.

## Recomendación y condiciones antes de cualquier migración

1. **Para desarrollo y demostraciones:** datos ficticios propios, sin contenidos
   ni identidad visual de terceros. Es una recomendación de diseño, no un cambio
   de configuración ni afirmación de que el modo actual esté aislado de red.
2. **Para histórico factual:** evaluar openfootball (A1–A6), conservando URL,
   versión/commit y fecha de importación; validar calendarios/resultados antes de
   cargarlos. No cubre el vivo de Apertura 2026 ni garantiza calidad deportiva.
3. **Para Liga MX actual, alineaciones y stats:** pedir propuesta escrita a
   football-data.org y Sportmonks, y evaluar API-Football cuando sus páginas sean
   accesibles. Debe decir expresamente **redistribución mediante API pública**,
   no solo mostrar datos en una app. No hay candidato comercial aprobado aún.
4. **TheSportsDB:** pedir aclaración de plan/key y de API pública gratuita versus
   reventa. Su permiso de caché es útil, pero no basta para aprobar este despliegue
   ni las imágenes. No cambiar key ni comprar plan como sustituto de permiso.
5. **OpenLigaDB:** posible si aparece/aporta cobertura autorizada de Liga MX,
   aceptando obligaciones ODbL sobre datos. StatsBomb no es sustituto compatible
   para redistribución de registros bajo el acuerdo leído.
6. **Permiso directo de Liga MX/FMF o proveedores titulares:** alternativa a
   negociar; cobertura, precio, retención e imágenes **pendientes** hasta contrato.
   Un enlace institucional no concede licencia para crear una base a partir de él.

Antes de una futura integración: registrar titular/procedencia por conjunto,
licencia/contrato y versión, endpoint/temporada/campos, ámbito territorial y comercial,
cuotas, caducidad/borrado, atribución, derecho a devolver datos a terceros,
restricciones a clientes y política para imágenes. Mantener datos y código bajo
licencias separadas. No publicar keys, respuestas reales o volcados en issues,
ejemplos o el repositorio como supuesto remedio de documentación.

## Plantilla breve para solicitar permiso

**Borrador en español; no se envió a nadie.** Sustituir los corchetes y usar el canal
oficial del proveedor, sin publicar un correo personal en el repositorio.

> **Asunto: autorización para consultar, almacenar y redistribuir datos de Liga MX**
>
> Hola, equipo de [proveedor]:
>
> Mantengo `ligamx-api`, proyecto independiente de código abierto:
> https://github.com/CAILLOU77/ligamx-api. Quisiera confirmar por escrito si su
> licencia permite consultar [endpoints y temporadas], almacenar y actualizar
> esos datos en una base propia y ofrecer [campos/respuestas, crudos o transformados]
> a terceros mediante una API pública [gratuita/comercial, volumen previsto].
> No es solo una web de visualización ni asumimos permiso por tener acceso técnico.
>
> ¿Qué plan o contrato se necesita? ¿Permiten esa redistribución/sublicencia a
> clientes, caché e histórico, y conservar o servir datos tras terminar el contrato?
> Indiquen cuotas, territorio, atribución, retención/borrado y condiciones que deban
> cumplir nuestros usuarios. Confirmen aparte derechos sobre descripciones,
> noticias, escudos, fotos y enlaces/miniaturas/videos; podemos excluirlos si
> requieren otra licencia.
>
> La licencia abierta del proyecto cubriría únicamente nuestro código/documentación,
> no sus datos ni marcas. Agradezco que identifiquen la cláusula o autorización y
> cualquier condición adicional para el uso descrito. No implementaremos mecanismos
> para evadir bloqueos o límites.
>
> Gracias, [nombre y contacto profesional que decida el titular].

## Cambios de documentación derivados y límites pendientes

Este documento no modifica `FUENTES.md`, licencia, integraciones ni producción.
Al actualizar el resumen de [fuentes y derechos](FUENTES.md), reflejar:

- ESPN: sustituir la referencia exclusivamente estadounidense por D1–D5;
  conservar el vínculo contractual a hosts como **pendiente**, pero registrar
  explícitamente la prohibición LATAM de extracción/DB y difusión sin autorización.
- 365Scores: ya se pudieron leer términos oficiales mediante su iframe;
  documentar C1–C4 y mantener permiso de endpoints **pendiente**, no «sin texto».
- TSDB: no llamar a `3` clave gratuita autorizada para producción. Separar
  prueba histórica `3`, documentación actual `123`, plan contratado no comprobado,
  almacenamiento permitido bajo condiciones, API pública pendiente e imágenes
  individuales. Añadir que el sync puede guardar **URL del escudo**.
- SofaScore/ScoreBat: conservar **pendiente** y registrar la barrera observada.
  No basar una prohibición contractual en copias de terceros ni en un 403.
- Google Noticias/ESPN RSS: conservar **pendiente** para esta API. No atribuir al
  RSS actual un permiso o veto contractual inequívoco basándose solo en una página
  antigua; añadir el permiso ESPN de visualización limitado y su alcance regional
  no confirmado, sin confundirlo con sublicencia JSON.
- Calendario: enlazar la publicación oficial de X y el PDF externo ya abiertos
  con HTTP 200, distinguiendo publicación oficial, identidad de archivo y
  procedencia inferida del CDN. La retirada del PDF del repositorio corresponde
  al cambio del titular; no concede licencia de redistribución ni borra su historial.
- Mantener que licencia del código/documentación propia no cubre datos, imágenes,
  videos, noticias, escudos ni marcas. Enlazar esta auditoría como detalle por endpoint.

**Pendientes materiales:** confirmación contractual de ESPN para ambos hosts;
autorizaciones de redistribución/retención de cada proveedor integrado; cuenta/plan
TSDB; lectura accesible de SofaScore/ScoreBat y términos bloqueados de alternativas;
licencia/cobertura verificables de API-Football/Wikidata; temporadas y campos
exactos de alternativas comerciales; derechos individuales de multimedia;
una página accesible del calendario en ligamx.net/fmf.mx y permiso de reproducción
del PDF; validación de calidad de openfootball.
Ninguna de estas comprobaciones se presenta como terminada.
