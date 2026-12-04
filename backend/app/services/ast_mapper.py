"""Stage 2: Python AST symbol, import, and call-graph extractor."""

import ast
from pathlib import Path
from typing import Dict, List, Set

from app.models.schemas import ASTFileNode, ASTIndex, ASTSymbol

IGNORED_DIRS: Set[str] = {
    ".git",
    "__pycache__",
    ".venv",
    "venv",
    "env",
    "node_modules",
    ".pytest_cache",
    "dist",
    "build",
}


class _CallCollector(ast.NodeVisitor):
    """Collects function/method call names inside an AST node."""

    def __init__(self) -> None:
        self.calls: List[str] = []

    def visit_Call(self, node: ast.Call) -> None:
        name = _extract_call_name(node.func)
        if name and name not in self.calls:
            self.calls.append(name)
        self.generic_visit(node)


def _extract_call_name(node: ast.AST) -> str:
    if isinstance(node, ast.Name):
        return node.id
    if isinstance(node, ast.Attribute):
        parent = _extract_call_name(node.value)
        return f"{parent}.{node.attr}" if parent else node.attr
    return ""


def _collect_calls(node: ast.AST) -> List[str]:
    collector = _CallCollector()
    for child in ast.iter_child_nodes(node):
        collector.visit(child)
    return collector.calls


def build_ast_index(workspace: Path) -> ASTIndex:
    """Parse all Python files in `workspace` and return a structured ASTIndex."""
    files: List[ASTFileNode] = []
    call_edges: List[Dict[str, str]] = []

    py_files = sorted(
        p
        for p in workspace.rglob("*.py")
        if not any(part in IGNORED_DIRS for part in p.relative_to(workspace).parts)
    )

    for py_file in py_files:
        rel_path = py_file.relative_to(workspace).as_posix()
        try:
            source = py_file.read_text(encoding="utf-8")
            tree = ast.parse(source, filename=rel_path)
        except (OSError, UnicodeDecodeError, SyntaxError):
            continue

        imports: List[str] = []
        symbols: List[ASTSymbol] = []
        line_count = len(source.splitlines())

        for node in tree.body:
            if isinstance(node, ast.Import):
                for alias in node.names:
                    imports.append(alias.name)
            elif isinstance(node, ast.ImportFrom):
                module = node.module or ""
                names = ", ".join(alias.name for alias in node.names)
                imports.append(f"{module}: {names}" if module else names)
            elif isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                calls = _collect_calls(node)
                symbols.append(
                    ASTSymbol(
                        name=node.name,
                        kind="function",
                        file_path=rel_path,
                        start_line=node.lineno,
                        end_line=getattr(node, "end_lineno", node.lineno),
                        calls=calls,
                        docstring=ast.get_docstring(node),
                    )
                )
                for target in calls:
                    call_edges.append(
                        {"source": f"{rel_path}::{node.name}", "target": target}
                    )
            elif isinstance(node, ast.ClassDef):
                symbols.append(
                    ASTSymbol(
                        name=node.name,
                        kind="class",
                        file_path=rel_path,
                        start_line=node.lineno,
                        end_line=getattr(node, "end_lineno", node.lineno),
                        calls=[],
                        docstring=ast.get_docstring(node),
                    )
                )
                for item in node.body:
                    if isinstance(item, (ast.FunctionDef, ast.AsyncFunctionDef)):
                        calls = _collect_calls(item)
                        qualified = f"{node.name}.{item.name}"
                        symbols.append(
                            ASTSymbol(
                                name=qualified,
                                kind="method",
                                file_path=rel_path,
                                start_line=item.lineno,
                                end_line=getattr(item, "end_lineno", item.lineno),
                                calls=calls,
                                docstring=ast.get_docstring(item),
                            )
                        )
                        for target in calls:
                            call_edges.append(
                                {"source": f"{rel_path}::{qualified}", "target": target}
                            )

        files.append(
            ASTFileNode(
                file_path=rel_path,
                imports=imports,
                symbols=symbols,
                line_count=line_count,
            )
        )

    return ASTIndex(files=files, call_edges=call_edges)


def format_numbered_sources(
    workspace: Path,
    ast_index: ASTIndex,
    max_chars: int = 45000,
) -> str:
    """Format workspace Python files with explicit line numbers for LLM context."""
    # Prioritize application source files before test files
    ordered_files = sorted(
        ast_index.files,
        key=lambda f: (
            1 if ("test" in f.file_path.lower()) else 0,
            f.file_path,
        ),
    )

    chunks: List[str] = []
    total_chars = 0

    for file_node in ordered_files:
        full_path = workspace / file_node.file_path
        try:
            lines = full_path.read_text(encoding="utf-8").splitlines()
        except (OSError, UnicodeDecodeError):
            continue

        numbered = "\n".join(f"{idx}: {line}" for idx, line in enumerate(lines, start=1))
        block = f"=== FILE: {file_node.file_path} ===\n{numbered}\n"

        if total_chars + len(block) > max_chars:
            continue
        chunks.append(block)
        total_chars += len(block)

    return "\n".join(chunks)
