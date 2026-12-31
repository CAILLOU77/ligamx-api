# Etapa 2 · Registro de cierre

Licencia, documentación bilingüe, colaboración, auditoría de proveedores y defectos. Punto de partida: `main` en
`3b0cfdd89336fddf12668b60f8b5f85d4416f115`. Estado al 31 de diciembre de 2026.

El detalle de cada PR en GitHub prevalece si algo cambia después de esta fecha.

## Integrado en `main`

### Licencia, guías y colaboración

Autorizado por el titular y fusionado en este orden. Los checks de `main` pasaron después de cada integración.

| PR | Contenido | Commit en `main` |
|---|---|---|
| [#27](https://github.com/CAILLOU77/ligamx-api/pull/27) | Inventario de fuentes y derechos | `b97f448` |
| [#28](https://github.com/CAILLOU77/ligamx-api/pull/28) | Ejemplos en cURL, Python y JavaScript con datos ficticios | `7ece307` |
| [#29](https://github.com/CAILLOU77/ligamx-api/pull/29) | Contribución, seguridad, conducta, plantillas y cambios | `bb41cb4` |
| [#30](https://github.com/CAILLOU77/ligamx-api/pull/30) | Guías en español e inglés, catálogo y operación | `7dd5400` |
| [#36](https://github.com/CAILLOU77/ligamx-api/pull/36) | Licencia MIT, `NOTICE.md`, metadatos de autoría y retiro del PDF | `23b811f` |

Ninguno de estos cinco cambió `app/`, `alembic/`, `render.yaml` ni la sincronización.

### Proveedores, defectos y modo sintético

El titular autorizó después estos ocho PR, en este orden. La API publicada los usa cuando él despliega en Render; la
sincronización programada ejecuta directamente el código de `main`.

| PR | Contenido | Commit en `main` | Efecto en producción |
|---|---|---|---|
| [#37](https://github.com/CAILLOU77/ligamx-api/pull/37) | [Auditoría de proveedores](../PROVEEDORES.md) y primera versión de este registro | `3d301c9` | Ninguno, solo documentación |
| [#31](https://github.com/CAILLOU77/ligamx-api/pull/31) | Enlace de contacto correcto en OpenAPI | `3e3d7e1` | Solo texto |
| [#33](https://github.com/CAILLOU77/ligamx-api/pull/33) | Descripción sin «Apertura 2026» fija | `24d1b46` | Solo texto |
| [#38](https://github.com/CAILLOU77/ligamx-api/pull/38) | Ayuda de `recover.py` y [registro de los seis defectos](DEFECTOS.md) | `6a3b58e` | Solo documentación |
| [#32](https://github.com/CAILLOU77/ligamx-api/pull/32) | `demo` sin conexiones externas | `9c643e8` | Solo la fuente `demo` |
| [#35](https://github.com/CAILLOU77/ligamx-api/pull/35) | Fechas UTC con `Z` explícita | `60000d3` | **Cambia el formato** de las fechas que salían sin `Z` |
| [#34](https://github.com/CAILLOU77/ligamx-api/pull/34) | Temporada de SofaScore configurable | `753fdab` | Sin `SOFASCORE_SEASON_IDS` **deja de consultar** eventos de temporada en SofaScore; conserva los identificadores guardados |
| [#39](https://github.com/CAILLOU77/ligamx-api/pull/39) | Adaptadores configurables, modo sintético y esta actualización del registro | el de #39 | Apagado por defecto |

## Pruebas ejecutadas

| Comprobación | Dónde | Resultado |
|---|---|---|
| Suite de `main` en `23b811f` | GitHub Actions | 472 correctas, 25 omitidas; cobertura **81.65 %** de líneas y ramas (mínimo 80 %) |
| Pruebas de PostgreSQL de `main` | GitHub Actions | 38 correctas; incluyen las 25 omitidas arriba |
| Ruff y mypy de `main` | GitHub Actions | Sin errores |
| Guía rápida de `main` | Ubuntu, macOS y Windows | Correcta |
| Los trece PR juntos, en la rama de #39 | Debian 12, PostgreSQL y Redis locales | 566 correctas, 0 omitidas; cobertura 84.66 %; Ruff y mypy sin errores |
| Modo sintético con la red bloqueada por el sistema | Linux | 217 de 217 operaciones documentadas responden 200; 0 intentos de conexión |
| `demo` con la red bloqueada | Linux | Antes, 21 intentos a 5 dominios; con #32, 0 |

#35 y #39 chocaban en una línea de `/health`. Se resolvió en #39 conservando los dos cambios: la fecha con `Z` y los
campos del modo sintético.

El modo sintético completo no se probó en macOS ni Windows. No se probaron los proveedores reales con estos PR.

La cobertura total no significa cobertura uniforme: en esa corrida, ESPN (48 %), 365Scores (35 %) y
`sync_service` (87 %) siguen por debajo del 90 % propuesto en la etapa 1.

## Permisos

**Comprobado**

- GitHub reconoce la licencia MIT. Cubre el código y la documentación propios; los materiales de terceros quedan
  excluidos en [NOTICE.md](../../NOTICE.md).
- El titular declaró que las cuatro identidades del historial son suyas y que dirigió personalmente a los asistentes.
- Los reportes privados de vulnerabilidades están activos.
- El PDF del calendario ya no está en `main`; sigue en el historial de Git.
- openfootball publica historial de Liga MX bajo CC0. No cubre los datos actuales.

**Pendiente**

- Ningún proveedor en uso tiene verificada una autorización completa para servir sus datos actuales a terceros. Los de
  ESPN y 365Scores publican condiciones restrictivas. Detalle y evidencia: [auditoría](../PROVEEDORES.md).
- No se contactó a ningún proveedor. La auditoría incluye una plantilla de solicitud.
- Esta revisión es técnica, no asesoría legal.

## Riesgos y pendientes

- **Permisos de datos**, lo anterior: es el riesgo principal para presentar el proyecto como legítimo.
- **Sincronización programada:** `sync.yml` está activa cada 2 horas, pero al 31 de diciembre, 23:00 UTC,
  GitHub no había lanzado la ejecución de las 22:00. La última correcta fue manual y terminó a las 21:02 UTC.
- **Contacto de conducta:** falta un correo profesional del titular. No se publicó ninguno.
- **Fuentes que fallan desde GitHub Actions:** SofaScore, TheSportsDB y las noticias RSS. Se conservan los datos previos.
- **Paquete de Python:** `pip install .` falla porque el proyecto tiene varias carpetas en la raíz. La instalación
  documentada, con `requirements.txt`, funciona.
- **Correo personal:** los commits anteriores a este cierre lo contienen en el historial público; el titular decidió no
  reescribirlo.
- **Revisión:** ninguna otra persona revisó estos cambios.

## Uso de inteligencia artificial

Viktor, un asistente de IA, preparó los cambios, las pruebas y los documentos de esta etapa. El titular definió el
alcance y autorizó los merges. Las revisiones internas también las hizo IA. Kiro y GitHub Copilot se usaron antes, bajo
la dirección del titular. Más detalle: [fuentes y derechos](../FUENTES.md#uso-de-asistentes-de-ia).

## Fuera de esta etapa

No se eliminó ninguna integración, no se modificó la configuración de producción, no se publicó ninguna versión y no se
reescribió el historial. La etapa 3 y la candidatura no han comenzado.
