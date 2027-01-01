# Cambios

Cambios que nota quien usa, instala o aporta al proyecto. Lo anterior a la 1.0.0 se
agrupa por la fecha en que cada cambio llegó a `main`.

## Sin publicar

Nada por ahora.

## 1.0.0 (1 de enero de 2027)

Primera versión publicada. Incluye también todo lo anterior de este archivo.

- Licencia MIT para el código y la documentación propios, con los materiales de terceros excluidos.
- Se retira el PDF del calendario; se enlaza el original de la Liga MX.
- Inventario de fuentes y derechos, con una auditoría de permisos por proveedor.
- Ejemplos con cURL, Python y JavaScript, y datos ficticios que se cargan sin internet.
- Guías de inicio en español e inglés, catálogo completo de rutas y guía de operación.
- Guía para contribuir, política de seguridad, código de conducta y plantillas.
- El contacto de OpenAPI apunta al repositorio mantenido, sin publicar correo (#31).
- OpenAPI ya no promete Apertura 2026: remite a `/season` para conocer el torneo vigente y los datos cargados (#33).
- `recover.py` documenta Neon como base de datos, Render como servicio web y las precauciones antes de ejecutarlo (#38).
- La fuente `demo` de `/sync` carga sus datos sin conectar con ningún proveedor (#32).
- **Cambio de contrato:** las fechas UTC de metadatos, resúmenes, noticias, goleadores, momios y partidos 365Scores incluyen `Z`, también bajo `/v1` (#35).
- SofaScore exige configurar `SOFASCORE_SEASON_IDS` por torneo UTC; sin esa configuración omite las consultas de temporada y conserva los identificadores guardados (#34).
- Modo sintético opcional (`LIGAMX_DATA_MODE=synthetic`): todas las rutas responden con datos propios, sin internet; viene apagado (#39).
- `pip install .` funciona y el paquete se comprueba fuera del clon en Linux, macOS y Windows (#40, #50).
- 365Scores: un resultado final válido ya no queda oculto por un calendario atrasado (#48).
- `week_number` distingue las jornadas dobles completas; los partidos ya guardados conservan su número (#49).

## 31 de diciembre de 2026

### Corregido

- Un fallo de ESPN o 365Scores ya no borra datos guardados ([#23](https://github.com/CAILLOU77/ligamx-api/pull/23)).
- La sincronización usa el formato de fechas que ESPN acepta hoy y protege la tabla vigente
  ([#25](https://github.com/CAILLOU77/ligamx-api/pull/25)).
- `DATABASE_URL` funciona con los prefijos habituales de PostgreSQL
  ([#20](https://github.com/CAILLOU77/ligamx-api/pull/20)).
- `/season` cuenta solo los partidos del torneo cargado ([#19](https://github.com/CAILLOU77/ligamx-api/pull/19)).
- Docker migra la base antes de arrancar y `migrate.py` rechaza bases incompletas
  ([#21](https://github.com/CAILLOU77/ligamx-api/pull/21)).

### Cambiado

- Dos sincronizaciones no pueden ejecutarse a la vez en PostgreSQL
  ([#22](https://github.com/CAILLOU77/ligamx-api/pull/22), [#26](https://github.com/CAILLOU77/ligamx-api/pull/26)).
- `POST /sync` informa `data_status` y `stale_sources` ([#23](https://github.com/CAILLOU77/ligamx-api/pull/23)).
- La caché sigue funcionando si Redis se cae ([#24](https://github.com/CAILLOU77/ligamx-api/pull/24)).
- El CI exige al menos 80 % de cobertura ([#18](https://github.com/CAILLOU77/ligamx-api/pull/18)).

## 30 de diciembre de 2026

- La caché ya no guarda respuestas con una duración igual o menor que cero
  ([#15](https://github.com/CAILLOU77/ligamx-api/pull/15)) y caduca bien las respuestas lentas
  ([#14](https://github.com/CAILLOU77/ligamx-api/pull/14)).

## Agosto de 2026

- Se corrige la numeración de jornadas del Apertura 2026 ([#8](https://github.com/CAILLOU77/ligamx-api/pull/8),
  [#9](https://github.com/CAILLOU77/ligamx-api/pull/9), [#10](https://github.com/CAILLOU77/ligamx-api/pull/10),
  [#11](https://github.com/CAILLOU77/ligamx-api/pull/11)).
- `/predict` modera las probabilidades al inicio del torneo ([#3](https://github.com/CAILLOU77/ligamx-api/pull/3),
  [#7](https://github.com/CAILLOU77/ligamx-api/pull/7)).
- Las suspensiones consideran rojas y ciclos de amarillas ([#4](https://github.com/CAILLOU77/ligamx-api/pull/4),
  [#5](https://github.com/CAILLOU77/ligamx-api/pull/5)).

## Julio de 2026

- Cada partido conserva un identificador estable entre sincronizaciones
  ([#1](https://github.com/CAILLOU77/ligamx-api/pull/1)).
