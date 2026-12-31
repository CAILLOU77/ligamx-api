"""Configuración opt-in; sin variables nuevas se conservan todas las fuentes."""
import os

ROLES = ("espn", "365scores", "sofascore", "extras", "news")


def data_mode() -> str:
    mode = os.getenv("LIGAMX_DATA_MODE", "providers")
    if mode not in {"providers", "synthetic"}:
        raise ValueError("LIGAMX_DATA_MODE debe ser providers o synthetic")
    return mode


def synthetic_mode() -> bool:
    return data_mode() == "synthetic"


def adapter_name(role: str) -> str:
    if role not in ROLES:
        raise ValueError(f"Rol desconocido: {role}")
    synthetic = synthetic_mode()
    name = os.getenv(f"LIGAMX_PROVIDER_{role.upper()}", "synthetic" if synthetic else "legacy")
    # No mezclar datos propios con datos de proveedores en la misma BD.
    if synthetic and name != "synthetic":
        raise ValueError(f"{role}: el modo synthetic exige el adaptador synthetic")
    if not synthetic and name == "synthetic":
        raise ValueError("Para datos propios use LIGAMX_DATA_MODE=synthetic y una BD separada")
    return name


def validate_configuration() -> None:
    for role in ROLES:
        adapter_name(role)
    if synthetic_mode() and os.getenv("RUN_SCHEDULER", "false").lower() == "true":
        raise ValueError("El modo synthetic exige RUN_SCHEDULER=false")
