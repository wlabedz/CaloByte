import subprocess
import sys
from pathlib import Path

import pytest

BACKEND = Path(__file__).parent.parent
MODEL_MODULES = sorted(
    ".".join(path.relative_to(BACKEND).with_suffix("").parts)
    for path in (BACKEND / "calobyte").glob("*/models.py")
)


def run_isolated(code):
    result = subprocess.run([sys.executable, "-c", code], cwd=BACKEND, capture_output=True, text=True)
    assert result.returncode == 0, result.stderr
    return result.stdout


def test_registry_covers_every_models_module():
    loaded = run_isolated("import sys, calobyte.models; print(*sys.modules)").split()
    assert MODEL_MODULES
    assert set(MODEL_MODULES) <= set(loaded)


@pytest.mark.parametrize("module", MODEL_MODULES)
def test_models_module_resolves_foreign_keys_alone(module):
    run_isolated(f"import {module}; from calobyte.core.db import Base; Base.metadata.sorted_tables")
