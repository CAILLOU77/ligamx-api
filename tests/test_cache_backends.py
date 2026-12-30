"""Mismo contrato con y sin Redis, sin conexiones ni esperas reales."""
import json
from unittest.mock import Mock

import pytest

from app import cache


@pytest.mark.parametrize('ttl', [0, -1])
@pytest.mark.parametrize('usar_redis', [False, True])
def test_ttl_no_positivo_omite_lectura_y_escritura(monkeypatch, ttl, usar_redis):
    redis = Mock()
    redis.get.return_value = b'"anterior"'
    monkeypatch.setattr(cache, '_redis', redis if usar_redis else None)
    monkeypatch.setattr(cache, '_store', {})
    respuestas = iter(['primera', 'segunda'])

    def origen():
        return next(respuestas)

    clave = cache._make_key(origen, (), {})
    entrada = (float('inf'), 'anterior')
    cache._store[clave] = entrada
    consultar = cache.cached(ttl)(origen)
    assert consultar() == 'primera'
    assert consultar() == 'segunda'
    assert cache._store == {clave: entrada}
    redis.get.assert_not_called()
    redis.set.assert_not_called()


def test_redis_guarda_el_ttl_y_recupera_el_json(monkeypatch):
    redis = Mock()
    redis.get.side_effect = [None, b'{"goles": 0}']
    monkeypatch.setattr(cache, '_redis', redis)
    llamadas = []

    @cache.cached(15)
    def marcador():
        llamadas.append(1)
        return {'goles': 0}

    assert marcador() == marcador() == {'goles': 0}
    assert len(llamadas) == 1
    redis.set.assert_called_once()
    clave, valor = redis.set.call_args.args
    assert redis.set.call_args.kwargs == {'ex': 15}
    assert json.loads(valor) == {'goles': 0}
    assert redis.get.call_args.args == (clave,)
