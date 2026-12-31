"""Caché JSON con TTL, Redis compartido y degradación a memoria por proceso.

Redis se conecta de forma perezosa: una caída al arrancar no desactiva los
reintentos. Tras un error se usa memoria durante cinco segundos antes de probar
de nuevo. No se sirven valores expirados ni se cachean excepciones de la fuente.
La memoria no se comparte entre procesos: una invalidación desde otro proceso
requiere Redis accesible y configurado con la misma URL.
"""
import time
import threading
import functools
import os
import json
import hashlib
import logging
from copy import deepcopy
from datetime import date
from typing import Callable, Any

from app.providers.config import synthetic_mode

logger = logging.getLogger(__name__)

_store: dict[str, Any] = {}
_lock = threading.RLock()
_PREFIX = "ligamx:cache:"
_RETRY_SECONDS = 5
_retry_at = 0.0
_generation = 0

# Crear el cliente no conecta. Sin reintentos internos, cada operación tiene un
# timeout acotado y el siguiente request puede degradar sin volver a esperar.
_redis = None

# Redis es opcional en providers y nunca se construye en synthetic, ni por error.
REDIS_URL = None if synthetic_mode() else os.getenv("REDIS_URL")
if REDIS_URL:
    try:
        import redis as _redis_lib
        from redis.backoff import NoBackoff
        from redis.retry import Retry

        _redis = _redis_lib.from_url(
            REDIS_URL, socket_timeout=0.2, socket_connect_timeout=0.2,
            retry=Retry(NoBackoff(), 0),
        )
    except Exception as exc:
        logger.warning("Cache: configuración Redis inválida (%s); se usa memoria", type(exc).__name__)


def _make_key(fn, args, kwargs) -> str:
    # Los argumentos separan filtros, fechas e identidades explícitas. El día
    # local separa también parámetros implícitos como «hoy» y el año vigente,
    # igual que los endpoints existentes que usan datetime.now().
    raw = f"{date.today()}:{fn.__module__}.{fn.__qualname__}:{args}:{tuple(sorted(kwargs.items()))}"
    return _PREFIX + hashlib.md5(raw.encode()).hexdigest()


def _redis_available() -> bool:
    return _redis is not None and time.monotonic() >= _retry_at


def _redis_failed(operation: str, exc: Exception) -> None:
    global _retry_at
    with _lock:
        _retry_at = time.monotonic() + _RETRY_SECONDS
    # No incluir URLs, credenciales ni mensajes arbitrarios del servidor.
    logger.warning("Cache: Redis %s falló (%s); memoria durante %ss", operation, type(exc).__name__, _RETRY_SECONDS)


def cached(ttl: int) -> Callable:
    """Cachea JSON durante ttl segundos desde la respuesta; ttl <= 0 lo omite.

    Redis sano es autoritativo (un miss no lee una copia local antigua). La
    memoria conserva resultados descargados para soportar fallos de Redis.
    Devuelve copias: un router no debe mutar el valor compartido de la caché.
    """
    def decorator(fn):
        @functools.wraps(fn)
        def wrapper(*args, **kwargs):
            if ttl <= 0:
                return fn(*args, **kwargs)
            key = _make_key(fn, args, kwargs)
            with _lock:
                generation = _generation

            backend = _redis
            redis_ok = _redis_available()
            if redis_ok and backend is not None:
                try:
                    hit = backend.get(key)
                    if hit is not None:
                        return json.loads(hit)
                except Exception as exc:
                    _redis_failed("get", exc)
                    redis_ok = False

            if not redis_ok:
                with _lock:
                    entry = _store.get(key)
                    if entry and entry[0] > time.monotonic():
                        return deepcopy(entry[1])
                    _store.pop(key, None)

            value = fn(*args, **kwargs)
            with _lock:
                # clear_cache durante la descarga gana a esa respuesta antigua.
                if generation != _generation:
                    return value
                now = time.monotonic()
                # Purgar claves expiradas también en días/filtros ya no usados.
                for expired in [k for k, (exp, _) in _store.items() if exp <= now]:
                    del _store[expired]
                _store[key] = (now + ttl, deepcopy(value))
                if redis_ok and backend is not None:
                    try:
                        backend.set(key, json.dumps(value, default=str), ex=ttl)
                    except Exception as exc:
                        _redis_failed("set", exc)
            return value

        return wrapper
    return decorator


def clear_cache(*, local_only=False):
    """Invalida el proceso actual y Redis; no propaga errores del backend.

    Invocar después del commit, nunca antes. Una caída de Redis impide garantizar
    la invalidación de otros procesos; allí se conserva el límite del TTL.
    """
    global _generation
    with _lock:
        _generation += 1
        _store.clear()
        if _redis is not None and not local_only:
            try:
                for key in _redis.scan_iter(_PREFIX + "*"):
                    _redis.delete(key)
            except Exception as exc:
                _redis_failed("clear", exc)


def cache_stats():
    """Estado para /metrics; no insiste en Redis mientras el circuito está abierto."""
    backend = _redis
    if backend is not None and _redis_available():
        try:
            n = sum(1 for _ in backend.scan_iter(_PREFIX + "*"))
            return {"backend": "redis", "entries": n, "live": n, "expired": 0}
        except Exception as exc:
            _redis_failed("stats", exc)
    with _lock:
        now = time.monotonic()
        live = sum(1 for exp, _ in _store.values() if exp > now)
        return {"backend": "memory", "entries": len(_store), "live": live, "expired": len(_store) - live}
