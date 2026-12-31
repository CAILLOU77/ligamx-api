# SofaScore: temporada explícita

`SOFASCORE_SEASON_IDS` es un objeto JSON: cada clave es la etiqueta exacta del
torneo UTC, como `Clausura 2027`, y cada valor es un entero positivo verificado
por el operador. No se incluye ningún ID real ni se deduce del año anterior.
El valor seguro por defecto es `{}`. Configuración inválida o sin clave vigente
omite la consulta antes de acceder a la red, devuelve listas vacías y deja un
registro `motivo=sin_id_configurado`. En el sync, la fuente queda marcada como
no actualizada; no se eliminan identificadores ya guardados.

La selección se evalúa en cada llamada: al cambiar de torneo, una entrada del
anterior no se reutiliza. Las funciones internas aún aceptan `season_id`
explícito, útil para pruebas con IDs ficticios. Las rutas de detalle por evento
conservan su comportamiento; esta configuración no es un interruptor global.

Configurar un ID no concede permiso para extraer datos. Los términos de
SofaScore restringen la extracción y se observaron respuestas 403. No se hizo
ninguna consulta real para este cambio ni se sortean bloqueos. Mantener `{}`
hasta comprobar autorización y un ID por un medio permitido. No cambia Render
ni la configuración de producción automáticamente.

El enriquecimiento del sync se limita al año y tipo de torneo vigente y sólo
enlaza si coinciden local, visitante y fecha UTC exacta con un único evento.
Una fecha ausente/distinta o eventos ambiguos conservan el enlace previo: no se
adivina el ID de un aplazamiento ni se sobrescriben partidos históricos.
