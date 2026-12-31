# Cambio de contrato: sufijo UTC explícito

**Este cambio modifica cadenas JSON que reciben los clientes.** Una fecha como
`2026-07-20T00:00:00` pasa a `2026-07-20T00:00:00Z`. Es el mismo instante UTC,
no una conversión desde hora de México. Los consumidores que comparen cadenas o
usen formatos rígidos sin zona deben adaptarse antes de fusionar/desplegar.
No cambia la base de datos ni los valores nulos.

Se reutiliza `schemas.utc_isoformat`: los datetime sin zona persistidos se
interpretan como UTC; los que tienen offset se convierten a UTC, incluso al
cruzar de año. Los campos afectados (también bajo `/v1`) son:

- `/season`: `first_match_date`.
- `/sync/status`: `last_sync.finished_at`,
  `last_successful_sync.finished_at`, `freshness.last_successful_sync_at`,
  `newest_match_date`.
- `/health`: `timestamp`, generado ahora con reloj UTC explícito.
- `/dashboard`: fechas de partidos próximos/resultados y publicación de noticias.
- `/teams/{id}/form` y `/teams/{id}/profile`: fechas de partidos.
- `/news`: `published_at`, `created_at`.
- `/top-scorers`: `updated_at`.
- `/odds`: `match_date`, `captured_at`.
- `/365scores/matches`: `match_date` producido como datetime por el scraper.

Auditoría: los endpoints de partidos, calendario, próximos partidos, historial
y detalle ya usan `MatchResponse` o `utc_isoformat`. Los campos de fecha civil
(sin hora), cumpleaños, segundos Unix y cadenas originales de proveedores no se
reinterpretan globalmente ni reciben una `Z` inventada.

## Consumidor conocido

Revisión estática de `CAILLOU77/survivor-ligamx-bot`, rama `main`, 2026-12-31:
`src/ligamx_api.py` normaliza el sufijo `Z` a `+00:00` antes de
`datetime.fromisoformat` en su conversión de kickoff y de noticias. También
acepta el formato antiguo sin zona como UTC. `estado_temporada()` devuelve
`/season` como diccionario; no analiza rígidamente `first_match_date`.
No se encontró un parser de `/sync/status` en ese cliente.
Se revisó además `scripts/import_calendario.py` (sin parser ISO propio).
Esto demuestra compatibilidad de esos caminos leídos, no una prueba completa
del bot, de otros clientes ni de producción. Las regresiones de la API cubren
las rutas raíz y `/v1`, datetime naive/aware, cambio de año y nulos, sin red.
