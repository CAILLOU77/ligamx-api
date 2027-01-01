"""La documentación enlaza archivos reales y las guías ES/EN no se separan."""
import re
import unicodedata
from pathlib import Path

import pytest
import yaml

from app.main import app

ROOT = Path(__file__).resolve().parents[1]
DOCS = [
    *ROOT.glob("*.md"), *(ROOT / "docs").glob("*.md"),
    *(ROOT / "docs" / "etapa-2").glob("*.md"),
    *(ROOT / "docs" / "etapa-3").glob("*.md"),
    ROOT / ".github" / "PULL_REQUEST_TEMPLATE.md",
]


def leer(ruta):
    return ruta.read_text(encoding="utf-8")


def sin_codigo(texto):
    return re.sub(r"^```.*?^```", "", texto, flags=re.M | re.S)


def anclas(ruta):
    """Anclas de encabezados con la regla de GitHub: minúsculas, sin signos, espacios a guiones."""
    resultado = set()
    for titulo in re.findall(r"^#+ (.+)$", sin_codigo(leer(ruta)), flags=re.M):
        titulo = re.sub(r"\[([^]]*)]\([^)]*\)", r"\1", titulo).lower().strip()
        limpio = "".join(c for c in titulo if c in " -_" or unicodedata.category(c)[0] in "LN")
        resultado.add(limpio.replace(" ", "-"))
    return resultado


@pytest.mark.parametrize("doc", DOCS, ids=lambda d: d.relative_to(ROOT).as_posix())
def test_enlaces_locales(doc):
    for enlace in re.findall(r"]\(([^)\s]+)\)", sin_codigo(leer(doc))):
        if re.match(r"https?:|mailto:", enlace):
            continue
        ruta, _, ancla = enlace.partition("#")
        destino = (doc.parent / ruta).resolve() if ruta else doc
        assert destino.exists(), f"{enlace} no existe"
        if ancla and destino.suffix == ".md":
            assert ancla in anclas(destino), f"{enlace}: no existe el encabezado"


def test_guias_con_los_mismos_comandos():
    es, en = leer(ROOT / "README.md"), leer(ROOT / "README.en.md")
    bloques = re.compile(r"^```.*?^```", flags=re.M | re.S)
    assert bloques.findall(es) == bloques.findall(en)
    assert len(re.findall(r"^#+ ", sin_codigo(es), flags=re.M)) == len(re.findall(r"^#+ ", sin_codigo(en), flags=re.M))


def test_catalogo_coincide_con_openapi():
    def sin_nombres(ruta):
        return re.sub(r"\{[^}]*}", "{}", ruta.split("?")[0])

    catalogo = leer(ROOT / "docs" / "ENDPOINTS.md")
    publicadas = {(m, sin_nombres(r)) for m, r in re.findall(r"^- `(GET|POST) (/[^`]*)`", catalogo, flags=re.M)}
    reales = {
        (metodo.upper(), sin_nombres(ruta))
        for ruta, metodos in app.openapi()["paths"].items() if not ruta.startswith("/v1")
        for metodo in metodos
    }
    assert publicadas == reales


@pytest.mark.parametrize("nombre", ["bug_report.yml", "feature_request.yml"])
def test_plantillas_de_issues(nombre):
    plantilla = yaml.safe_load(leer(ROOT / ".github" / "ISSUE_TEMPLATE" / nombre))
    assert plantilla["name"] and plantilla["description"]
    ids = [campo["id"] for campo in plantilla["body"] if campo["type"] != "markdown"]
    assert len(ids) == len(set(ids))
    assert all(campo["attributes"].get("label") for campo in plantilla["body"] if campo["type"] != "markdown")


def test_recorrido_evaluacion_bilingue():
    """Ambos idiomas conservan el mismo recorrido público de evidencia."""
    recorridos = []
    for nombre in ("README.md", "README.en.md"):
        texto = leer(ROOT / nombre)
        seccion = texto.split("## ", 2)[1]
        enlaces = re.findall(r"]\(([^)]+)\)", seccion)
        assert "docs/etapa-3/CANDIDATURA.md" in enlaces
        assert "docs/etapa-3/PRUEBA_VOLUNTARIA.md" in enlaces
        recorridos.append(enlaces)
    assert recorridos[0] == recorridos[1]
