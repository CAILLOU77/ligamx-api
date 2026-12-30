from unittest.mock import patch

from app import cache


def test_ttl_desde_que_la_respuesta_esta_lista(monkeypatch):
    # La descarga tarda más que el TTL: el primer lector aún debe poder reutilizarla.
    monkeypatch.setattr(cache, '_redis', None)
    monkeypatch.setattr(cache, '_store', {})
    llamadas = []
    ahora = [100.0]

    @cache.cached(5)
    def descargar():
        llamadas.append(1)
        ahora[0] += 8
        return len(llamadas)

    with patch.object(cache.time, 'monotonic', lambda: ahora[0]), patch.object(cache.time, 'time', lambda: ahora[0]):
        assert descargar() == 1
        assert cache.cache_stats()['live'] == 1
        ahora[0] = 112.9
        assert descargar() == 1
        ahora[0] = 113.0
        assert cache.cache_stats()['expired'] == 1
        assert descargar() == 2
