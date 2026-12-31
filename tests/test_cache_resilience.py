"""Regresiones de memoria y Redis real, sin depender de servicios externos."""
import importlib.util
import shutil
import subprocess
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import date
from pathlib import Path

import pytest
import redis
from redis.backoff import NoBackoff
from redis.retry import Retry

from app import cache


@pytest.fixture
def isolated_cache(monkeypatch):
    monkeypatch.setattr(cache, "_redis", None)
    monkeypatch.setattr(cache, "_store", {})
    # El estado del disyuntor no debe escapar entre pruebas.
    monkeypatch.setattr(cache, "_retry_at", 0.0, raising=False)


@pytest.fixture
def redis_real(tmp_path):
    executable = shutil.which("redis-server")
    if not executable:
        pytest.skip("Instalar redis-server para ejecutar la integración real de caché")
    sock = str(tmp_path / "redis.sock")
    process = subprocess.Popen(
        [executable, "--port", "0", "--unixsocket", sock, "--save", "", "--appendonly", "no"],
        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
    )
    client = redis.Redis(unix_socket_path=sock, socket_timeout=0.1, socket_connect_timeout=0.1, retry=Retry(NoBackoff(), 0))
    try:
        for _ in range(200):
            try:
                client.ping()
                break
            except redis.ConnectionError:
                time.sleep(0.01)
        else:
            pytest.fail("Redis aislado no arrancó")
        yield client
    finally:
        client.close()
        process.terminate()
        process.wait(timeout=5)


@pytest.mark.usefixtures("isolated_cache")
def test_fallo_redis_reutiliza_memoria_y_se_recupera(monkeypatch, redis_real, tmp_path):
    broken = redis.Redis(unix_socket_path=str(tmp_path / "no-existe"), socket_timeout=0.1, retry=Retry(NoBackoff(), 0))
    monkeypatch.setattr(cache, "_redis", broken)
    clock = [100.0]
    monkeypatch.setattr(cache.time, "monotonic", lambda: clock[0])
    calls = []

    @cache.cached(30)
    def source():
        calls.append(1)
        return {"version": len(calls)}

    assert source() == source() == {"version": 1}
    assert len(calls) == 1
    monkeypatch.setattr(cache, "_redis", redis_real)
    clock[0] += 6
    # Una vez recuperado, Redis vuelve a ser autoritativo.
    assert source() == {"version": 2}
    assert cache.cache_stats()["backend"] == "redis"
    assert source() == {"version": 2}
    assert len(calls) == 2


@pytest.mark.usefixtures("isolated_cache")
def test_redis_lento_abre_circuito_y_no_repite_espera(monkeypatch, redis_real):
    monkeypatch.setattr(cache, "_redis", redis_real)
    calls = []

    @cache.cached(30)
    def source():
        calls.append(1)
        return len(calls)

    redis_real.execute_command("CLIENT", "PAUSE", 350, "ALL")
    start = time.perf_counter()
    assert source() == 1
    first = time.perf_counter() - start
    start = time.perf_counter()
    assert source() == 1
    second = time.perf_counter() - start
    assert len(calls) == 1
    assert cache.cache_stats()["backend"] == "memory"
    assert first < 1.5
    assert second < 0.2
    time.sleep(0.4)
    monkeypatch.setattr(cache, "_retry_at", 0.0)
    assert source() == 2
    assert cache.cache_stats()["backend"] == "redis"
    assert source() == 2


@pytest.mark.parametrize("backend", ["memory", "redis"])
@pytest.mark.usefixtures("isolated_cache")
def test_invalidacion_y_expiracion_reales(monkeypatch, redis_real, backend):
    if backend == "redis":
        monkeypatch.setattr(cache, "_redis", redis_real)
    calls = []

    @cache.cached(1)
    def source():
        calls.append(1)
        return len(calls)

    assert source() == source() == 1
    cache.clear_cache()
    assert source() == source() == 2
    time.sleep(1.05)
    assert source() == 3


@pytest.mark.parametrize("ttl", [0, -1])
@pytest.mark.usefixtures("isolated_cache")
def test_ttl_no_positivo_no_escribe_en_redis_real(monkeypatch, redis_real, ttl):
    monkeypatch.setattr(cache, "_redis", redis_real)
    calls = []

    @cache.cached(ttl)
    def source():
        calls.append(1)
        return len(calls)

    assert source() == 1
    assert source() == 2
    assert redis_real.dbsize() == 0
    assert cache._store == {}


@pytest.mark.usefixtures("isolated_cache")
def test_fallo_de_escritura_conserva_resultado_en_memoria(monkeypatch, redis_real):
    monkeypatch.setattr(cache, "_redis", redis_real)
    calls = []

    @cache.cached(30)
    def source():
        calls.append(1)
        # Redis real rechaza escrituras al exceder memoria, pero permite GET.
        redis_real.config_set("maxmemory", 1)
        redis_real.config_set("maxmemory-policy", "noeviction")
        return {"n": len(calls)}

    assert source() == source() == {"n": 1}
    assert len(calls) == 1


