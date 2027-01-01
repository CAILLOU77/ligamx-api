# PR A · Instalación por paquete

Preparado por **Viktor, asistente de IA**. No supone revisión ni aprobación de
Brandon. Base: `7f31f2206d768190ceacbd8aacc49e374a27442b`.
Comprobación: 1 de enero de 2027, UTC; Linux x86_64 7.3.4, glibc 2.36,
Python 3.12.16, pip 26.3.1 y constructor aislado setuptools 84.2.1.

## Diagnóstico antes del cambio

Se hizo un clon limpio local de la base y se crearon dos entornos fuera del clon,
sin reutilizar sus paquetes:

| Entorno | Comando | Resultado |
|---|---|---|
| A | `python -m pip install -r requirements.txt` y `python -m pip check` | Correctos |
| A | `python scripts/migrate.py` y `python examples/cargar_datos.py` | SQLite nueva: migraciones correctas; 3 equipos ficticios, 2 temporadas y 4 partidos |
| B | `python -m pip install .` | Salida 1: detección ambigua de paquetes |
| B | `python -m pip wheel . --no-deps --wheel-dir /tmp/wheel-antes` | Mismo fallo; no existe wheel que inspeccionar |

Primer error completo de pip, con el destino local normalizado a `<clon>`:

```text
Processing <clon>
  Installing build dependencies: started
  Installing build dependencies: finished with status 'done'
  Getting requirements to build wheel: started
  Getting requirements to build wheel: finished with status 'error'
  error: subprocess-exited-with-error

  × Getting requirements to build wheel did not run successfully.
  │ exit code: 1
  ╰─> [14 lines of output]
      error: Multiple top-level packages discovered in a flat-layout: ['app', 'alembic'].

      To avoid accidental inclusion of unwanted files or directories,
      setuptools will not proceed with this build.

      If you are trying to create a single distribution with multiple packages
      on purpose, you should not rely on automatic discovery.
      Instead, consider the following options:

      1. set up custom discovery (`find` directive with `include` or `exclude`)
      2. use a `src-layout`
      3. explicitly set `py_modules` or `packages` with a list of names

      To find more information, look for "package discovery" on setuptools docs.
      [end of output]

  note: This error originates from a subprocess, and is likely not a problem with pip.
ERROR: Failed to build 'file:///<clon>' when getting requirements to build wheel
```

Las dependencias de construcción se descargaron correctamente: no fue un fallo
de conexión. Antes de editar se revisaron los módulos y sus accesos a archivos.
El modo sintético genera los datos desde Python; Swagger utiliza los recursos de
la dependencia `swagger-ui-py`.

## Decisión mínima

Se incluye explícitamente `app` y sus subpaquetes, incluidos los servicios sin
`__init__.py`, además de `sync.py`, que referencia el planificador existente.
No se ejecutó ese módulo. No se borraron carpetas ni se cambiaron dependencias,
adaptadores, rutas públicas o mecanismos de migración.

El wheel contiene únicamente código `app/**/*.py`, `sync.py`, metadatos de la
distribución y los avisos LICENSE/NOTICE. La prueba aplica una lista positiva:
no admite bases locales, `.env`, pruebas, documentación privada, archivos de
proveedores ni recursos deportivos. `build/`, `dist/` y `*.egg-info/` se ignoran
en Git para no contaminar el lint con copias generadas.

## Regresión reproducible y resultado

Desde la raíz de un clon, con Python 3.12 y acceso al índice de paquetes:

```bash
python scripts/probar_paquete.py
```

El control se incorpora al flujo existente **Instalacion limpia**. No necesita
pytest ni instalar requirements previamente:

1. Crea dos entornos temporales independientes del clon.
2. Instala el proyecto directamente en el primero y ejecuta `pip check`.
3. Construye e inspecciona el wheel, mostrando su inventario y constructor.
4. Instala únicamente el wheel y sus dependencias declaradas en el segundo;
   vuelve a ejecutar `pip check`.
5. Desde otra carpeta inicia el servidor con `python -I`, sin `PYTHONPATH`.
   Comprueba que `app.__file__` pertenece al entorno instalado.
6. Usa `LIGAMX_DATA_MODE=synthetic`, `RUN_SCHEDULER=false`, Redis deshabilitado
   y una SQLite nueva con ruta absoluta. El entorno del servidor no hereda
   credenciales ni destinos de bases de datos.
7. Verifica HTTP 200 y JSON en `/health` y `/teams`, el encabezado
   `X-Data-Source: synthetic`, `fictional: true`, diez identificadores distintos
   y el formato de equipo (`id`, `name`, `short_name`, `city`, `logo_url`, `stadium`).
   También verifica readiness y el CSS local de Swagger.
8. Detiene el proceso y elimina los entornos y la base temporal.

Salida relevante observada:

```text
Generator: setuptools (84.2.1)
No broken requirements found.
/health: ok; /teams: 10 equipos ficticios; origen: synthetic
app instalada: <temporal>/wheel/lib/python3.12/site-packages/app/__init__.py
Instalación directa y wheel: correctos; servidor detenido.
```

Durante el servidor se bloquea `socket.connect` a destinos distintos de loopback.
Es una protección de la prueba, **no** una verificación de aislamiento de red a
nivel de kernel. La descarga e instalación de dependencias sí necesitan red.
No se afirma que el bot completo ni producción estén verificados.

## Controles y límites

- `python -m pytest tests/test_installation.py`: **7 aprobadas** (SQLite).
- `ruff check .`: correcto, después de ignorar artefactos generados.
- `mypy app/`: correcto, 49 archivos.
- Suite con ramas: **526 aprobadas, 33 omitidas, 1 fallida; 83.80 %**.
  Las omisiones corresponden a servicios locales no configurados (PostgreSQL y
  Redis). La prueba `tests/test_api.py::test_season_endpoint` espera Apertura
  independientemente del calendario: desde enero la API devuelve Clausura.
  Se reprodujo **también en la base sin cambios** con el mismo comando dirigido.
  No se cambió la semántica de `/season` para ocultarlo. El PR de cierre podrá
  fijar el reloj de esa prueba; mientras tanto se declara el fallo.
- No se ejecutaron Docker, PostgreSQL ni Redis en esta comprobación local;
  sus controles existentes permanecen intactos en CI.
- Comprobación ejecutada en Linux/Python 3.12. Después, «Instalacion limpia» añadió
  macOS y Windows con Python 3.12 (#45). Otras versiones de Python siguen sin
  verificar para la instalación por wheel.
- La instalación con requirements y sus instrucciones ES/EN se conservan.
  El wheel ofrece el servicio; las migraciones administradas y los scripts de
  operación siguen ejecutándose desde el clon documentado.
- No se cambió producción, el cron, secretos, el bot externo ni los workflows
  de sincronización o backfill. No se publicó paquete, versión ni se hizo merge.
