"""Transporte acotado para fuentes públicas; nunca registra URLs ni payloads."""
import logging
import math
import time
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
from typing import Any

import requests

logger = logging.getLogger(__name__)
MAX_ATTEMPTS = 3
MAX_RETRY_AFTER = 60.0
RETRY_STATUS = {408, 429, 500, 502, 503, 504}


class InvalidSourceData(ValueError):
    """El snapshot no permite sustituir datos previos con seguridad."""


def _retry_after(value):
    if value is None:
        return None
    try:
        seconds = float(value)
    except (ValueError, TypeError):
        try:
            seconds = (parsedate_to_datetime(value) - datetime.now(timezone.utc)).total_seconds()
        except (ValueError, TypeError, OverflowError):
            return None
    return max(0.0, seconds) if math.isfinite(seconds) else None


def fetch(url, *, source, headers=None, params=None, retries=3, json=True) -> Any:
    """Máximo 3 intentos, timeout 20 s, backoff 1/2 s.

    Retry-After mayor a 60 s: aborta sin reintentar antes de lo solicitado.
    Errores permanentes 4xx y datos inválidos no se reintentan.
    """
    from app.providers.config import synthetic_mode
    if synthetic_mode():
        raise RuntimeError("Transporte externo deshabilitado en modo synthetic")
    attempts = max(1, min(int(retries), MAX_ATTEMPTS))
    started = time.monotonic()
    for attempt in range(attempts):
        response = None
        try:
            response = requests.get(url, headers=headers, params=params, timeout=20)
            response.raise_for_status()
            data = response.json() if json else response.content
            if json and (not isinstance(data, dict) or not data):
                raise InvalidSourceData("JSON vacío o no objeto")
            logger.info("fuente=%s resultado=current intento=%s duracion=%.3f",
                        source, attempt + 1, time.monotonic() - started)
            return data
        except (requests.RequestException, ValueError) as exc:
            status = response.status_code if response is not None else None
            transient = isinstance(exc, (requests.Timeout, requests.ConnectionError))
            transient = transient or (isinstance(exc, requests.HTTPError) and status in RETRY_STATUS)
            delay = _retry_after(response.headers.get("Retry-After")) if response is not None else None
            logger.warning("fuente=%s resultado=stale error=%s http=%s intento=%s duracion=%.3f",
                           source, type(exc).__name__, status, attempt + 1, time.monotonic() - started)
            if not transient or attempt + 1 == attempts or (delay is not None and delay > MAX_RETRY_AFTER):
                raise
            time.sleep(max(2 ** attempt, delay or 0))
        finally:
            if response is not None and response.raw is not None:
                response.close()
    raise AssertionError("bucle acotado")
