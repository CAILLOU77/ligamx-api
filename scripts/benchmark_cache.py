"""Benchmark local reproducible: PostgreSQL/Redis reales, deportes sintéticos.

No sirve tráfico ni consulta fuentes externas. Crea y elimina SOLO un esquema
aleatorio propio. Redis debe ser una instancia desechable local (DB distinta de
cero); se invalida el prefijo ligamx:cache: de esa DB. Ver docs/etapa-1/cache.md.
"""
import argparse
from concurrent.futures import ThreadPoolExecutor
from contextlib import ExitStack
from datetime import datetime, timedelta
import importlib.metadata
import json
import logging
import math
import os
from pathlib import Path
import platform
import subprocess
import sys
import threading
import time
from unittest.mock import patch
from uuid import uuid4

from sqlalchemy import create_engine, event, text
from sqlalchemy.engine import make_url


def local_url(value, *, redis=False):
    url = make_url(value)
    if url.host not in {"localhost", "127.0.0.1", "::1"}:
        raise ValueError("Usar únicamente servicios desechables en loopback, no producción")
    if redis:
        if url.drivername != "redis" or not url.database or not url.database.isdigit() or int(url.database) == 0:
            raise ValueError("Redis requiere redis://loopback:puerto/DB con DB distinta de cero")
    elif url.get_backend_name() != "postgresql":
        raise ValueError("El benchmark requiere PostgreSQL real")
    return url


