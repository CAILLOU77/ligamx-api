# Catálogo de endpoints

Lista completa de rutas. Este es el único catálogo del proyecto; los parámetros y tipos exactos están en
`/docs` y `/openapi.json` de tu instancia. Para ejemplos, límites y errores consulta [CONSUMO.md](CONSUMO.md).

> **Versionado:** todas las rutas están disponibles en la raíz (`/...`, por
> compatibilidad) y bajo **`/v1/...`** (recomendado para nuevos clientes).
> `GET /version` devuelve las versiones disponibles. Ejemplos abajo en la raíz.

## General
- `GET /` — info de la API
- `GET /dashboard?season=` — **resumen todo-en-uno**: líder de tabla, goleador, próximos partidos, últimos resultados y noticias (ideal para una home/bot)
- `GET /health` — health check (liveness)
- `GET /health/ready` — **readiness**: verifica conexión a BD y Redis
- `GET /version` — versiones de la API disponibles
- `GET /metrics` — **observabilidad**: uptime, total de requests, desglose por código, latencias, rutas más usadas y estado del caché
- `GET /season` — **torneo vigente y datos cargados** (Apertura/Clausura, si ya inició, total de partidos)

## Equipos
- `GET /teams` — lista (paginada) con escudo, fundación y estadio
- `GET /teams/search?q=` — búsqueda por nombre (ignora acentos)
- `GET /teams/{id}` — detalle
- `GET /teams/{id}/players` — plantilla
- `GET /teams/{id}/last-matches` — últimos partidos
- `GET /teams/{id}/form` — **forma reciente** (W/D/L + racha)
- `GET /teams/{id}/stats?season=` — promedios/totales de estadísticas
- `GET /teams/{id}/season-stats?season=` — **~100 estadísticas del equipo en la temporada vía ESPN** (porterías a cero, goles recibidos, pases completados, tackles, intercepciones, duelos...)
- `GET /teams/{id}/discipline?season=` — **disciplina del equipo**: totales de tarjetas + desglose por jugador y quién está en riesgo de suspensión
- `GET /teams/{id}/streak` — **rachas actuales** del equipo (invicto, victorias, sin ganar, anotando, portería a cero)
- `GET /teams/xg-performance?season=&order=over|under` — **goles vs xG por equipo** (efectivos vs desperdiciadores)

## Partidos
- `GET /calendar?season=` — **calendario completo por jornada** con rival, fecha, sede oficial, marcador y estado
- `GET /matches` — filtros: `team_id`, `week`, `status`, `limit`, `offset`
- `GET /matches/upcoming` — próximos partidos
- `GET /matches/team/{team_id}` — por equipo
- `GET /matches/week/{n}` — por jornada
- `GET /matches/{id}` — detalle
- `GET /matches/{id}/timeline` — **línea de tiempo guardada**: goles, tarjetas y cambios
- `GET /matches/{id}/squad` — **alineaciones guardadas** (titulares/suplentes, posición, dorsal)
- `GET /matches/{id}/full` — **TODO el partido en una respuesta** (marcador, eventos, alineaciones, stats)
- `GET /matches/{id}/live` — **marcador EN VIVO** (goles, reloj, periodo, estado)
- `GET /matches/{id}/stats` — estadísticas del partido (ESPN)
- `GET /matches/{id}/lineups` — alineaciones (ESPN)
- `GET /matches/{id}/events` — eventos clave (goles/tarjetas/cambios)
- `GET /matches/{id}/cards` — solo tarjetas
- `GET /matches/{id}/player-stats` — **stats completas por jugador del partido, guardadas en BD** (minutos, goles, xG, xA, pases, regates, rating...)
- `GET /matches/{id}/players-to-watch?limit=` — **jugadores a seguir**: los más destacados de cada equipo según su forma (goles, asistencias, xG, rating) con motivo explicable
- `GET /matches/live` — partidos en vivo (hoy)
- `GET /matches/today?date=YYYY-MM-DD` — partidos de un día
- `GET /h2h/{team1}/{team2}` — historial entre dos equipos
- `GET /h2h/{team1}/{team2}/summary` — **resumen del historial** (victorias, goles, empates)
- `GET /weeks` — jornadas disponibles
- `GET /weeks/current` — jornada actual

