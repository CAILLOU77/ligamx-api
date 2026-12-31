"""Arranque y recorrido de TODO OpenAPI en SQLite nueva, sin red.

No usa pytest/conftest ni sobrescribe una base existente. --kernel añade seccomp
(Linux, libseccomp): el proceso ni siquiera puede crear sockets IPv4/IPv6.
"""
import argparse
import ctypes
import ctypes.util
import errno
import json
import os
from pathlib import Path
import socket
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))


def cut_network_at_kernel():
    library = ctypes.util.find_library("seccomp")
    if not library:
        raise RuntimeError("--kernel necesita Linux y libseccomp; instálelos antes del corte")
    lib = ctypes.CDLL(library, use_errno=True)
    lib.seccomp_init.argtypes = [ctypes.c_uint32]
    lib.seccomp_init.restype = ctypes.c_void_p
    lib.seccomp_syscall_resolve_name.argtypes = [ctypes.c_char_p]
    lib.seccomp_syscall_resolve_name.restype = ctypes.c_int
    lib.seccomp_load.argtypes = [ctypes.c_void_p]
    lib.seccomp_release.argtypes = [ctypes.c_void_p]
    # seccomp_rule_add es variádica: tipar los argumentos fijos evita truncar ctx.
    lib.seccomp_rule_add.argtypes = [ctypes.c_void_p, ctypes.c_uint32, ctypes.c_int, ctypes.c_uint]

    class Compare(ctypes.Structure):
        _fields_ = [("arg", ctypes.c_uint), ("op", ctypes.c_uint),
                    ("datum_a", ctypes.c_uint64), ("datum_b", ctypes.c_uint64)]

    ctx = lib.seccomp_init(0x7FFF0000)  # SCMP_ACT_ALLOW
    if not ctx:
        raise RuntimeError("No se pudo crear filtro seccomp")
    try:
        for family in (socket.AF_INET, socket.AF_INET6):
            result = lib.seccomp_rule_add(ctx, 0x50000 | errno.ENETUNREACH,
                lib.seccomp_syscall_resolve_name(b"socket"), 1, Compare(0, 4, family, 0))  # SCMP_CMP_EQ
            if result != 0:
                raise RuntimeError(f"seccomp_rule_add: {result}")
        if lib.seccomp_load(ctx) != 0:
            raise RuntimeError("El entorno no permite cargar seccomp")
    finally:
        lib.seccomp_release(ctx)
    for family in (socket.AF_INET, socket.AF_INET6):
        try:
            probe = socket.socket(family, socket.SOCK_STREAM)
        except OSError as exc:
            if exc.errno != errno.ENETUNREACH:
                raise
        else:
            probe.close()
            raise AssertionError("El filtro no bloqueó sockets de internet")


def exercise(kernel=False):
    # Solo recursos locales temporales; ignorar posibles credenciales heredadas.
    with tempfile.TemporaryDirectory(prefix="ligamx-synthetic-") as directory:
        os.environ.update(LIGAMX_DATA_MODE="synthetic", DATABASE_URL=f"sqlite:///{directory}/demo.db",
            RUN_SCHEDULER="false", RATE_LIMIT_ENABLED="false", SYNC_API_KEY="prueba-local-sin-secretos",
            REDIS_URL="redis://redis-no-debe-contactarse.invalid:6379/0")
        if kernel:
            cut_network_at_kernel()
        import requests
        attempts = []

        def deny(kind):
            def blocked(*args, **kwargs):
                attempts.append(kind)
                raise OSError("Red bloqueada durante la prueba")
            return blocked

        requests.sessions.Session.request = deny("http")
        socket.socket.connect = deny("connect")
        socket.socket.connect_ex = deny("connect_ex")
        socket.getaddrinfo = deny("dns")
        # El corte sucede ANTES de importar la aplicación y cargar datos.
        from app.main import app
        from app.providers.dataset import build_dataset
        from fastapi.testclient import TestClient
        from fastapi.encoders import jsonable_encoder

        data = build_dataset()
        scheduled = next(m["id"] for m in data["matches"] if m["status"] == "scheduled")
        results = []
        failures = []
        with TestClient(app) as client:
            schema = client.get("/openapi.json").json()
            for template, methods in schema["paths"].items():
                for method, operation in methods.items():
                    path = template
                    params = {}
                    values = dict(team_id=1, team1_id=1, team2_id=2, stadium_id=1, player_id=9,
                        match_id=101, game_id=scheduled if "probable-lineup" in template else 101,
                        event_id=101, week_number=1, espn_team_id=1)
                    for parameter in operation.get("parameters", []):
                        name = parameter["name"]
                        if parameter["in"] == "path":
                            path = path.replace("{" + name + "}", str(values[name]))
                        if parameter["in"] == "query" and parameter.get("required"):
                            if name in ("a", "b"):
                                value = ("Clausura 2099" if name == "a" else "Apertura 2099") if "seasons/compare" in path else (1 if name == "a" else 2)
                            else:
                                value = dict(q="Faros", home=1, away=2, year=2099,
                                             tournament="Clausura", external_365_id=9)[name]
                            params[name] = value
                    if path.endswith("/live/stream"):
                        params.update(interval=1, max_seconds=1)
                    if path.endswith("/matches/today"):
                        params["date"] = "2099-12-15"
                    body = None
                    if method == "post" and path.endswith("/odds"):
                        body = [{k: v for k, v in data["match_odds"][0].items() if k not in ("id", "captured_at")}]
                    try:
                        response = client.request(method.upper(), path, params=params,
                            headers={"X-API-Key": "prueba-local-sin-secretos"}, json=jsonable_encoder(body))
                        status = response.status_code
                        assert status == 200, response.text[:300]
                        assert response.headers.get("X-Data-Source") == "synthetic"
                        if path.endswith("/live/stream"):
                            assert "event: live" in response.text and '"error"' not in response.text
                        results.append({"method": method.upper(), "route": template, "status": status})
                    except Exception as exc:
                        failures.append({"method": method.upper(), "route": template, "error": str(exc)[:400]})
            assert client.get("/health").json()["fictional"] is True
            html = client.get("/docs").text
            assert "cdn.jsdelivr.net" not in html and "unpkg.com" not in html
            for asset in ("swagger-ui-bundle.js", "swagger-ui.css"):
                assert client.get("/_synthetic/swagger/" + asset).status_code == 200
            assert client.post("/sync", headers={"X-API-Key": "incorrecta"}).status_code == 403
        report = {"network_block": "seccomp IPv4/IPv6 + HTTP/DNS/connect" if kernel else "HTTP/DNS/connect en Python",
            "database": "SQLite nueva, temporal", "dataset": "liga-imaginaria-v1",
            "documented_operations": sum(len(methods) for methods in schema["paths"].values()),
            "passed": len(results), "failed": failures, "outgoing_attempts": attempts,
            "routes": results}
        return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--kernel", action="store_true")
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    report = exercise(kernel=args.kernel)
    encoded = json.dumps(report, ensure_ascii=False, indent=2)
    if args.output:
        args.output.write_text(encoded + "\n", encoding="utf-8")
    print(json.dumps({k: v for k, v in report.items() if k != "routes"}, ensure_ascii=False, indent=2))
    return 1 if report["failed"] or report["outgoing_attempts"] else 0


if __name__ == "__main__":
    raise SystemExit(main())