def percentile(values, percentile_value):
    return round(sorted(values)[max(0, math.ceil(len(values) * percentile_value) - 1)], 3)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--samples", type=int, default=80)
    parser.add_argument("--concurrency", type=int, default=4)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--allow-local-services", action="store_true", required=True)
    args = parser.parse_args()
    if args.samples < 1 or args.concurrency < 1:
        parser.error("samples y concurrency deben ser positivos")
    database_url = local_url(os.environ["DATABASE_URL"])
    redis_url = local_url(os.environ["REDIS_URL"], redis=True)
    schema = "benchmark_" + uuid4().hex
    admin = create_engine(database_url)
    with admin.begin() as connection:
        connection.execute(text(f'CREATE SCHEMA "{schema}"'))
    os.environ["DATABASE_URL"] = database_url.update_query_dict({"options": f"-csearch_path={schema}"}).render_as_string(hide_password=False)
    os.environ.update(RUN_SCHEDULER="false", RATE_LIMIT_ENABLED="false", LOG_LEVEL="ERROR")
    # Ejecutable desde la raíz o como python scripts/benchmark_cache.py.
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    try:
        from fastapi.testclient import TestClient
        from app.main import app
        from app import cache, models
        from app.database import Base, SessionLocal, engine
        from app.scrapers.espn_requests_scraper import ESPNRequestsScraper

        logging.disable(logging.CRITICAL)
        Base.metadata.create_all(engine)
        with SessionLocal() as session:
            session.add_all([models.Stadium(id=i, name=f"Estadio sintético {i}") for i in range(1, 19)])
            session.flush()
            session.add_all([models.Team(id=i, name=f"Equipo sintético {i}", stadium_id=i) for i in range(1, 19)])
            session.add_all([
                models.Season(id=i, name=f"{'Apertura' if i % 2 == 0 else 'Clausura'} {2017 + (i - 1) // 2}",
                              year=2017 + (i - 1) // 2, tournament_type="Apertura" if i % 2 == 0 else "Clausura")
                for i in range(1, 21)
            ])
            session.flush()
            for season_id in range(1, 21):
                for home in range(1, 19):
                    session.add(models.Standing(
                        season_id=season_id, team_id=home, position=home, played=34,
                        won=10, drawn=10, lost=14, goals_for=30, goals_against=40,
                        goal_difference=-10, points=40,
                    ))
                    for away in range(1, 19):
                        if home == away:
                            continue
                        index = (home - 1) * 18 + away
                        session.add(models.Match(
                            season_id=season_id, home_team_id=home, away_team_id=away,
                            stadium_id=home, week_number=(index % 17) + 1,
                            match_date=datetime(2017 + (season_id - 1) // 2, 1 if season_id % 2 else 7, 1) + timedelta(hours=index),
                            status="finished", home_score=1, away_score=0,
                            espn_event_id=f"sintetico-{season_id}-{home}-{away}",
                        ))
            session.commit()
        counter = {"sql": 0, "sources": 0}
        lock = threading.Lock()

        def count_sql(*unused):
            with lock:
                counter["sql"] += 1

        def source(self):
            with lock:
                counter["sources"] += 1
            time.sleep(0.01)  # Latencia controlada, NO medición de ESPN real.
            return [{"id": "sintetico", "status": "live", "home_score": 1, "away_score": 0}]

        event.listen(engine, "before_cursor_execute", count_sql)
        endpoints = ["/teams?limit=18", "/matches?limit=100&season=Apertura%202026",
                     "/standings?season=Apertura%202026", "/seasons", "/calendar?season=Apertura%202026", "/matches/live"]
        result = {
            "synthetic": True, "transport": "FastAPI TestClient in-process; sin red HTTP ni TLS",
            "commit": subprocess.check_output(["git", "rev-parse", "HEAD"], text=True).strip(),
            "python": platform.python_version(), "platform": platform.platform(), "cpus": os.cpu_count(),
            "packages": {package: importlib.metadata.version(package) for package in ["fastapi", "sqlalchemy", "redis", "httpx", "psycopg2-binary"]},
            "postgresql": None, "redis": None,
            "volume": {"seasons": 20, "teams": 18, "stadiums": 18, "matches": 6120, "standings": 360},
            "samples_per_case": args.samples, "concurrency": args.concurrency, "source_delay_ms": 10,
            "cold": "Invalidar una vez por ola de concurrency solicitudes; DB/buffers SO precalentados",
            "warm": "Una solicitud de precalentamiento excluida antes de medir",
            "results": [],
        }
        with engine.connect() as connection:
            result["postgresql"] = connection.execute(text("select version()")).scalar()
        import redis
        redis_client = redis.Redis.from_url(redis_url.render_as_string(hide_password=False))
        result["redis"] = redis_client.info("server")["redis_version"]
        with ExitStack() as stack:
            stack.enter_context(patch.object(ESPNRequestsScraper, "get_live_matches", source))
            # Cualquier llamada accidental a una fuente no simulada falla.
            stack.enter_context(patch("requests.sessions.Session.request", side_effect=RuntimeError("Red externa prohibida en benchmark")))
            client = stack.enter_context(TestClient(app))
            pool = stack.enter_context(ThreadPoolExecutor(max_workers=args.concurrency))

            def request(endpoint):
                start = time.perf_counter()
                response = client.get(endpoint)
                return (time.perf_counter() - start) * 1000, response.status_code

            for backend in ("memory", "redis"):
                cache._redis = None if backend == "memory" else redis_client
                for endpoint in endpoints:
                    for state in ("cold", "warm"):
                        cache.clear_cache()
                        if state == "warm":
                            assert client.get(endpoint).status_code == 200
                        with lock:
                            counter.update(sql=0, sources=0)
                        observations = []
                        for start in range(0, args.samples, args.concurrency):
                            if state == "cold":
                                cache.clear_cache()
                            observations.extend(pool.map(request, [endpoint] * min(args.concurrency, args.samples - start)))
                        times = [elapsed for elapsed, _ in observations]
                        result["results"].append({
                            "backend": backend, "endpoint": endpoint, "state": state,
                            "p50_ms": percentile(times, 0.5), "p95_ms": percentile(times, 0.95),
                            "errors": sum(status != 200 for _, status in observations),
                            "sql_total": counter["sql"], "sql_per_request": counter["sql"] / args.samples,
                            "source_calls": counter["sources"],
                        })
            cache.clear_cache()
        # Consulta representativa y plan real: no se añaden índices por intuición.
        with engine.connect() as connection:
            result["match_query_plan"] = [row[0] for row in connection.execute(text(
                "EXPLAIN (ANALYZE, BUFFERS) SELECT * FROM matches WHERE season_id=20 ORDER BY match_date LIMIT 100"
            ))]
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(json.dumps(result, indent=2) + "\n")
        print(json.dumps(result, indent=2))
        if any(row["errors"] for row in result["results"]):
            raise SystemExit("Benchmark con errores HTTP; revisar resultados")
    finally:
        if "engine" in locals():
            engine.dispose()
        with admin.begin() as connection:
            connection.execute(text(f'DROP SCHEMA "{schema}" CASCADE'))
        admin.dispose()


if __name__ == "__main__":
    main()
