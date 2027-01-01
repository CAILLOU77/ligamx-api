#!/usr/bin/env python3
"""Ejecuta el cliente REAL de Survivor fijado por SHA; no arranca el bot.

Uso: python scripts/verificar_lector_survivor.py /ruta/al/clon/survivor-ligamx-bot
Requiere las dependencias del bot. No descarga código ni usa credenciales.
"""

import importlib.util
import json
import socket
import subprocess
import sys
import unittest
from datetime import datetime, timezone
from pathlib import Path
from unittest.mock import Mock, patch

SHA = "59b723c88848283418531f187ade6cdb85407793"
CLIENTE = None


def prohibido(*args, **kwargs):
    raise AssertionError("Red/envíos prohibidos durante la prueba del lector")


class CompatibilidadLector(unittest.TestCase):
    """Respuestas ficticias entran por requests.get; el parser no se sustituye."""

    def consultar(self, ruta, respuesta, funcion):
        rutas = ruta if isinstance(ruta, tuple) else (ruta,)
        llamadas = []

        def get(url, **kwargs):
            self.assertIn(url, ["https://survivor.invalid" + r for r in rutas])
            llamadas.append(url)
            return Mock(status_code=200, json=lambda: respuesta)

        with patch.dict("os.environ", {"LIGAMX_API_URL": "https://survivor.invalid"}):
            with patch.object(CLIENTE.requests, "get", side_effect=get):
                resultado = funcion()
        self.assertCountEqual(llamadas, ["https://survivor.invalid" + r for r in rutas])
        return resultado

    def test_partidos_y_calendario(self):
        casos = [
            ("2026-12-31T23:30:00Z", "2026-12-31T23:30:00Z"),
            ("2026-12-31T23:30:00+00:00", "2026-12-31T23:30:00Z"),
            ("2026-12-31T23:30:00", "2026-12-31T23:30:00Z"),
            ("2026-12-31T23:30:00-06:00", "2027-01-01T05:30:00Z"),
        ]
        for valor, esperado in casos:
            with self.subTest(valor=valor):
                partido = {
                    "espn_event_id": "ficticio-utc", "home_team": {"name": "América"},
                    "away_team": {"name": "Pumas"}, "home_score": 0, "away_score": 0,
                }
                normalizado = CLIENTE.normalizar_partido_api({**partido, "match_date": valor})
                self.assertEqual(normalizado["kickoff_utc"], esperado)
                self.assertEqual(normalizado["match_key"], "espn:ficticio-utc")
                calendario = {"jornadas": [{"matches": [{**partido, "date": valor}]}]}
                fixtures = self.consultar("/calendar", calendario, CLIENTE.fixtures_planos)
                self.assertEqual(fixtures[0]["fecha"], esperado)
                self.assertEqual(fixtures[0]["kickoff_utc"], esperado)
                llamadas = 0

                def get(url, **kwargs):
                    nonlocal llamadas
                    self.assertTrue(url.endswith("/matches"))
                    llamadas += 1
                    return Mock(status_code=200, json=lambda: [{**partido, "match_date": valor}] if llamadas == 1 else [])

                with patch.object(CLIENTE.requests, "get", side_effect=get):
                    resultados = CLIENTE.resultados_historicos()
                self.assertEqual(resultados[0]["kickoff_utc"], esperado)
                self.assertEqual(resultados[0]["fecha"], esperado[:10])

    def test_nulos_validos_y_pasarela_temporada(self):
        self.assertEqual(CLIENTE.normalizar_kickoff_utc(None), "")
        fixtures = self.consultar(
            "/calendar", {"jornadas": [{"matches": [{
                "home_team": {"name": "América"}, "away_team": {"name": "Pumas"}, "date": None,
            }]}]}, CLIENTE.fixtures_planos,
        )
        self.assertEqual(fixtures, [])
        for fecha in (None, "2026-12-31T23:30:00Z", "2026-12-31T23:30:00+00:00", "2026-12-31T23:30:00"):
            with self.subTest(first_match_date=fecha):
                self.assertEqual(
                    self.consultar("/season", {"first_match_date": fecha}, CLIENTE.estado_temporada),
                    {"first_match_date": fecha},
                )

    def test_noticias_publicadas(self):
        # Se fija el reloj que importa el filtro real de noticias_de_equipos.
        class Reloj(datetime):
            @classmethod
            def now(cls, tz=None):
                return datetime(2027, 1, 1, 6, tzinfo=timezone.utc)

        recientes = [
            "2026-12-31T23:30:00Z", "2026-12-31T23:30:00+00:00",
            "2026-12-31T23:30:00", "2026-12-31T23:30:00-06:00", None,
        ]
        for fecha in recientes + ["2026-01-01T00:00:00Z"]:
            with self.subTest(published_at=fecha), patch("datetime.datetime", Reloj):
                noticias = [{"title": "América prepara la jornada ficticia", "published_at": fecha}]
                resultado = self.consultar(
                    ("/365scores/news", "/news"), noticias, lambda: CLIENTE.noticias_de_equipos(["América"], dias=2)
                )
                self.assertEqual(len(resultado), int(fecha in recientes))
                if resultado:
                    self.assertEqual(resultado[0]["publicado"], fecha)


def main():
    global CLIENTE
    if len(sys.argv) != 2:
        raise SystemExit(__doc__)
    repo = Path(sys.argv[1]).resolve()
    sha = subprocess.check_output(["git", "-C", str(repo), "rev-parse", "HEAD"], text=True).strip()
    if sha != SHA:
        raise SystemExit(f"SHA inesperado: {sha}; se requiere {SHA}")
    # Impide atribuir al SHA una copia local modificada del lector o su normalizador.
    for archivo in ("src/ligamx_api.py", "src/team_normalizer.py"):
        original = subprocess.check_output(["git", "-C", str(repo), "show", f"{SHA}:{archivo}"])
        if (repo / archivo).read_bytes() != original:
            raise SystemExit(f"Archivo modificado: {archivo}")
    sys.path.insert(0, str(repo / "src"))
    spec = importlib.util.spec_from_file_location("lector_survivor_real", repo / "src/ligamx_api.py")
    CLIENTE = importlib.util.module_from_spec(spec)
    # Solo se importa el cliente; no main, Telegram, scheduler ni pipelines del bot.
    with patch.object(socket.socket, "connect", prohibido), patch.object(socket, "create_connection", prohibido):
        spec.loader.exec_module(CLIENTE)
        with patch.object(CLIENTE.requests.sessions.Session, "request", prohibido):
            resultado = unittest.TextTestRunner(verbosity=2).run(
                unittest.defaultTestLoader.loadTestsFromTestCase(CompatibilidadLector)
            )
    print(json.dumps({"bot_sha": sha, "alcance": "compatibilidad del lector", "pruebas": resultado.testsRun, "correcto": resultado.wasSuccessful()}, ensure_ascii=False))
    return 0 if resultado.wasSuccessful() else 1


if __name__ == "__main__":
    raise SystemExit(main())
