"""Backend rules from backend/AGENTS.md, enforced in CI. Change a rule there and here together."""

import ast
import re
from collections.abc import Iterator
from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config

from app import app

BACKEND = Path(__file__).parent.parent
PACKAGE = BACKEND / "calobyte"

ALLOWED_IMPORTS = {
    "core": set(),
    "nutrition": set(),
    "users": {"core", "nutrition"},
    "catalog": {"core", "nutrition", "users"},
    "meals": {"core", "nutrition", "users"},
    "activities": {"core", "nutrition", "users"},
    "chat": {"core", "nutrition", "users", "catalog"},
    "models": {"users", "catalog", "meals", "activities"},
}
FASTAPI_MODULES = {"core/db.py", "users/auth.py"}
GEMINI_MODULE = "core/gemini.py"
PUBLIC_WRITES = {("POST", "/users"), ("POST", "/auth/login"), ("POST", "/auth/logout")}
WRITE_METHODS = {"POST", "PUT", "PATCH", "DELETE"}
UNKNOWN_ID = "00000000-0000-0000-0000-000000000000"

MODULES = sorted(path.relative_to(PACKAGE).as_posix() for path in PACKAGE.rglob("*.py"))


def imported_names(module: str) -> Iterator[str]:
    for node in ast.walk(ast.parse((PACKAGE / module).read_text(encoding="utf-8"))):
        if isinstance(node, ast.Import):
            yield from (alias.name for alias in node.names)
        elif isinstance(node, ast.ImportFrom):
            assert node.level == 0, f"{module}: use absolute imports (from calobyte...)"
            yield from (f"{node.module}.{alias.name}" for alias in node.names)


def imports_library(module: str, library: str) -> bool:
    return any(name.split(".")[0] == library for name in imported_names(module))


@pytest.mark.parametrize("module", [m for m in MODULES if m != "__init__.py"])
def test_packages_depend_only_on_allowed_packages(module):
    package = module.split("/")[0].removesuffix(".py")
    assert package in ALLOWED_IMPORTS, f"new package {package!r}: add it to ALLOWED_IMPORTS"
    used = {name.split(".")[1] for name in imported_names(module) if name.startswith("calobyte.")}
    forbidden = used - ALLOWED_IMPORTS[package] - {package}
    assert not forbidden, f"{module} must not import from {sorted(forbidden)}"


def test_only_routers_know_about_http():
    offenders = [
        m for m in MODULES
        if imports_library(m, "fastapi") and not m.endswith("router.py") and m not in FASTAPI_MODULES
    ]
    assert not offenders, f"raise a domain exception and map it in the router: {offenders}"


def test_gemini_is_called_only_through_core():
    offenders = [m for m in MODULES if imports_library(m, "google") and m != GEMINI_MODULE]
    assert not offenders, f"use calobyte.core.gemini.create_interaction: {offenders}"


def test_write_endpoints_require_login(client):
    writes = {
        (method.upper(), path)
        for path, operations in app.openapi()["paths"].items()
        for method in operations
        if method.upper() in WRITE_METHODS
    }
    assert writes > PUBLIC_WRITES
    unprotected = {
        (method, path)
        for method, path in writes - PUBLIC_WRITES
        if client.request(method, re.sub(r"{\w+}", UNKNOWN_ID, path)).status_code != 401
    }
    assert not unprotected, f"add CurrentUser to: {sorted(unprotected)}"


def test_models_match_migrations(engine):
    command.check(Config(str(BACKEND / "alembic.ini")))


@pytest.mark.parametrize("name", ["requirements.txt", "requirements-dev.txt"])
def test_dependencies_are_pinned(name):
    lines = (BACKEND / name).read_text(encoding="utf-8").split("\n")
    requirements = [line for line in lines if line.strip() and not line.startswith(("#", "-r "))]
    unpinned = [line for line in requirements if not re.match(r"^[\w.-]+(\[[\w,-]+\])?==\S+", line)]
    assert not unpinned, f"pin with ==: {unpinned}"
