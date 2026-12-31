# Etapa 2 · Registro de cierre

Licencia, documentación bilingüe, colaboración, auditoría de proveedores y defectos. Punto de partida: `main` en
`3b0cfdd89336fddf12668b60f8b5f85d4416f115`. Estado al 31 de diciembre de 2026.

Lo que está en `main` se distingue aquí de lo que está **preparado, sin fusionar**. El detalle de cada PR en GitHub
prevalece si cambia después de esta fecha.

## Integrado en `main`

Autorizado por el titular y fusionado en este orden. Los checks de `main` pasaron después de cada integración.

| PR | Contenido | Commit en `main` |
|---|---|---|
| [#27](https://github.com/CAILLOU77/ligamx-api/pull/27) | Inventario de fuentes y derechos | `b97f448` |
| [#28](https://github.com/CAILLOU77/ligamx-api/pull/28) | Ejemplos en cURL, Python y JavaScript con datos ficticios | `7ece307` |
| [#29](https://github.com/CAILLOU77/ligamx-api/pull/29) | Contribución, seguridad, conducta, plantillas y cambios | `bb41cb4` |
| [#30](https://github.com/CAILLOU77/ligamx-api/pull/30) | Guías en español e inglés, catálogo y operación | `7dd5400` |
| [#36](https://github.com/CAILLOU77/ligamx-api/pull/36) | Licencia MIT, `NOTICE.md`, metadatos de autoría y retiro del PDF | `23b811f` |

Ninguno cambió `app/`, `alembic/`, `render.yaml` ni la sincronización.

## Preparado, sin fusionar

Requieren autorización del titular: la sincronización programada ejecuta el código de `main` contra producción.

| PR | Contenido | Efecto al fusionar y desplegar |
|---|---|---|
| [#37](https://github.com/CAILLOU77/ligamx-api/pull/37) | [Auditoría de proveedores](../PROVEEDORES.md) y este registro | Ninguno, solo documentación |
| [#31](https://github.com/CAILLOU77/ligamx-api/pull/31) | Enlace de contacto correcto en OpenAPI | Solo texto |
| [#33](https://github.com/CAILLOU77/ligamx-api/pull/33) | Descripción sin «Apertura 2026» fija | Solo texto |
| [#38](https://github.com/CAILLOU77/ligamx-api/pull/38) | Ayuda de `recover.py` y registro de los seis defectos | Solo documentación |
| [#32](https://github.com/CAILLOU77/ligamx-api/pull/32) | `demo` sin conexiones externas | Solo la fuente `demo` |
| [#35](https://github.com/CAILLOU77/ligamx-api/pull/35) | Fechas UTC con `Z` explícita | **Cambia el formato** de fechas que hoy salen sin `Z` |
| [#34](https://github.com/CAILLOU77/ligamx-api/pull/34) | Temporada de SofaScore configurable | Sin `SOFASCORE_SEASON_IDS` **deja de consultar** eventos de temporada en SofaScore; conserva los identificadores guardados |
| [#39](https://github.com/CAILLOU77/ligamx-api/pull/39) | Adaptadores configurables y modo sintético | Apagado por defecto; depende de #32 |

## Pruebas ejecutadas

| Comprobación | Dónde | Resultado |
|---|---|---|
| Suite de `main` en `23b811f` | GitHub Actions | 472 correctas, 25 omitidas; cobertura **81.65 %** de líneas y ramas (mínimo 80 %) |
| Pruebas de PostgreSQL de `main` | GitHub Actions | 38 correctas; incluyen las 25 omitidas arriba |
| Ruff y mypy de `main` | GitHub Actions | Sin errores |
| Guía rápida de `main` | Ubuntu, macOS y Windows | Correcta |
| Los ocho PR preparados, combinados | Debian 12, PostgreSQL y Redis locales | 566 correctas, 0 omitidas; cobertura 84.66 %; Ruff y mypy sin errores |
| Modo sintético con la red bloqueada por el sistema | Linux | 217 de 217 operaciones documentadas responden 200; 0 intentos de conexión |
| `demo` con la red bloqueada | Linux | Antes, 21 intentos a 5 dominios; con #32, 0 |

La combinación tuvo un conflicto de texto en `app/routers/health.py`, entre #35 y #39. Se resolvió solo en la copia de
prueba, conservando los dos cambios; hay que repetirlo al fusionar el segundo.

El modo sintético completo no se probó en macOS ni Windows. No se probaron los proveedores reales con estos PR.

La cobertura total no significa cobertura uniforme: ESPN (49 %), 365Scores (35 %) y `sync_service` (82 %) seguían
por debajo del 90 % propuesto al cerrar la etapa 1.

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
