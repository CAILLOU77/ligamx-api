# Ejecutar la API completamente sin internet

**Solo para demostrar con datos propios, no para mostrar resultados reales de
Liga MX.** Revisa [ARQUITECTURA.md](ARQUITECTURA.md) para contratos, seguridad,
compatibilidad, límites y autorización de despliegue. No uses claves ni URLs de
producción en esta guía.

## 1. Instalar antes de cortar la red

Necesitas Git y Python 3.12. Desde un clon de la rama de esta propuesta:

```bash
git clone --branch feat/modo-sintetico https://github.com/CAILLOU77/ligamx-api.git
cd ligamx-api
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements-dev.txt
```

En Windows usa `py -3.12 -m venv .venv` y
`.venv\Scripts\Activate.ps1`. `requirements-dev.txt` incluye las dependencias
runtime y las de la prueba exhaustiva. Una vez terminada esta instalación,
puedes desconectar internet: no hay descargas diferidas, CDN ni servicios de
base de datos que instalar durante el arranque.

## 2. Seleccionar el escenario y una SQLite nueva

En bash/zsh:

```bash
export LIGAMX_DATA_MODE=synthetic
export DATABASE_URL=sqlite:///./demo-propia.db
export RUN_SCHEDULER=false
export RATE_LIMIT_ENABLED=false
export SYNC_API_KEY=clave-solo-para-demo-local
python examples/cargar_datos.py
python -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

En PowerShell, antes de los mismos dos comandos Python:

```powershell
$env:LIGAMX_DATA_MODE = "synthetic"
$env:DATABASE_URL = "sqlite:///./demo-propia.db"
$env:RUN_SCHEDULER = "false"
$env:RATE_LIMIT_ENABLED = "false"
$env:SYNC_API_KEY = "clave-solo-para-demo-local"
```

No hace falta ejecutar migraciones para esta SQLite nueva. La app también
carga automáticamente el mismo escenario si omites `examples/cargar_datos.py`.
Repetir el cargador es idempotente. Si encuentra datos ajenos, se detiene:
**elige otro nombre de archivo; no borres ni vacíes la BD detectada**.

Sin `DATABASE_URL`, este modo usa `synthetic.db`, separado del `ligamx.db`
predeterminado. Un `.env` existente puede fijar otra URL: configura siempre el
entorno explícito de arriba. Redis se ignora aunque estuviera configurado; el
scheduler en `true` se rechaza. No necesitas definir overrides por proveedor.

## 3. Recorrer las funcionalidades

Abre `http://127.0.0.1:8000/docs`: Swagger y su JS/CSS son locales. En otra
terminal (o con el navegador) consulta:

```bash
curl -i http://127.0.0.1:8000/health
curl http://127.0.0.1:8000/teams
curl http://127.0.0.1:8000/standings
curl 'http://127.0.0.1:8000/matches?status=live'
curl http://127.0.0.1:8000/matches/101/full
curl http://127.0.0.1:8000/players/9/profile
curl 'http://127.0.0.1:8000/predict?home=1&away=2'
curl http://127.0.0.1:8000/liguilla/results
curl http://127.0.0.1:8000/365scores/matches/101/shots
curl http://127.0.0.1:8000/365scores/matches/142/probable-lineup
curl http://127.0.0.1:8000/news
curl http://127.0.0.1:8000/odds
curl -N 'http://127.0.0.1:8000/live/stream?interval=1&max_seconds=2'
curl -X POST -H 'X-API-Key: clave-solo-para-demo-local' http://127.0.0.1:8000/sync
curl -X POST -H 'X-API-Key: clave-solo-para-demo-local' 'http://127.0.0.1:8000/sync/backfill?year=2099&tournament=Clausura'
```

Hay diez clubes inventados (por ejemplo Faros de Bruma), doce atletas por club,
dos temporadas de 2099, eventos y alineaciones guardadas, estadísticas,
noticias, momios propios, un vivo y un programado. Las rutas `/v1/...` equivalen
a las de raíz, excepto `/version`, que solo existe en raíz.

En cada respuesta verás `X-Data-Source: synthetic`. Los prefijos de proveedores
son **contratos de compatibilidad**, no fuentes consultadas en este modo.
Consulta el [catálogo único](ENDPOINTS.md) para todas las rutas; no hay una
segunda API de demostración paralela. Los datos persistidos y los adaptadores
se generan del mismo escenario original.

Las fechas y estados son fijos. Para el listado diario usa
`/matches/today?date=2099-12-15`. SSE no hace avanzar el marcador. Los escudos y
fotos son `null`; el mapa de un estadio imaginario también es `null`. Los
heatmaps son SVG originales embebidos y el video de highlights es un rótulo
ilustrativo original, no una grabación de fútbol real. No hay rutas
documentadas imposibles de responder sin red; sí hay categorías/filtros sin
datos propios y los límites descritos en la arquitectura.

## 4. Probarlo sin confiar en que las fuentes «fallen bien»

Este comando crea su **propia SQLite temporal** e ignora cualquier URL de BD
de tu entorno. Importa y arranca la app después del corte; prueba auth, carga,
las 217 operaciones actuales de OpenAPI (incluido `/v1` y SSE), cabeceras y los
assets de Swagger. Guarda el status de cada operación:

```bash
python scripts/probar_sin_red.py --output prueba-sin-red.json
```

El bloqueo portable intercepta HTTP, DNS y connect y cuenta intentos, aunque
el código capture la excepción. En Linux, con `libseccomp` ya instalada, añade
el corte a nivel de kernel (prohíbe sockets IPv4/IPv6 en el proceso y sus hilos):

```bash
python scripts/probar_sin_red.py --kernel --output prueba-sin-red.json
```

No requiere sudo. Si el host no permite seccomp, falla explícitamente; no
presenta una prueba portable como bloqueo de kernel. No desactiva la red del
resto de tu computadora ni necesita restablecerla al terminar. Las conexiones
Unix internas de TestClient siguen permitidas, pero ninguna conexión de
internet puede crearse. La CI realiza esta misma prueba después de instalar.

Resultado esperado: `documented_operations=217`, `passed=217`, `failed=[]`,
`outgoing_attempts=[]`. El contador incluye solicitudes HTTP que podrían
fallar antes de conectar: no cuenta solo conexiones exitosas. Las dos llamadas
SSE se acotan a un segundo para no dejar el test abierto. No valida todas las
combinaciones de filtros ni el funcionamiento real de proveedores: valida la
API sobre el escenario propio.

Para ejecutar además las regresiones de compatibilidad del modo normal:

```bash
unset LIGAMX_DATA_MODE
python -m pytest --cov=app --cov-branch --cov-report=term-missing
ruff check .
mypy --no-incremental app/
```

En PowerShell usa `Remove-Item Env:LIGAMX_DATA_MODE`. Ejecuta las pruebas con el
servidor detenido. `conftest.py` usa su propia SQLite de pruebas. No apuntes el
modo normal a `demo-propia.db` ni reutilices una base de datos real para la
demo. Para volver a una configuración de producción hace falta otra instancia,
su configuración anterior y autorización de Brandon; esta guía no despliega ni
fusiona código.
