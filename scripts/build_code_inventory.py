"""Generate a source-linked inventory of repository Python interfaces."""
from __future__ import annotations

import ast
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def describe(node: ast.AST) -> str:
    """Extract documented purpose without inventing undocumented behavior."""
    doc = ast.get_docstring(node) or "No interface docstring; inspect the linked implementation."
    return " ".join(doc.split()).replace("|", "\\|")


def main() -> None:
    """List maintained Python files and their source-level classes and functions."""
    lines = ["# Python code inventory", "", "Generated from the repository source by `scripts/build_code_inventory.py`.",
             "Entries quote interface docstrings; undocumented behavior is marked explicitly.",
             "Repository-authored means implemented for this project, with AI assistance;",
             "it does not imply that the underlying architecture or algorithm was invented here.",
             "See the README for maintained final-project entry points and reused foundations.", ""]
    modules = interfaces = 0
    for directory in ["src", "scripts", "tests"]:
        for path in sorted((ROOT / directory).rglob("*.py")):
            source = path.read_text(encoding="utf-8-sig")
            tree = ast.parse(source)
            name = path.relative_to(ROOT).as_posix()
            lines.extend([f"## `{name}`", "", f"[Source](../{name})", "", describe(tree), ""])
            modules += 1
            for node in tree.body:
                if not isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
                    continue
                kind = "Class" if isinstance(node, ast.ClassDef) else "Function"
                lines.append(f"- **{kind} `{node.name}`** ([line {node.lineno}](../{name}#L{node.lineno})): {describe(node)}")
                interfaces += 1
                if isinstance(node, ast.ClassDef):
                    for method in node.body:
                        if isinstance(method, (ast.FunctionDef, ast.AsyncFunctionDef)):
                            lines.append(f"  - `{node.name}.{method.name}` ([line {method.lineno}](../{name}#L{method.lineno})): {describe(method)}")
                            interfaces += 1
            lines.append("")
    (ROOT / "docs/CODE_INVENTORY.md").write_text("\n".join(lines), encoding="utf-8")
    print(f"Documented {modules} Python files and {interfaces} interfaces")


if __name__ == "__main__":
    main()
