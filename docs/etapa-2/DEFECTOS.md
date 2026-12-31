# Seis defectos técnicos — soluciones independientes

Preparados con asistencia de IA (Viktor), con pruebas de regresión y evidencia
Before/After en cada PR. El titular autorizó los seis y están en `main`. El sync
de GitHub Actions ejecuta `main` contra producción; la API publicada los usa
cuando el titular despliega en Render. Commits y pruebas: [registro](REGISTRO.md).

| Defecto | Causa y evidencia | Solución | Riesgo | PR |
| --- | --- | --- | --- | --- |
| Contacto OpenAPI | `app/main.py` apuntaba a `BRUCEWAYNE0180/ligamx-api-`; la regresión del objeto `info.contact` falla antes. | Enlace a `CAILLOU77/ligamx-api`, sin correo. | Bajo: cambia metadato público. | [#31](https://github.com/CAILLOU77/ligamx-api/pull/31) |
| Apertura 2026 fija | Descripción pública en `app/main.py` prometía ese torneo incluso fuera de 2026; dos casos fallan antes. | Descripción sin torneo fijo; consultar `/season`. Ejemplos y correcciones históricas se conservan. El coordinador retira también la frase de `pyproject.toml`. | Bajo: texto público, sin cambiar lógica de temporada. | [#33](https://github.com/CAILLOU77/ligamx-api/pull/33) |
| Demo con red | `run_sync(..., "demo")` pasaba por enriquecimientos de proveedores. | Salida temprana antes de los enriquecimientos externos; conserva datos sintéticos. Regresión del flujo completo sin permitir red, a cargo del flujo de datos sintéticos. | Cambia los enriquecimientos del modo demo; no elimina integraciones reales. | [#32](https://github.com/CAILLOU77/ligamx-api/pull/32) |
| Temporada SofaScore fija | `SEASON_ID = 96191` se reutilizaba; ocho regresiones fallan antes. Revisión detectó además enlace histórico inseguro por nombres. | Mapa `SOFASCORE_SEASON_IDS` por torneo UTC; sin ID válido no hace peticiones. Sync limitado a temporada y fecha exacta/identidad única; regresión histórica falla antes y pasa después. | Medio: listas vacías si no hay configuración; conservar datos previos. No configurar IDs reales sin autorización del proveedor. Términos restrictivos/403: no se consultó en vivo ni se eludieron bloqueos. | [#34](https://github.com/CAILLOU77/ligamx-api/pull/34) |
| UTC inconsistente | `/season` y `/sync/status` enviaban datetimes sin zona; auditoría encontró otros ocho grupos de rutas. Regresión: 22 fallos antes. | Reutilizar `utc_isoformat`; sufijo `Z` en instantes UTC, rutas raíz y `/v1`, nulos preservados. | **Cambio de contrato JSON:** clientes con formatos rígidos deben adaptarse. Lectura estática del bot Survivor: kickoff/noticias aceptan `Z`, temporada se devuelve como diccionario; no se ejecutó el bot completo. | [#35](https://github.com/CAILLOU77/ligamx-api/pull/35) |
| Recuperación obsoleta | El docstring de `scripts/recover.py` describía una base Render caducable; prueba AST falla antes. | Aclarar Neon (BD), Render (web), escrituras, ensayo en copia y que no restaura backups. Sólo texto; AST verifica sin importar/ejecutar el script. | Bajo en el cambio; **ejecutar el script sí modifica la BD** y requiere autorización en producción. | [#38](https://github.com/CAILLOU77/ligamx-api/pull/38) |

## Límites

Los cinco PRs de correcciones no demo salen de `main`, no unos de otros. Las
pruebas usan datos ficticios/SQLite y mocks; los checks PostgreSQL se ejecutan en
CI con servicios desechables, no con la base real. No hubo pruebas en Render ni
consultas reales a SofaScore. El coordinador registra la prueba combinada de
ramas, incluyendo documentación y demo; pasar por separado no prueba que todos
se integren sin conflictos. Ningún resultado de CI aquí se presume permanente.
