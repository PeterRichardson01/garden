"""Checks for the project's Python module-import convention."""

import ast
import importlib.util
import pathlib


def test_python_from_imports_refer_to_submodules():
    """Use from-imports only for modules, not individual symbols."""
    root = pathlib.Path(__file__).resolve().parents[1]
    violations = []
    for directory in (root / "garden", root / "tests"):
        for path in directory.rglob("*.py"):
            tree = ast.parse(
                path.read_text(encoding="utf-8"), filename=str(path)
            )
            for node in ast.walk(tree):
                if not isinstance(node, ast.ImportFrom):
                    continue
                if node.module == "__future__":
                    continue
                for alias in node.names:
                    module_name = f"{node.module}.{alias.name}"
                    try:
                        spec = importlib.util.find_spec(module_name)
                    except (ImportError, ValueError):
                        spec = None
                    if spec is None:
                        violations.append(
                            f"{path.relative_to(root)}:{node.lineno}"
                        )
    assert not violations, f"Non-module imports: {', '.join(violations)}"