## Tabla y goleadores
- `GET /seasons` — **temporadas/torneos disponibles** (histórico multi-temporada)
- `GET /seasons/compare?a=&b=` — **compara dos temporadas lado a lado** (líder de la fase regular, goleador, goles totales y promedio, equipos y partidos)
- `GET /standings?season=` — tabla de posiciones (por defecto la temporada vigente)
- `GET /standings/projection?season=` — **proyección de la tabla final** (puntos esperados de los partidos restantes vía Poisson)
- `GET /liguilla?season=` — **clasificación a Liguilla / Play-In** (formato Liga MX)
- `GET /liguilla/bracket?season=` — **cuadro oficial de Liguilla** (siembra Play-In + Cuartos 1v8/2v7/3v6/4v5, ida y vuelta)
- `GET /liguilla/results?season=` — **resultados REALES de la Liguilla por serie**: agrupa los partidos de fase final jugados, calcula el marcador GLOBAL (ida y vuelta) y el ganador de cada llave (se llena al jugarse la Liguilla)
- `GET /top-scorers?season=` — tabla de goleo

> El parámetro `season` acepta la etiqueta del torneo (`Apertura 2026`) o el año
> (`2026`, devuelve el torneo más reciente de ese año). Sin `season`, se usa la
> temporada vigente. Los partidos pueden filtrarse con `GET /matches?season=`.

## Búsqueda global
- `GET /search?q=&limit=` — **busca equipos, jugadores y estadios** a la vez por nombre (ignora acentos; los que empiezan por la consulta aparecen primero)

## Analítica
- `GET /compare/players?a=&b=&season=` — **compara dos jugadores** lado a lado (goles, asistencias, xG, xA, rating...)
- `GET /compare/teams?a=&b=&season=` — **compara dos equipos** (posición, puntos, registro, goles, xG)
- `GET /predict?home=&away=&season=&prior_strength=` — **predice un partido** con Poisson regularizado + ajuste Dixon-Coles: conserva `probabilities` y agrega `probabilities_raw`, `probabilities_regularized`, `draw_probability`, `expected_goals`, `top_scorelines`, `sample_size`, `prior_strength`, `confidence/uncertainty` y factores explicables
- `GET /power-ranking?season=` — **ranking de poder** de equipos (puntos/partido + diferencia de goles, escala 0-100; xG informativo)

## Perfiles
- `GET /players/{id}/profile?season=` — **perfil completo del jugador** (ficha + bio: edad, nacionalidad con bandera, altura, peso + agregado de temporada + últimos 5 partidos)
- `GET /teams/{id}/profile?season=` — **perfil completo del equipo** (ficha+sede, posición, forma, xG, plantilla, próximo partido y último resultado)
- `GET /players/identity-map` — **diagnóstico del cruce de identidad** ESPN↔365Scores: cuántos jugadores tienen mapeado su id de 365Scores y la cobertura del cruce

## Tiempo real (SSE)
- `GET /live/stream?interval=&max_seconds=` — **marcadores en vivo por streaming** (Server-Sent Events). El servidor empuja un evento `live` con los partidos en curso cuando cambian. Ej: `new EventSource("/live/stream")`

## Jugadores y estadísticas
- `GET /players` — lista
- `GET /players/search?q=&position=&nationality=&team_id=` — **búsqueda y filtros** (ignora acentos)
- `GET /players/top?season=` — mejores por goles
- `GET /players/{id}` — detalle
- `GET /players/{id}/stats?season=` — estadísticas del jugador
- `GET /players/{id}/match-stats?season=` — **historial partido a partido** con stats completas
- `GET /players/{id}/season-stats?season=` — **resumen agregado de la temporada** (minutos, goles, asistencias, xG, xA, rating promedio)
- `GET /players/season-leaders?stat=&season=&min_appearances=` — **tabla de líderes desde la BD** (goals, assists, minutes, xg, xa, rating...)
- `GET /players/leaderboard?metric=&season=&order=&limit=` — **tabla de líderes UNIFICADA**: una sola entrada para cualquier métrica de rendimiento (goals, assists, minutes, shots, xg, xa, rating...) o de disciplina (yellow_cards, red_cards)
- `GET /players/xg-performance?season=&order=over|under` — **goles vs xG**: quién finaliza por encima/debajo de lo esperado
- `GET /players/discipline?season=&order=&at_risk=` — **tabla de disciplina**: tarjetas amarillas/rojas acumuladas por jugador, con riesgo de suspensión (regla Liga MX: 5 amarillas = 1 partido)
- `GET /players/{id}/discipline?season=` — **tarjetas acumuladas de un jugador** y su estado de suspensión
- `GET /players/{id}/form?last=&season=` — **forma reciente del jugador** (últimos N partidos: rating, goles, asistencias, racha de goleo)
- `GET /player-stats?season=` — estadísticas agregadas

