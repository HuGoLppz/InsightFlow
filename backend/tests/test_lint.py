"""El linter (Ruff) forma parte de la suite habitual (entrada 46).

Solo comprueba errores (pyproject.toml, [tool.ruff.lint]): nombres sin definir,
importaciones sin usar… Un nombre sin definir en una función que los tests
sustituyen no lo ve ningún otro test (entrada 45).
"""

import subprocess
import sys
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parents[1]


def test_ruff_finds_no_errors():
    result = subprocess.run([sys.executable, "-m", "ruff", "check", "--output-format", "concise", "."],
                            cwd=BACKEND_DIR, capture_output=True, text=True)
    assert result.returncode == 0, result.stdout + result.stderr
