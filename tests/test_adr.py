"""Mechanical regression tests for the architecture decisions in docs/adr/decisions.md."""

import ast
import sys
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
CORE_DIRS = (ROOT / "intel", ROOT / "tools")
NETWORK_EXEMPTIONS = {"intel/net.py", "intel/github.py"}


def _source_trees(directory):
    """Parse core source files without importing or executing them."""
    for path in sorted(directory.glob("*.py")):
        yield path, ast.parse(path.read_text(encoding="utf-8"), filename=str(path))


def _project_modules():
    """Return first-party module names available to the core."""
    modules = {path.stem for path in ROOT.glob("*.py")}
    for directory in CORE_DIRS:
        modules.update(path.stem for path in directory.glob("*.py"))
        if (directory / "__init__.py").is_file():
            modules.add(directory.name)
    return modules


def _imports(tree):
    """Yield absolute import paths, including names imported from a module."""
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                yield alias.name
        elif isinstance(node, ast.ImportFrom) and node.level == 0 and node.module:
            yield node.module
            for alias in node.names:
                if alias.name != "*":
                    yield f"{node.module}.{alias.name}"


def _relative_path(path):
    return path.relative_to(ROOT).as_posix()


class ArchitectureDecisionTests(unittest.TestCase):
    def test_adr_0003_core_imports_are_standard_library_or_project(self):
        allowed_roots = set(sys.stdlib_module_names) | _project_modules()
        violations = []

        for directory in CORE_DIRS:
            for path, tree in _source_trees(directory):
                for module in _imports(tree):
                    root_module = module.split(".", 1)[0]
                    if root_module not in allowed_roots:
                        violations.append(f"{_relative_path(path)} imports {module}")

        self.assertEqual(
            violations,
            [],
            "ADR-0003: core imports must come from the standard library or this project.",
        )

    def test_adr_0007_intel_never_executes_or_dynamically_imports_content(self):
        violations = []
        forbidden_import_roots = {"importlib", "subprocess"}
        forbidden_calls = {"compile", "eval", "exec", "__import__"}

        for path, tree in _source_trees(ROOT / "intel"):
            os_aliases = set()
            os_functions = set()

            for node in ast.walk(tree):
                if isinstance(node, ast.Import):
                    for alias in node.names:
                        if alias.name.split(".", 1)[0] == "os":
                            os_aliases.add(alias.asname or alias.name.split(".", 1)[0])
                elif isinstance(node, ast.ImportFrom):
                    if node.module and node.module.split(".", 1)[0] in forbidden_import_roots:
                        violations.append(
                            f"{_relative_path(path)} imports {node.module}"
                        )
                    if node.level == 0 and node.module == "os":
                        for alias in node.names:
                            if alias.name in {"system", "popen"}:
                                os_functions.add(alias.asname or alias.name)

                if isinstance(node, ast.Call):
                    function = node.func
                    if isinstance(function, ast.Name):
                        if function.id in forbidden_calls | os_functions:
                            violations.append(
                                f"{_relative_path(path)} calls {function.id}()"
                            )
                    elif (
                        isinstance(function, ast.Attribute)
                        and function.attr in {"system", "popen"}
                        and isinstance(function.value, ast.Name)
                        and function.value.id in os_aliases
                    ):
                        violations.append(
                            f"{_relative_path(path)} calls os.{function.attr}()"
                        )

                if isinstance(node, ast.Import):
                    for alias in node.names:
                        if alias.name.split(".", 1)[0] in forbidden_import_roots:
                            violations.append(
                                f"{_relative_path(path)} imports {alias.name}"
                            )

        self.assertEqual(
            violations,
            [],
            "ADR-0007: imported third-party content must never be executed or dynamically imported.",
        )

    def test_adr_0006_network_imports_stay_in_the_network_modules(self):
        forbidden_modules = {"urllib.request", "http.client", "socket"}
        violations = []

        for path, tree in _source_trees(ROOT / "intel"):
            if _relative_path(path) in NETWORK_EXEMPTIONS:
                continue
            for module in _imports(tree):
                if any(
                    module == forbidden or module.startswith(forbidden + ".")
                    for forbidden in forbidden_modules
                ):
                    violations.append(
                        f"{_relative_path(path)} imports {module}"
                    )

        self.assertEqual(
            violations,
            [],
            "ADR-0006: network imports are allowed only in intel/net.py and intel/github.py.",
        )


if __name__ == "__main__":
    unittest.main()