@pytest.mark.usefixtures("isolated_cache")
def test_json_corrupto_degrada_sin_romper(monkeypatch, redis_real):
    monkeypatch.setattr(cache, "_redis", redis_real)
    calls = []

    @cache.cached(30)
    def source():
        calls.append(1)
        return {"n": len(calls)}

    key = cache._make_key(source.__wrapped__, (), {})
    redis_real.set(key, "no es json", ex=30)
    assert source() == source() == {"n": 1}
    assert len(calls) == 1


@pytest.mark.usefixtures("isolated_cache")
def test_invalidar_y_metricas_con_redis_inaccesible(monkeypatch, tmp_path):
    broken = redis.Redis(unix_socket_path=str(tmp_path / "ausente"), retry=Retry(NoBackoff(), 0))
    monkeypatch.setattr(cache, "_redis", broken)

    @cache.cached(30)
    def source():
        return 1

    assert source() == 1
    assert cache.cache_stats()["live"] == 1
    cache.clear_cache()
    assert cache.cache_stats() == {"backend": "memory", "entries": 0, "live": 0, "expired": 0}


@pytest.mark.usefixtures("isolated_cache")
def test_clave_separa_filtros_temporadas_y_funciones():
    def first(season=None, week=None):
        return None

    def second(season=None, week=None):
        return None

    assert cache._make_key(first, (), {"season": "Apertura 2026", "week": 1}) != cache._make_key(
        first, (), {"season": "Clausura 2027", "week": 1}
    )
    assert cache._make_key(first, (), {"week": 1}) != cache._make_key(first, (), {"week": 2})
    assert cache._make_key(first, (), {}) != cache._make_key(second, (), {})
    assert cache._make_key(first, (), {"week": 1, "season": "2026"}) == cache._make_key(
        first, (), {"season": "2026", "week": 1}
    )


@pytest.mark.usefixtures("isolated_cache")
def test_clave_no_reutiliza_dia_ni_ano_anterior(monkeypatch):
    class Clock(date):
        today_value = date(2026, 12, 31)

        @classmethod
        def today(cls):
            return cls.today_value

    monkeypatch.setattr(cache, "date", Clock, raising=False)

    @cache.cached(600)
    def source():
        return Clock.today().year

    assert source() == 2026
    Clock.today_value = date(2027, 1, 1)
    assert source() == 2027


@pytest.mark.usefixtures("isolated_cache")
def test_excepcion_fuente_no_se_cachea():
    calls = []

    @cache.cached(30)
    def source():
        calls.append(1)
        raise ValueError("fuente sintética")

    for _ in range(2):
        with pytest.raises(ValueError, match="sintética"):
            source()
    assert len(calls) == 2
    assert cache.cache_stats()["entries"] == 0


@pytest.mark.usefixtures("isolated_cache")
def test_mutar_respuesta_no_contamina_cache():
    @cache.cached(30)
    def source():
        return {"events": [{"score": 1}]}

    first = source()
    first["events"][0]["score"] = 99
    second = source()
    assert second == {"events": [{"score": 1}]}
    second["events"][0]["score"] = 88
    assert source() == {"events": [{"score": 1}]}


@pytest.mark.usefixtures("isolated_cache")
def test_inicio_redis_caido_conserva_cliente_para_reintentar(monkeypatch, tmp_path):
    # Carga aislada del módulo para verificar la inicialización sin recargar el
    # singleton usado por los routers y sin una conexión al importar.
    monkeypatch.setenv("REDIS_URL", f"unix://{tmp_path}/ausente.sock")
    spec = importlib.util.spec_from_file_location("cache_isolated", Path(cache.__file__))
    module = importlib.util.module_from_spec(spec)
    start = time.perf_counter()
    spec.loader.exec_module(module)
    assert module._redis is not None
    assert time.perf_counter() - start < 0.5


@pytest.mark.usefixtures("isolated_cache")
def test_invalidacion_durante_descarga_no_reintroduce_valor_anterior():
    import threading
    started = threading.Event()
    finish = threading.Event()
    calls = []

    @cache.cached(30)
    def source():
        calls.append(1)
        if len(calls) == 1:
            started.set()
            assert finish.wait(timeout=3)
        return len(calls)

    with ThreadPoolExecutor(max_workers=1) as pool:
        pending = pool.submit(source)
        try:
            assert started.wait(timeout=3)
            cache.clear_cache()
        finally:
            finish.set()
        assert pending.result() == 1
    assert source() == 2


@pytest.mark.usefixtures("isolated_cache")
def test_http_filtros_no_se_cruzan(client, monkeypatch):
    from app.scrapers.scores365_scraper import Scores365Scraper
    calls = []

    def source(self):
        calls.append(1)
        return [
            {"week": 1, "status": "finished", "match_date": "2026-07-01"},
            {"week": 2, "status": "scheduled", "match_date": "2026-07-08"},
        ]

    monkeypatch.setattr(Scores365Scraper, "get_matches", source)
    first = client.get("/365scores/matches?week=1&status=finished")
    second = client.get("/v1/365scores/matches?status=scheduled&week=2")
    assert first.status_code == second.status_code == 200
    assert first.json()[0]["week"] == 1
    assert second.json()[0]["week"] == 2
    assert client.get("/v1/365scores/matches?status=finished&week=1").json() == first.json()
    assert len(calls) == 2
