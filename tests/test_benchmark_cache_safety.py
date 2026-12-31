"""El benchmark rechaza destinos remotos y la DB Redis por defecto."""
import pytest

from scripts.benchmark_cache import local_url, percentile


@pytest.mark.parametrize("url,is_redis", [
    ("postgresql://user@production.example/db", False),
    ("sqlite:///local.db", False),
    ("redis://127.0.0.1:6381/0", True),
    ("redis://remote.example/15", True),
])
def test_benchmark_rechaza_destino_inseguro(url, is_redis):
    with pytest.raises(ValueError):
        local_url(url, redis=is_redis)


def test_benchmark_acepta_servicios_locales_y_percentiles():
    assert local_url("postgresql://127.0.0.1/benchmark").host == "127.0.0.1"
    assert local_url("redis://localhost:6381/15", redis=True).database == "15"
    assert percentile(list(range(1, 101)), 0.5) == 50
    assert percentile(list(range(1, 101)), 0.95) == 95
