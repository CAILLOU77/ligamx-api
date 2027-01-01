[Español](README.md) · **English**

![Liga MX API: valid team 200, not found 404](portada.svg)

[![Tests](https://github.com/CAILLOU77/ligamx-api/actions/workflows/tests.yml/badge.svg)](https://github.com/CAILLOU77/ligamx-api/actions/workflows/tests.yml)
[![Quick start](https://github.com/CAILLOU77/ligamx-api/actions/workflows/guia.yml/badge.svg)](https://github.com/CAILLOU77/ligamx-api/actions/workflows/guia.yml)

# Liga MX API

A REST API for Liga MX (Mexican football league) teams, matches, standings, top scorers, squads and statistics,
built with Python and FastAPI. It gathers several public sources into its own database and serves them in one format.

It is for developers building an app, a bot or an analysis who want to run their own copy. You need no keys and no
internet connection to try it: fictional data is included.

> Independent project, not affiliated with Liga MX, its clubs or the data providers.

```bash
curl --fail http://127.0.0.1:8000/teams/101
```

With the sample data, it returns `Club Ejemplo Norte`, its city and its stadium.

## Project review tour

1. [Start the synthetic demo](docs/MODO_SINTETICO.md) and [query teams from outside the repository](docs/etapa-3/PRUEBA_VOLUNTARIA.md): no keys or real sports data.
2. Review an [architecture decision](docs/ARQUITECTURA.md) and the [UTC contract](docs/etapa-2/FECHAS-UTC.md).
3. Compare the [UTC tests](tests/test_fechas_utc_publicas.py) and [offline walkthrough](scripts/probar_sin_red.py) with their [CI at base 7f31f22](https://github.com/CAILLOU77/ligamx-api/actions/runs/53055399554).
4. Read the [evidence and maintainer contribution register](docs/etapa-3/CANDIDATURA.md): it separates decisions, AI assistance and a same-author integration; independently verified external use remains pending.

The linked detailed guides are in Spanish; the commands and API contracts are language-independent.

## What data it offers

| Type | Where it comes from | Needs internet? |
|---|---|---|
| **Local** | Your database, after a sync or loading the sample | No |
| **Historical** | Your database, with `?season=`. Only the tournaments you have loaded | No |
| **Live** | An external provider, at request time | Yes, and it can fail |

Tournaments are named `Apertura YYYY` (second half of the year) and `Clausura YYYY` (first half). `/seasons` lists the ones
you have. When a new tournament starts, the standings are all zeros and top scorers are empty until matches are played;
the previous one is kept. Rules: [season change](docs/etapa-1/temporada.md) (in Spanish).

## First response

You need Git and **Python 3.12**. These steps use SQLite, with no Docker, Redis or keys, and are checked on every change on
Linux, macOS and Windows.

### Linux and macOS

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

In another terminal:

```bash
curl --fail http://127.0.0.1:8000/health/ready
curl --fail http://127.0.0.1:8000/teams
```

In PowerShell, type `curl.exe` instead of `curl`. You should see `"ready":true` and three teams. The interactive
documentation is at **http://127.0.0.1:8000/docs**. Stop the API with Ctrl+C.

`examples/cargar_datos.py` uses no internet, only accepts SQLite and will not mix with a database that already has teams.
To start over, delete `ligamx.db`.

## Use the API

- [Usage guide](docs/CONSUMO.md) (in Spanish): tested cURL, Python and JavaScript examples, seasons, limits and errors.
- [Synthetic mode](docs/MODO_SINTETICO.md) (in Spanish): the whole API with made-up data and no internet.
- [Endpoint catalogue](docs/ENDPOINTS.md) (in Spanish): every route. They also exist under `/v1`, recommended for new clients.

What confuses people most:

- **Go by `status`, not by the score.** A `scheduled` match can arrive as 0-0 without having been played.
- **Dates are in UTC.** Convert them to your user's time zone.
- **`id` values differ between installs.** Take them from the list.
- **The limit is 200 requests per minute, per IP and per route.** Beyond it you get 429 and `Retry-After`.
- **Writes require `X-API-Key`.** Reads do not.

## Choose a database and cache

| Component | When to use it |
|---|---|
| **SQLite** | Trying and developing on your computer. It is the default |
| **PostgreSQL** | A published service or automatic sync: it stops two syncs from writing at once |
| **Redis** | Optional, to share the cache between processes. Without Redis, each process uses its own memory and `/health/ready` returns `"redis":"disabled"` |

| Variable | What it is for | Value in `.env.example` |
|---|---|---|
| `DATABASE_URL` | Database | `sqlite:///./ligamx.db` |
| `REDIS_URL` | Shared cache; empty turns it off | empty |
| `SYNC_API_KEY` | Key for writes; change it before publishing | test value |
| `RUN_SCHEDULER` | Sync from the API itself | `false` |

PostgreSQL, Redis, Docker, Render and the other variables: [operations guide](docs/OPERACION.md) (in Spanish).

## Data providers

Status seen in the **31 December 2026** sync from GitHub Actions. Providers change or block without notice; if one fails,
the API keeps the previous data.

| Provider | Use | Status |
|---|---|---|
| ESPN | Main source | Responded |
| 365Scores | Match details and live data | Incomplete response |
| TheSportsDB | Founding year, capacity and videos | No response |
| Google News and ESPN Deportes | News | No response |
| SofaScore | Best effort | Blocked (403) |

Querying a provider does not give you the right to republish its data. Before you publish an instance, read
[sources and rights](docs/FUENTES.md). Technical detail: [external sources](docs/etapa-1/fuentes-externas.md). Both are in Spanish.

## Known limits

- ESPN does not publish the matchday: `week_number` is inferred from dates and teams. It separates two full rounds played in
  one week, but stays approximate with postponed matches or incomplete fixtures.
- The top scorers table includes Liguilla (playoff) goals.
- An empty list is normal in a new database or at the start of a tournament.
- The `demo` source of `/sync` uses no internet but only has four teams. For a more useful fictional load, use `examples/cargar_datos.py`.

## Tests

```bash
python -m pip install -r requirements-dev.txt
python -m pytest
```

They use a temporary database and fictional data, and call no providers. Two cases to start reading them:

**Look up a team.** [test_endpoints.py](tests/test_endpoints.py) checks the list, a valid team and an unknown team, using
two test teams.

```bash
python -m pytest -q tests/test_endpoints.py::test_teams_list tests/test_endpoints.py::test_team_detail tests/test_endpoints.py::test_team_not_found
```

| Request | Expected result in the test |
|---|---|
| `GET /teams` | HTTP 200 and two teams |
| `GET /teams/1` | HTTP 200 and the name `América` |
| `GET /teams/999` | HTTP 404 |

**Convert to UTC.** [test_season.py](tests/test_season.py) checks that a local time can fall on another date, and even in
another year.

```bash
python -m pytest -q tests/test_season.py -k offset
```

| Time received | Expected UTC time |
|---|---|
| 1 Jul 2026, 12:00 (UTC−06:00) | 1 Jul 2026, 18:00 |
| 31 Dec 2026, 22:30 (UTC−06:00) | 1 Jan 2027, 04:30 |
| 1 Jan 2027, 01:15 (UTC+05:30) | 31 Dec 2026, 19:45 |

## Contribute

- [Contributing guide](CONTRIBUTING.md#english-summary) and [code of conduct](CODE_OF_CONDUCT.md#english)
- [Security policy](SECURITY.md#english): do not publish a vulnerability in an issue
- [Changelog](CHANGELOG.md) and [project status](docs/ESTADO.md) (in Spanish)

**Licence:** [MIT](LICENSE), for this project's own code and documentation only. Sports data, images, crests, trademarks and
third-party materials [are excluded](NOTICE.md#english); see their [terms](docs/FUENTES.md) (in Spanish).

**AI assistants:** part of the code and documentation was made with Kiro, GitHub Copilot and Viktor.
[Scope and review](docs/FUENTES.md#uso-de-asistentes-de-ia) (in Spanish).

Created by [Brandon Farid Leon Espinoza](https://github.com/CAILLOU77) · [Bot that uses this API](https://github.com/CAILLOU77/survivor-ligamx-bot)
