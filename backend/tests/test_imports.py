"""Each way into the app imports on its own. A circle of imports can hide behind another order."""

import subprocess
import sys
from pathlib import Path

import pytest

BACKEND_DIR = Path(__file__).resolve().parents[1]
SERVICES = sorted(path.stem for path in (BACKEND_DIR / "app" / "services").glob("*.py"))


@pytest.mark.parametrize(
    "module",
    ["app.cli", "app.main", *(f"app.services.{name}" for name in SERVICES if name != "__init__")],
)
def test_module_imports_in_a_fresh_interpreter(module: str) -> None:
    result = subprocess.run(
        [sys.executable, "-c", f"import {module}"], cwd=BACKEND_DIR, capture_output=True, text=True
    )

    assert result.returncode == 0, result.stderr[-1500:]
