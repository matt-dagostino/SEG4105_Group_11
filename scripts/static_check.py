#!/usr/bin/env python3
"""
Focused static analysis for the Phase 2 ETL and schedule modules.

Flags: bare except clauses, eval/exec calls, and inline formatted/concatenated
SQL passed to SQLite execution methods.
"""

from __future__ import annotations

import ast
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TARGETS = [
    ROOT / "src" / "smartroute" / "pipeline.py",
    ROOT / "src" / "smartroute" / "cases.py",
    ROOT / "scripts" / "simulate.py",
]


class Finding:
    def __init__(self, path: Path, line: int, rule: str, detail: str) -> None:
        self.path = path
        self.line = line
        self.rule = rule
        self.detail = detail

    def __str__(self) -> str:
        return f"{self.path}:{self.line}: [{self.rule}] {self.detail}"


class Checker(ast.NodeVisitor):
    def __init__(self, path: Path) -> None:
        self.path = path
        self.findings: list[Finding] = []

    def visit_ExceptHandler(self, node: ast.ExceptHandler) -> None:
        if node.type is None:
            self.findings.append(
                Finding(self.path, node.lineno, "bare-except", "bare except clause")
            )
        self.generic_visit(node)

    def visit_Call(self, node: ast.Call) -> None:
        func = node.func
        name = ""
        if isinstance(func, ast.Name):
            name = func.id
        elif isinstance(func, ast.Attribute):
            name = func.attr

        if name in {"eval", "exec"}:
            self.findings.append(
                Finding(self.path, node.lineno, "dangerous-call", f"call to {name}()")
            )

        if name in {"execute", "executemany", "executescript"} and node.args:
            sql_arg = node.args[0]
            if self._looks_like_dynamic_sql(sql_arg):
                self.findings.append(
                    Finding(
                        self.path,
                        node.lineno,
                        "dynamic-sql",
                        "inline formatted or concatenated SQL",
                    )
                )
        self.generic_visit(node)

    def _looks_like_dynamic_sql(self, node: ast.AST) -> bool:
        if isinstance(node, ast.BinOp) and isinstance(node.op, (ast.Add, ast.Mod)):
            return True
        if isinstance(node, ast.JoinedStr):
            return True
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute):
            if node.func.attr == "format":
                return True
        return False


def scan(path: Path) -> list[Finding]:
    tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
    checker = Checker(path)
    checker.visit(tree)
    return checker.findings


def main() -> int:
    all_findings: list[Finding] = []
    scanned = 0
    for path in TARGETS:
        if not path.exists():
            print(f"missing target: {path}", file=sys.stderr)
            return 2
        findings = scan(path)
        all_findings.extend(findings)
        scanned += 1
        print(f"scanned {path.relative_to(ROOT)}")

    if all_findings:
        for finding in all_findings:
            print(finding)
        print(f"FAIL: {len(all_findings)} finding(s) across {scanned} module(s)")
        return 1

    print(f"OK: {scanned} modules scanned, zero findings")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
