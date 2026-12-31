# Fuentes, derechos y reutilización

Inventario de lo que contiene o consulta este repositorio. Consultado el **31 de diciembre de 2026**
sobre el commit `3b0cfdd`. Es un registro técnico, no asesoría legal: *pendiente* significa que no
encontramos un permiso que cubra ese uso.

> Proyecto independiente. No está afiliado, patrocinado ni avalado por la Liga MX, la Federación
> Mexicana de Fútbol, los clubes ni los proveedores de datos. Los nombres y escudos pertenecen a sus titulares.

## Resumen

| Qué | ¿Se puede reutilizar? |
|---|---|
| Código propio | **Pendiente.** Falta el archivo `LICENSE`; ver [opciones](#licencia-del-código) |
| Datos ficticios de `examples/` y `tests/` | Como el código, cuando tenga licencia |
| Dependencias de Python | Sí, cada una con su licencia |
| Datos, noticias, fotos y escudos de terceros | **No** los cubre la licencia del código |
| Calendario oficial en PDF | **Permiso pendiente.** Se propone sustituirlo por un enlace |

## Material dentro del repositorio

| Material | Origen | Condiciones | Estado |
|---|---|---|---|
| `app/`, `scripts/`, `tests/`, `alembic/`, documentación | Propio. Historial: 110 commits del titular, con los nombres Brandon Leon, Brandon Farid Leon Espinoza, BRUCEWAYNE0180 y CAILLOU77; 54 de Kiro Agent y 2 de Copilot | Sin `LICENSE`. `pyproject.toml` ya declara MIT, sin texto que lo respalde | Pendiente: el titular confirma que los cuatro nombres son suyos y que puede licenciar lo generado con asistentes |
| `portada.svg` | Creada para el proyecto en el PR [#13](https://github.com/CAILLOU77/ligamx-api/pull/13); no incluye escudos ni imágenes externas | Como el código | Revisado |
| `calendario-liga-mx-torneo-apertura-2026.pdf` | Documento de la Liga MX creado el 9 de junio de 2026, según sus metadatos. Se subió en el commit `8fd07d6` | El PDF no trae licencia. El pie de [ligamx.net](https://ligamx.net/) dice «Prohibida la reproducción total o parcial», según la copia de un buscador: el sitio no respondió desde nuestro entorno | **Permiso pendiente** |
| `docs/etapa-1/cache-evidence/` | Mediciones propias con datos sintéticos | Como el código | Revisado |
| Nombres de equipos, estadios y jugadores en el código y en `demo` | Hechos públicos | Las marcas pertenecen a sus titulares | Revisado |

El código no lee el PDF. **Propuesta:** retirarlo y enlazar [ligamx.net](https://ligamx.net/). No se retiró en
esta etapa porque es decisión del titular. Borrarlo de `main` no lo elimina del historial de Git.

## Proveedores externos

*Consulta* es pedir el dato; *almacenamiento*, guardarlo en la base; *redistribución*, servirlo por la API.
Ningún proveedor de esta tabla dio un permiso específico a este proyecto.

| Proveedor | Consulta | Almacenamiento | Redistribución | Condiciones encontradas | Permiso |
|---|---|---|---|---|---|
| **ESPN** (`site.api.espn.com`, `sports.core.api.espn.com`) | Fuente principal de la sincronización y del vivo | Equipos, plantillas, partidos, tabla, estadísticas y **direcciones** de escudos, fotos y banderas | Sí | [Términos de Disney](https://disneytermsofuse.com/english/) (EE. UU., 24 may 2024): uso «personal, noncommercial» y sin acceso automatizado ni extracción para bases de datos | **Pendiente, riesgo alto.** Falta confirmar qué versión aplica a estas direcciones y a México |
| **365Scores** (`webws.365scores.com`) | Detalle de partidos, vivo y noticias | Alineaciones, estadísticas por jugador, árbitro y noticias | Sí | La [página de términos](https://www.365scores.com/pages/terms) no mostró texto legible sin navegador | **Pendiente** |
| **TheSportsDB** | Enriquecimiento, videos y calendario. Usa la clave pública de pruebas `3` | Año de fundación y capacidad de estadios | Sí, incluidas direcciones de imágenes | [Términos](https://www.thesportsdb.com/docs_terms_of_use.php) (14 dic 2026): permiten copiar, modificar y guardar datos de la API. El plan gratuito es para desarrollo y pruebas. Cada imagen tiene su propia licencia y los logotipos no se pueden modificar | **Parcial.** Datos permitidos con esos límites; imágenes pendientes una por una |
| **SofaScore** | Endpoints de mejor esfuerzo; responde 403 | Solo el identificador de cada partido, si responde | Sí, si respondiera | Su [ayuda oficial](https://sofascore.helpscoutdocs.com/article/129-sports-data-api-availability) dice que no puede ofrecer sus datos por API. Los [términos](https://www.sofascore.com/terms-and-conditions) respondieron 403; copias de terceros citan una prohibición de extraer datos | **Pendiente, riesgo alto** |
| **Google Noticias** (RSS) | Titulares de los últimos días | Título, enlace, medio, fecha y hasta 500 caracteres de resumen | Sí, en `/news` | El propio feed limita su uso a un lector personal y no comercial y prohíbe cualquier otro | **Pendiente, riesgo alto** |
| **ESPN Deportes** (RSS) | Titulares | Igual que Google Noticias | Sí, en `/news` | No se encontraron condiciones propias del feed; pueden aplicar las de Disney | **Pendiente** |
| **Scorebat** | Respaldo de videos | No | Sí, enlaces | Los [términos](https://www.scorebat.com/terms/) no mostraron texto legible sin navegador | **Pendiente** |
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

**Decisión pendiente del titular.** No se añadió `LICENSE`. Sin él, publicar el código permite verlo, pero
no concede un permiso general para reutilizarlo.

| Opción | Permite | Exige | Conviene si |
|---|---|---|---|
| **MIT** (recomendada) | Usar, modificar y vender, también en proyectos cerrados | Conservar el aviso | Buscas la reutilización más amplia y sencilla |
| Apache 2.0 | Lo mismo, con concesión expresa de patentes | Conservar avisos e indicar cambios | Esperas aportes de empresas |
| AGPL 3.0 | Usar y modificar | Publicar los cambios, también si solo se ofrece como servicio | Quieres que las mejoras sigan abiertas |

MIT coincide con lo que `pyproject.toml` ya declara y con las dependencias actuales. Para añadirla falta confirmar:

1. **Titular:** se propone `Brandon Farid Leon Espinoza`, el nombre del perfil de GitHub.
2. **Año:** se propone `2026`; el primer commit es del 29 de junio de 2026.
3. **Alcance:** solo código y documentación propios. Los datos y materiales de terceros quedan fuera.

Al aprobarla se añade el texto íntegro y se corrige en `pyproject.toml` el autor, hoy
`BRUCEWAYNE0180`, para que coincida.
