// Consulta la API con JavaScript (Node.js 18 o posterior).
// Uso: node examples/consultar.mjs. Cambia la dirección con BASE_URL.
const BASE_URL = (process.env.BASE_URL ?? "http://127.0.0.1:8000").replace(/\/$/, "");

async function leer(ruta) {
  const respuesta = await fetch(`${BASE_URL}${ruta}`, { signal: AbortSignal.timeout(10_000) });
  // fetch no lanza un error con 404 o 500: hay que comprobar el estado.
  if (!respuesta.ok) throw new Error(`GET ${ruta} -> ${respuesta.status}`);
  return respuesta.json();
}

const equipos = await leer("/teams?limit=100");
console.log(`GET /teams -> 200, ${equipos.length} equipos`);
if (equipos.length === 0) {
  throw new Error("La base está vacía. Ejecuta: python examples/cargar_datos.py");
}

// El id sale de la lista: no supongas que el 1 existe.
const equipo = await leer(`/teams/${equipos[0].id}`);
console.log(`GET /teams/${equipo.id} -> 200, ${equipo.name}`);

const ausente = await fetch(`${BASE_URL}/teams/999999999`, { signal: AbortSignal.timeout(10_000) });
if (ausente.status !== 404) throw new Error(`Se esperaba 404 y llegó ${ausente.status}`);
console.log(`GET /teams/999999999 -> 404, ${(await ausente.json()).detail}`);
