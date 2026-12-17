"""Checks for the project's Python module-import convention."""

import ast
import importlib.util
import pathlib


def _is_submodule_import(
    node: ast.ImportFrom, imported_name: str, package: str
) -> bool:
    """Determine whether an imported name identifies an actual submodule."""
    module_name = "." * node.level + (node.module or "")
    try:
        if node.level:
            module_name = importlib.util.resolve_name(module_name, package)
        return (
            importlib.util.find_spec(f"{module_name}.{imported_name}")
            is not None
        )
    except (ImportError, ValueError):
        return False


def test_relative_submodule_import_is_allowed():
    """Permit module imports using an explicit relative package."""
    node = ast.parse("from . import config").body[0]

    assert _is_submodule_import(node, "config", "garden")


def test_relative_symbol_import_is_rejected():
    """Reject symbols imported from a relative module."""
    node = ast.parse("from .config import Config").body[0]

    assert not _is_submodule_import(node, "Config", "garden")


def test_python_from_imports_refer_to_submodules():
    """Use from-imports only for modules, not individual symbols."""
    root = pathlib.Path(__file__).resolve().parents[1]
    violations = []
    for directory in (root / "garden", root / "tests"):
        for path in directory.rglob("*.py"):
            tree = ast.parse(
                path.read_text(encoding="utf-8"), filename=str(path)
            )
            package = ".".join(
                path.relative_to(root).with_suffix("").parts[:-1]
            )
            for node in ast.walk(tree):
                if not isinstance(node, ast.ImportFrom):
                    continue
                if node.module == "__future__":
                    continue
                for alias in node.names:
                    if not _is_submodule_import(node, alias.name, package):
                        violations.append(
                            f"{path.relative_to(root)}:{node.lineno}"
                        )
    assert not violations, f"Non-module imports: {', '.join(violations)}"