## Datos en vivo (365Scores)
- `GET /365scores/matches?week=&status=` — fixtures/resultados frescos
- `GET /365scores/standings` — tabla
- `GET /365scores/teams` — equipos
- `GET /365scores/matches/{game_id}/info` — **ficha del partido: sede, árbitro y cuerpo arbitral**
- `GET /365scores/matches/{game_id}/lineups` — alineaciones con posiciones
- `GET /365scores/matches/{game_id}/probable-lineup` — alineación probable, solo si 365Scores aún no la confirma
- `GET /365scores/matches/{game_id}/lineup-impact` — peso ofensivo de los titulares confirmados
- `GET /365scores/matches/{game_id}/events` — eventos
- `GET /365scores/transfers?status=&year=` — fichajes agrupados por equipo
- `GET /365scores/matches/{game_id}/cards` — tarjetas
- `GET /365scores/matches/{game_id}/player-stats` — **estadísticas COMPLETAS por jugador** (minutos, goles, xG, xA, remates, pases, regates, duelos, intercepciones, rating...) para todos los jugadores
- `GET /365scores/matches/{game_id}/shots` — **mapa de tiros con xG** (cada disparo: xG, xGoT, parte del cuerpo, resultado, coordenadas) + totales de xG por equipo
- `GET /365scores/matches/{game_id}/top-performers` — **mejores jugadores del partido** por posición (local/visitante)
- `GET /365scores/matches/{game_id}/heatmaps` — **mapas de calor por jugador** (URL de imagen)
- `GET /365scores/goalkeepers` — **tabla de porteros** (vallas invictas, goles recibidos, salvadas, penales atajados)
- `GET /365scores/news` — **noticias de Liga MX** (feed propio de 365Scores: título, imagen, url, fecha)
- `GET /365scores/leaders?category_id=` — **líderes de temporada por jugador** en 16 categorías (goles, asistencias, xG, tarjetas, salvadas, valla invicta...)
- `GET /365scores/team-leaders?category_id=` — líderes de temporada por equipo

## Estadios
- `GET /stadiums` — lista de estadios
- `GET /stadiums/{stadium_id}` — detalle de un estadio

## Momios archivados
- `GET /odds?season=&home_team=&away_team=&desde=` — histórico de momios guardados
- `POST /odds` — guarda momios que aporta quien opera la instancia (requiere `X-API-Key`)

## SofaScore (mejor esfuerzo)
SofaScore bloquea las peticiones desde servidores (403 el 31 de diciembre de 2026), así que estas rutas suelen fallar.
- `GET /sofascore/matches` — partidos
- `GET /sofascore/matches/{event_id}` — detalle
- `GET /sofascore/matches/{event_id}/incidents` — incidencias
- `GET /sofascore/matches/{event_id}/lineups` — alineaciones
- `GET /sofascore/player-stats` — estadísticas por jugador
- `GET /matches/{match_id}/sofascore` — detalle de SofaScore de un partido guardado

## Extras
- `GET /extras/highlights` — highlights en **video + miniaturas** de los últimos partidos (TheSportsDB, con Scorebat de respaldo)
- `GET /extras/calendar` — **próximos partidos** con miniatura, sede y horario (TheSportsDB)
- `GET /extras/teams/assets` — escudos/jerseys/estadios (TheSportsDB)
- `GET /extras/teams/{espn_team_id}/assets` — assets de un equipo

## Noticias
- `GET /news` — noticias de Liga MX **unificadas** (RSS de Google/ESPN + feed propio de 365Scores), con **miniatura** (`image_url`) cuando está disponible

## Sincronización
- `POST /sync?source=espn` — recarga los datos (requiere header `X-API-Key`)
- `POST /sync/backfill?year=2025&tournament=Apertura` — **carga una temporada pasada al histórico** sin borrar las demás; la tabla se reconstruye desde los resultados (requiere `X-API-Key`)
- `POST /sync/player-identity?season=&force=` — **reconstruye el mapa de identidad** ESPN↔365Scores (rellena `external_365_id` para emparejar stats por id exacto en vez de por nombre); respeta enlaces manuales salvo `force=true`; se ejecuta solo en cada `POST /sync` (requiere `X-API-Key`)
- `POST /players/{id}/link-365?external_365_id=` — **enlaza a mano** un jugador con su id de 365Scores (para apodos que el cruce automático no resuelve); el enlace se conserva en futuras reconstrucciones (requiere `X-API-Key`)
- `GET /sync/status` — **estado y frescura de los datos** (último sync, si fue exitoso, antigüedad)
