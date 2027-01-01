**Español** · [English](README.en.md)

![Liga MX API: equipo válido 200, sin registro 404](portada.svg)

[![Pruebas](https://github.com/CAILLOU77/ligamx-api/actions/workflows/tests.yml/badge.svg)](https://github.com/CAILLOU77/ligamx-api/actions/workflows/tests.yml)
[![Guía rápida](https://github.com/CAILLOU77/ligamx-api/actions/workflows/guia.yml/badge.svg)](https://github.com/CAILLOU77/ligamx-api/actions/workflows/guia.yml)

# Liga MX API

API REST para consultar equipos, partidos, tabla, goleo, plantillas y estadísticas de la Liga MX, hecha con
Python y FastAPI. Reúne varias fuentes públicas en una base propia y las sirve con un mismo formato.

Es para quien desarrolla una app, un bot o un análisis y quiere instalar su propia copia. No necesitas claves ni
internet para probarla: incluye datos ficticios.

> Proyecto independiente, sin afiliación con la Liga MX, los clubes ni los proveedores de datos.

```bash
curl --fail http://127.0.0.1:8000/teams/101
```

Con los datos de ejemplo responde `Club Ejemplo Norte`, su ciudad y su estadio.

## Recorrido para evaluar el proyecto

1. [Arranca la demo sintética](docs/MODO_SINTETICO.md) y [consulta equipos desde fuera del repositorio](docs/etapa-3/PRUEBA_VOLUNTARIA.md): sin claves ni datos deportivos reales.
2. Revisa una [decisión de arquitectura](docs/ARQUITECTURA.md) y el [contrato UTC](docs/etapa-2/FECHAS-UTC.md).
3. Contrasta las [pruebas de UTC](tests/test_fechas_utc_publicas.py) y el [recorrido sin red](scripts/probar_sin_red.py) con su [CI en la base 7f31f22](https://github.com/CAILLOU77/ligamx-api/actions/runs/53055399554).
4. Lee el [registro de evidencias y aportación del mantenedor](docs/etapa-3/CANDIDATURA.md): distingue decisiones, asistencia de IA e integración propia; el uso externo verificable sigue pendiente.

## Qué datos ofrece

| Tipo | De dónde sale | ¿Necesita internet? |
|---|---|---|
| **Locales** | Tu base, después de sincronizar o cargar el ejemplo | No |
| **Históricos** | Tu base, con `?season=`. Solo los torneos que hayas cargado | No |
| **En vivo** | Un proveedor externo en el momento de la consulta | Sí, y puede fallar |

Los torneos se nombran `Apertura AAAA` y `Clausura AAAA`. `/seasons` indica cuáles tienes. Al empezar un torneo nuevo,
la tabla sale en ceros y el goleo vacío hasta que se juegan partidos; el anterior se conserva.
Reglas: [cambio de temporada](docs/etapa-1/temporada.md).

## Primera respuesta

Necesitas Git y **Python 3.12**. El recorrido usa SQLite, sin Docker, Redis ni claves, y se comprueba en cada
cambio en Linux, macOS y Windows.

### Linux y macOS

```bash
git clone https://github.com/CAILLOU77/ligamx-api.git
cd ligamx-api
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
cp .env.example .env
python scripts/migrate.py
python examples/cargar_datos.py
uvicorn app.main:app --host 127.0.0.1 --port 8000
```

### Windows (PowerShell)

```powershell
git clone https://github.com/CAILLOU77/ligamx-api.git
cd ligamx-api
py -3.12 -m venv .venv
.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
Copy-Item .env.example .env
python scripts/migrate.py
python examples/cargar_datos.py
uvicorn app.main:app --host 127.0.0.1 --port 8000
```

En otra terminal:

```bash
curl --fail http://127.0.0.1:8000/health/ready
curl --fail http://127.0.0.1:8000/teams
```

En PowerShell escribe `curl.exe` en lugar de `curl`. Debes ver `"ready":true` y tres equipos. La documentación interactiva
queda en **http://127.0.0.1:8000/docs**. Detén la API con Ctrl+C.

`examples/cargar_datos.py` no usa internet, solo acepta SQLite y no se mezcla con una base que ya tenga equipos.
Para volver a empezar, borra `ligamx.db`.

## Usar la API

- [Guía de consumo](docs/CONSUMO.md): ejemplos probados con cURL, Python y JavaScript, temporadas, límites y errores.
- [Modo sintético](docs/MODO_SINTETICO.md): toda la API con datos inventados y sin internet.
- [Catálogo de endpoints](docs/ENDPOINTS.md): todas las rutas. También existen bajo `/v1`, recomendado para clientes nuevos.

Lo que más confunde:

- **Decide por `status`, no por el marcador.** Un partido `scheduled` puede llegar con 0-0 sin haberse jugado.
- **Las fechas están en UTC.** Conviértelas a la zona de tu usuario.
- **Los `id` cambian entre instalaciones.** Tómalos de la lista.
- **El límite es de 200 peticiones por minuto, por IP y por ruta.** Al superarlo recibes 429 y `Retry-After`.
- **Las escrituras requieren `X-API-Key`.** Las lecturas no.

## Elegir base y caché

| Componente | Cuándo usarlo |
|---|---|
| **SQLite** | Probar y desarrollar en tu equipo. Es la opción por defecto |
| **PostgreSQL** | Servicio publicado o sincronización automática: evita que dos sincronizaciones escriban a la vez |
| **Redis** | Opcional, para compartir la caché entre procesos. Sin Redis se usa la memoria de cada proceso y `/health/ready` responde `"redis":"disabled"` |

| Variable | Para qué | Valor en `.env.example` |
|---|---|---|
| `DATABASE_URL` | Base de datos | `sqlite:///./ligamx.db` |
| `REDIS_URL` | Caché compartida; vacía la desactiva | vacía |
| `SYNC_API_KEY` | Clave de las escrituras; cámbiala antes de publicar | valor de prueba |
| `RUN_SCHEDULER` | Sincronizar desde la propia API | `false` |

PostgreSQL, Redis, Docker, Render y el resto de variables: [guía de operación](docs/OPERACION.md).

## Proveedores de datos

Estado visto en la sincronización del **31 de diciembre de 2026** desde GitHub Actions. Los proveedores cambian o bloquean
sin aviso; si uno falla, la API conserva los datos anteriores.

| Proveedor | Uso | Estado |
|---|---|---|
| ESPN | Fuente principal | Respondió |
| 365Scores | Detalle de partidos y vivo | Respondió incompleto |
| TheSportsDB | Fundación, capacidad y videos | No respondió |
| Google Noticias y ESPN Deportes | Noticias | No respondieron |
| SofaScore | Mejor esfuerzo | Bloqueado (403) |

Consultar un proveedor no te da derecho a republicar sus datos. Antes de publicar una instancia, lee
[fuentes y derechos](docs/FUENTES.md). Detalle técnico: [fuentes externas](docs/etapa-1/fuentes-externas.md).

## Límites conocidos

- ESPN no publica la jornada: `week_number` se infiere de fechas y equipos. Distingue jornadas dobles completas, pero sigue
  siendo aproximado con partidos aplazados o calendarios incompletos.
- La tabla de goleo incluye los goles de Liguilla.
- Una lista vacía es normal en una base nueva o al empezar un torneo.
- La fuente `demo` de `/sync` no usa internet, pero solo trae cuatro equipos. Para una carga ficticia más útil usa `examples/cargar_datos.py`.

## Pruebas

```bash
python -m pip install -r requirements-dev.txt
python -m pytest
```

Usan una base temporal y datos ficticios, sin llamar a proveedores. Dos casos para empezar a leerlas:

**Consultar un equipo.** [test_endpoints.py](tests/test_endpoints.py) comprueba la lista, un detalle válido y un
equipo inexistente sobre dos equipos de prueba.

```bash
python -m pytest -q tests/test_endpoints.py::test_teams_list tests/test_endpoints.py::test_team_detail tests/test_endpoints.py::test_team_not_found
```

| Petición | Resultado esperado en la prueba |
|---|---|
| `GET /teams` | HTTP 200 y dos equipos |
| `GET /teams/1` | HTTP 200 y el nombre `América` |
| `GET /teams/999` | HTTP 404 |

**Convertir a UTC.** [test_season.py](tests/test_season.py) comprueba que una hora local puede cambiar de fecha, e
incluso de año.

```bash
python -m pytest -q tests/test_season.py -k offset
```

| Hora recibida | Hora UTC esperada |
|---|---|
| 1 jul 2026, 12:00 (UTC−06:00) | 1 jul 2026, 18:00 |
| 31 dic 2026, 22:30 (UTC−06:00) | 1 ene 2027, 04:30 |
| 1 ene 2027, 01:15 (UTC+05:30) | 31 dic 2026, 19:45 |

## Colaborar

- [Guía para contribuir](CONTRIBUTING.md) y [código de conducta](CODE_OF_CONDUCT.md)
- [Política de seguridad](SECURITY.md): no publiques una vulnerabilidad en un issue
- [Historial de cambios](CHANGELOG.md) y [estado del proyecto](docs/ESTADO.md)

**Licencia:** [MIT](LICENSE), solo para el código y la documentación propios. Los datos deportivos, imágenes, escudos, marcas y
materiales de terceros [quedan fuera](NOTICE.md); consulta sus [condiciones](docs/FUENTES.md).

**Asistentes de IA:** parte del código y la documentación se hizo con Kiro, GitHub Copilot y Viktor.
[Alcance y revisión](docs/FUENTES.md#uso-de-asistentes-de-ia).

Creado por [Brandon Farid Leon Espinoza](https://github.com/CAILLOU77) · [Portafolio](https://caillou77.github.io/CAILLOU77/#proyectos) ·
[Bot que consume esta API](https://github.com/CAILLOU77/survivor-ligamx-bot)
