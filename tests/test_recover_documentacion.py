"""Lee el docstring mediante AST: nunca importa ni ejecuta la recuperación."""
import ast
from pathlib import Path


def test_recuperacion_documenta_neon_y_advierte_escrituras():
    texto = Path('scripts/recover.py').read_text(encoding='utf-8')
    doc = ast.get_docstring(ast.parse(texto))
    assert doc is not None
    assert 'Neon' in doc
    assert 'Render aloja el servicio web' in doc
    assert 'modifica la base destino' in doc
    assert 'copia desechable' in doc
    assert 'caduca la base PostgreSQL del plan free de Render' not in doc
