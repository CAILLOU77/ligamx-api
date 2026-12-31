# Contribuir

[English summary](#english-summary)

Gracias por ayudar. Puedes corregir un error, mejorar la documentación o proponer una función. Si el cambio
es grande, abre primero una [propuesta](https://github.com/CAILLOU77/ligamx-api/issues/new/choose).

El código usa la [licencia MIT](LICENSE). Al enviar un cambio aceptas publicarlo con ella y confirmas que tienes derecho a
hacerlo. No copies código con otra licencia ni [materiales de terceros](NOTICE.md). Si usaste un asistente de IA, dilo en
el PR y revisa lo que generó.

## Preparar el entorno

Necesitas Git y Python 3.12. Haz un fork y clónalo:

```bash
git clone https://github.com/TU_USUARIO/ligamx-api.git
cd ligamx-api
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements-dev.txt
cp .env.example .env
python scripts/migrate.py
python examples/cargar_datos.py
```

No necesitas claves, internet ni acceso a producción para desarrollar y probar. Usa SQLite y los datos ficticios.

## Comprobar un cambio

Son los mismos comandos que ejecuta el CI:

```bash
ruff check .
mypy app/
python -m pytest --cov=app --cov-branch --cov-report=term-missing
```

La cobertura mínima global es 80 %. Algunas pruebas de caché se omiten si no tienes `redis-server` instalado.

Si tocas la sincronización o las migraciones, prueba también con PostgreSQL. **Usa una base local
desechable**: la primera variable crea y borra esquemas propios.

```bash
INSTALL_DATABASE_URL=postgresql://ligamx:ligamx-local@localhost:5432/ligamx \
  python -m pytest tests/test_installation.py
TEST_POSTGRES_URL=postgresql://ligamx:ligamx-local@localhost:5432/ligamx \
  python -m pytest tests/test_sync_integrity_postgres.py tests/test_sync_logging_integrity.py
```

## Enviar el cambio

1. Crea una rama desde `main`: `fix/…` para errores, `feat/…` para funciones, `docs/…` para
   documentación o `test/…` para pruebas.
2. Haz un solo cambio por PR y agrega una prueba si cambias el comportamiento.
3. Actualiza la documentación afectada. Si cambias un comando de `README.md`, cambia también `README.en.md`.
4. Añade una línea en `CHANGELOG.md`, en «Sin publicar», si quien usa la API notará el cambio.
5. Abre el PR y completa la plantilla.

### Qué se revisa

- El CI está en verde y la prueba nueva falla sin el cambio.
- No se rompen rutas, parámetros ni campos existentes. Un cambio incompatible se discute antes.
- Las pruebas usan datos ficticios y no llaman a proveedores.
- No hay claves, archivos `.env`, bases de datos ni respuestas reales de proveedores.
- Un proveedor o archivo externo nuevo queda registrado en [docs/FUENTES.md](docs/FUENTES.md).

El mantenedor revisa cuando puede; no hay un plazo garantizado.

## Ejemplo de una corrección pequeña

Supón que `GET /teams/search?q=ejemplo` no encuentra «Club Ejemplo»:

```bash
git switch -c fix/busqueda-equipos
# 1. Escribe la prueba en tests/test_endpoints.py y comprueba que falla
python -m pytest tests/test_endpoints.py -k search
# 2. Corrige app/routers/teams.py y comprueba que pasa
python -m pytest tests/test_endpoints.py -k search
# 3. Ejecuta todas las comprobaciones de arriba
git commit -am "fix(equipos): encontrar nombres parciales"
git push -u origin fix/busqueda-equipos
```

## Reportes

- Error o propuesta: usa las [plantillas](https://github.com/CAILLOU77/ligamx-api/issues/new/choose).
- Vulnerabilidad: sigue [SECURITY.md](SECURITY.md). No publiques los detalles en un issue.
- Convivencia: [CODE_OF_CONDUCT.md](CODE_OF_CONDUCT.md).

## English summary

Issues and pull requests in English are welcome. Set up the project with the commands above, work on a branch
created from `main`, add a test for every behaviour change, and run `ruff check .`, `mypy app/` and `python -m pytest`.
Use fictional data only: never include keys, connection strings, databases or real provider responses.
Do not break existing routes, parameters or fields without discussing it first. By contributing you agree to publish
your change under the [MIT licence](LICENSE) and confirm you have the right to do so. Disclose any use of AI assistants. Report vulnerabilities as described in [SECURITY.md](SECURITY.md).
