# Probar el cliente desde fuera del repositorio

Esta guía sirve para una revisión propia o una prueba voluntaria futura. **No
se ha contactado a nadie ni se ha obtenido feedback externo.** No requiere
cuentas, claves, datos deportivos reales ni servicios de producción.

## 1. Arrancar una copia local sintética

Necesitas Git y Python 3.12. Instalar dependencias requiere internet; las
consultas de la demo usan solo `127.0.0.1`. Los comandos siguientes crean un
clon limpio, sin `.env` previo, de la rama `docs/etapa-3-candidatura` para revisar
este PR. Empieza en una carpeta que aún no contenga `ligamx-api`. Después de una
eventual fusión podrá omitirse `--branch docs/etapa-3-candidatura` para usar
`main`. Se conserva la instalación con requirements del [README](../../README.md);
no presupone que `pip install .` ya funcione.

En bash/zsh:

```bash
git clone --branch docs/etapa-3-candidatura https://github.com/CAILLOU77/ligamx-api.git
cd ligamx-api
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements-dev.txt
export LIGAMX_DATA_MODE=synthetic
export RUN_SCHEDULER=false
export RATE_LIMIT_ENABLED=false
export DATABASE_URL="sqlite:///$(python -c 'import pathlib,tempfile; print(pathlib.Path(tempfile.mkdtemp(prefix="ligamx-voluntaria-")) / "demo.db")')"
python -c 'import os; print("Destino temporal nuevo:", os.environ["DATABASE_URL"])'
python -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

**Antes del último comando**, verifica que el destino impreso es el directorio
temporal nuevo `ligamx-voluntaria-*`, no una URL remota ni una base existente.
No hacen falta migraciones ni sincronización: el arranque sintético carga su
escenario propio. No ejecutes `/sync`, `sync.yml` ni `backfill.yml`.

En PowerShell, ejecuta los mismos `git clone` y `cd`, usa `py -3.12 -m venv .venv` y
`.venv\Scripts\Activate.ps1`; instala el mismo requirements y configura:

```powershell
$env:LIGAMX_DATA_MODE = "synthetic"
$env:RUN_SCHEDULER = "false"
$env:RATE_LIMIT_ENABLED = "false"
$demo = Join-Path ([IO.Path]::GetTempPath()) ("ligamx-voluntaria-" + [guid]::NewGuid())
New-Item -ItemType Directory -Path $demo | Out-Null
$env:DATABASE_URL = "sqlite:///" + (Join-Path $demo "demo.db").Replace('\', '/')
Write-Output "Destino temporal nuevo: $env:DATABASE_URL"
python -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

Se documentan ambas plataformas; esta propuesta verifica el nuevo recorrido
en Linux, no afirma haberlo ejecutado en macOS o Windows.

## 2. Consultar desde otra carpeta

En una **segunda terminal**, copia
[`examples/consultar_sintetico.py`](../../examples/consultar_sintetico.py) a una
carpeta ajena al clon y ejecútalo desde allí con Python 3.12. Puedes usar otro
intérprete limpio: el cliente solo depende de la biblioteca estándar, no
importa `app`, no necesita instalar el paquete y no requiere `PYTHONPATH`.

Por ejemplo, en bash/zsh, empezando en la raíz del clon:

```bash
CLIENTE_DIR="$(mktemp -d -t ligamx-cliente-XXXXXX)"
cp examples/consultar_sintetico.py "$CLIENTE_DIR/"
cd "$CLIENTE_DIR"
python3.12 -I consultar_sintetico.py --base-url http://127.0.0.1:8000
curl --fail -i http://127.0.0.1:8000/teams
```

En PowerShell puedes copiar el mismo archivo con `Copy-Item`, cambiar de
carpeta con `Set-Location` y usar `py -3.12 -I consultar_sintetico.py`; para la
consulta HTTP usa `curl.exe --fail -i http://127.0.0.1:8000/teams`.

El cliente comprueba `/health`, la cabecera `X-Data-Source: synthetic` en ambas
respuestas y que `/teams` sea un array de objetos con `id` entero y `name`.
Imprime el número de equipos y el primero. En `liga-imaginaria-v1` se esperan
**10 equipos ficticios**, con `fictional: true`, no los tres del ejemplo mínimo
antiguo. El nombre e ID se leen de la respuesta, no se codifican en el cliente.
Rechaza URLs ajenas a loopback, respuestas sin procedencia y redirecciones.

Para terminar, Ctrl+C en la terminal del servidor. Las carpetas temporales
contienen únicamente tu copia del cliente y la SQLite nueva. No borres
archivos de ninguna base que no hayas creado para esta prueba.

## 3. Feedback voluntario, solo con autorización

Propuesta de invitación **no enviada**:

> ¿Quieres probar esta guía con datos ficticios? Consulta `/teams` y dime qué
> esperabas ver, qué viste y dónde te atascaste. No necesitas cuenta ni claves.
> Puedes parar cuando quieras. Solo publicaré tu comentario o tu nombre si me
> das permiso; una prueba puntual no te presentará como usuario habitual.

Plantilla para un resultado real (hoy **pendiente**, no rellenar con ejemplos):

| Dato | Resultado de la persona |
|---|---|
| Fecha, SHA y sistema/Python | Pendiente |
| Pasos ejecutados y respuesta de `/teams` | Pendiente |
| Atasco, mensaje exacto y pasos mínimos | Pendiente |
| ¿Autoriza cita? ¿Con nombre, alias o anónima? | Pendiente |
| Diagnóstico y prioridad, si existe un defecto | Pendiente |
| Enlace a corrección y prueba antes/después | Pendiente |

No compartas correos, claves, `.env`, URLs de bases ni respuestas de proveedores.
Si falla la instalación, conserva el error real sin credenciales; si la API no
arranca, revisa el puerto, las variables y la ruta temporal. No cambies una BD
compartida para que el ejemplo pase.

## Prueba automatizada del cliente

```bash
python -m pytest -q tests/test_cliente_sintetico.py
```

Esta prueba ejecuta el archivo en otra carpeta, con `-I`, frente a un servidor
HTTP local de respuestas inventadas; incluye fallos de procedencia, esquema y
redirección. Es distinta de la comprobación manual contra la API real en modo
sintético y de la [prueba exhaustiva sin red](../MODO_SINTETICO.md).
