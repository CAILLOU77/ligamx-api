# Fuentes, derechos y reutilización

Inventario de lo que contiene o consulta este repositorio. Consultado el **31 de diciembre de 2026**
sobre el commit `3b0cfdd`. Es un registro técnico, no asesoría legal: *pendiente* significa que no
encontramos un permiso que cubra ese uso.

> Proyecto independiente. No está afiliado, patrocinado ni avalado por la Liga MX, la Federación
> Mexicana de Fútbol, los clubes ni los proveedores de datos. Los nombres y escudos pertenecen a sus titulares.

## Resumen

| Qué | ¿Se puede reutilizar? |
|---|---|
| Código y documentación propios | Sí, con [licencia MIT](../LICENSE) y este [alcance](../NOTICE.md) |
| Datos ficticios de `examples/` y `tests/` | Sí, con la misma licencia |
| Dependencias de Python | Sí, cada una con su licencia |
| Datos, noticias, fotos y escudos de terceros | **No** los cubre la licencia del código |
| Calendario oficial en PDF | **No.** Se retiró y se enlaza el [original](#calendario-oficial) |

## Material dentro del repositorio

| Material | Origen | Condiciones | Estado |
|---|---|---|---|
| `app/`, `scripts/`, `tests/`, `alembic/`, documentación | Propio. Historial: 110 commits del titular, con los nombres Brandon Leon, Brandon Farid Leon Espinoza, BRUCEWAYNE0180 y CAILLOU77; 54 de Kiro Agent y 2 de Copilot | [MIT](../LICENSE) | El titular confirmó el 31 de diciembre de 2026 que los cuatro nombres son suyos y que dirigió y revisó el trabajo de Kiro y Copilot. Ver [asistentes](#uso-de-asistentes-de-ia) |
| `portada.svg` | Creada para el proyecto en el PR [#13](https://github.com/CAILLOU77/ligamx-api/pull/13); no incluye escudos ni imágenes externas | Como el código | Revisado |
| `docs/etapa-1/cache-evidence/` | Mediciones propias con datos sintéticos | Como el código | Revisado |
| Nombres de equipos, estadios y jugadores en el código y en `demo` | Hechos públicos | Las marcas pertenecen a sus titulares | Revisado |

### Calendario oficial

El repositorio ya no incluye el PDF. La Liga MX lo anunció el 9 de junio de 2026 desde
[su cuenta verificada en X](https://x.com/LigaBBVAMX/status/2064526630467338490), y el archivo original sigue disponible:
[calendario del Apertura 2026 (PDF)](https://d1ezr1jf3kzw59.cloudfront.net/docs/publicaciones/ligamx/2026-2027/1/calendario-liga-mx-torneo-apertura-2026.pdf).

El 31 de diciembre de 2026 los dos enlaces respondieron HTTP 200 y el PDF era idéntico a la copia retirada (mismo SHA-256).
`ligamx.net` no respondió desde nuestro entorno. Que ese servidor sea de la Liga MX es una deducción: por su ruta
(`publicaciones/ligamx`) y porque [TUDN](https://www.tudn.com/futbol/liga-mx/liga-mx-revela-calendario-apertura-2026) lo
enlaza como calendario completo.

No encontramos permiso para redistribuirlo. Sigue en versiones anteriores del historial
de Git, que no se reescribió; la licencia MIT no lo cubre.

## Proveedores externos

*Consulta* es pedir el dato; *almacenamiento*, guardarlo en la base; *redistribución*, servirlo por la API.
Ningún proveedor de esta tabla dio un permiso específico a este proyecto. Detalle por endpoint, citas y
alternativas: [auditoría de proveedores](PROVEEDORES.md).

| Proveedor | Consulta | Almacenamiento | Redistribución | Condiciones encontradas | Permiso |
|---|---|---|---|---|---|
| **ESPN** (`site.api.espn.com`, `sports.core.api.espn.com`) | Fuente principal de la sincronización y del vivo | Equipos, plantillas, partidos, tabla, estadísticas y **direcciones** de escudos, fotos y banderas | Sí | [Términos de Disney para Latinoamérica](https://disneytermsofuse.com/spanish-latin-american/) (mayo 2024): incluyen a ESPN, limitan el uso a personal y no comercial, y prohíben extraer datos o crear bases sin autorización escrita. ESPN México enlaza a la [versión de EE. UU.](https://disneytermsofuse.com/english/), con límites similares | **Pendiente, riesgo alto.** Ninguna versión nombra estas direcciones; falta confirmar cuál aplica |
| **365Scores** (`webws.365scores.com`) | Detalle de partidos, vivo y noticias | Alineaciones, estadísticas por jugador, árbitro y noticias | Sí | [Términos](https://www.365scores.com/pages/terms) (7 dic 2026): prohíben prestar servicios a terceros con su contenido y el uso no personal | **Pendiente, riesgo alto.** No se encontró un permiso para esta dirección |
| **TheSportsDB** | Enriquecimiento, videos y calendario. Usa la clave de pruebas `3`; la documentación actual anuncia `123` | Año de fundación, capacidad de estadios y dirección del escudo | Sí, incluidas direcciones de imágenes | [Términos](https://www.thesportsdb.com/docs_terms_of_use.php) (14 dic 2026): permiten copiar, modificar y guardar datos de la API. El plan gratuito es para desarrollo y pruebas. Cada imagen tiene su propia licencia y los logotipos no se pueden modificar | **Parcial.** Guardar datos está permitido con esos límites. Pendientes: usar la clave de pruebas en producción, servir los datos por una API pública y cada imagen |
| **SofaScore** | Endpoints de mejor esfuerzo; responde 403 | Solo el identificador de cada partido, si responde | Sí, si respondiera | Su [ayuda oficial](https://sofascore.helpscoutdocs.com/article/129-sports-data-api-availability) dice que no puede ofrecer sus datos por API. Los [términos](https://www.sofascore.com/terms-and-conditions) piden una verificación humana y no se leyeron | **Pendiente, riesgo alto** |
| **Google Noticias** (RSS) | Titulares de los últimos días | Título, enlace, medio, fecha y hasta 500 caracteres de resumen | Sí, en `/news` | El propio feed limita su uso a un lector personal y no comercial y prohíbe cualquier otro | **Pendiente, riesgo alto** |
| **ESPN Deportes** (RSS) | Titulares | Igual que Google Noticias | Sí, en `/news` | Las [condiciones RSS de ESPN.com](https://www.espn.com/espn/news/story/_/id/3437834) permiten mostrar el feed sin modificarlo y con enlace; no se confirmó que cubran el de México | **Pendiente** para guardar y redistribuir |
| **Scorebat** | Respaldo de videos | No | Sí, enlaces | Los [términos](https://www.scorebat.com/terms/) piden una verificación humana y no se leyeron | **Pendiente** |
| **Google Maps** | No se consulta: solo se construye un enlace | No | Enlace | — | No aplica |

La API no guarda archivos de imagen ni de video, solo sus direcciones. Eso no concede permiso para mostrarlos.

Los momios de `POST /odds` los aporta quien opera cada instancia, que responde por su origen.

### Qué puede hacer quien reutilice el proyecto

- Probar y desarrollar con los datos ficticios, que no dependen de ningún proveedor.
- Antes de publicar una instancia con datos reales, leer las condiciones de cada proveedor activo y
  conseguir su autorización cuando haga falta.
- No publicar volcados de la base ni respuestas reales en issues, PR o ejemplos.

## Dependencias

Licencias declaradas por los paquetes instalados con `requirements-dev.txt` el 31 de diciembre de 2026.
Se instalan desde PyPI; el repositorio no copia su código.

| Licencia | Paquetes directos |
|---|---|
| MIT | fastapi, SQLAlchemy, pydantic, alembic, APScheduler, slowapi, redis; pytest, pytest-cov, pytest-mock, mypy, ruff, factory-boy, faker |
| BSD | uvicorn, feedparser, python-dotenv; httpx |
| Apache 2.0 | requests; pytest-asyncio, coverage |
| LGPL | psycopg2-binary |

Entre las indirectas, `certifi` usa MPL 2.0. De los 56 paquetes instalados, ninguno declara GPL ni AGPL.
Quien distribuya una imagen de Docker debe conservar los avisos de estas licencias, en especial
la de `psycopg2-binary`.

## Licencia del código

[MIT](../LICENSE), titular Brandon Farid Leon Espinoza, 2026. Permite usar, modificar, distribuir y vender el código si se
conserva el aviso. [NOTICE.md](../NOTICE.md) dice qué queda fuera.

### Revisión de código de terceros

Antes de publicarla se comprobó, el 31 de diciembre de 2026:

| Comprobación | Resultado |
|---|---|
| [ScanCode](https://github.com/aboutcode-org/scancode-toolkit) 33.0.0 sobre los 154 archivos | Ningún aviso de copyright ni licencia ajena; solo la mención a MIT de `pyproject.toml` y las de este documento |
| Avisos y referencias de copia en el historial de texto | Solo en `espn_page.html`, una página de ESPN que se borró y **no** cubre esta licencia |
| Comparación por secuencias de 25 elementos con cinco paquetes afines (`scraperfc`, `lanusstats`, `soccerdata`, `sportsdataverse`, `espn-api`) y diez archivos públicos que usan las mismas fuentes | Coinciden unas 27 líneas sueltas: direcciones de ESPN, lectura de sus campos y expresiones comunes. No se encontró una función copiada |
| Búsqueda de fragmentos distintivos en GitHub | No aparecieron copias en otros repositorios |

Estas pruebas reducen el riesgo, pero no demuestran que no exista una coincidencia. Si reconoces código tuyo, abre un issue.

### Uso de asistentes de IA

El titular dirigió el proyecto y usó asistentes de programación. Según el historial, hasta esta fecha:

| Asistente | Rastro en Git | Condiciones oficiales sobre lo generado |
|---|---|---|
| Kiro (AWS) | 54 commits de «Kiro Agent» | [Condiciones de AWS](https://aws.amazon.com/service-terms/), 50.1 y 50.2: Kiro es un servicio de IA y «The output that you generate using AI Services is Your Content» |
| GitHub Copilot | 2 commits de «Copilot» | [Condiciones de GitHub](https://docs.github.com/en/site-policy/github-terms/github-terms-of-service), J.2: «GitHub does not claim ownership of your Input or Output» |
| Viktor | Commits de las etapas 1 y 2, con autoría de la cuenta del titular; 13 llevan «Co-authored-by: Viktor» | [Condiciones de Viktor](https://viktor.com/legal/general-terms), 9.2: el cliente conserva los derechos sobre sus datos; la 6.2 incluye los resultados entre esos datos |

GitHub advierte en la misma cláusula que el resultado puede parecerse a código de terceros; por eso se hizo la revisión
anterior. La protección legal de lo generado con IA varía según el país: la licencia concede los derechos que el titular tenga.
