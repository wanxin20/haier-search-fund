"""Python AST-based static analysis for skill code security scanning."""

import ast
from dataclasses import dataclass, field

from apps.server.models.enums import ScanSeverity, RiskLevel


@dataclass
class ScanIssue:
    line: int
    col: int
    severity: ScanSeverity
    message: str


# Dangerous built-in functions / modules
DANGEROUS_CALLS = {
    "eval", "exec", "compile", "__import__", "getattr", "setattr", "delattr",
    "globals", "locals", "vars",
}

DANGEROUS_MODULES = {
    "os", "subprocess", "shutil", "sys", "ctypes", "importlib",
    "socket", "http", "urllib", "requests", "pickle", "shelve",
    "tempfile", "signal", "multiprocessing", "threading",
}

DANGEROUS_ATTRS = {
    "__subclasses__", "__bases__", "__globals__", "__code__",
    "__builtins__", "__class__",
}


class _Visitor(ast.NodeVisitor):
    def __init__(self) -> None:
        self.issues: list[ScanIssue] = []

    def visit_Call(self, node: ast.Call) -> None:
        # Check direct dangerous calls: eval(...), exec(...)
        if isinstance(node.func, ast.Name) and node.func.id in DANGEROUS_CALLS:
            self.issues.append(ScanIssue(
                line=node.lineno, col=node.col_offset,
                severity=ScanSeverity.CRITICAL,
                message=f"Dangerous built-in call: {node.func.id}()",
            ))
        # Check os.system, subprocess.run etc.
        if isinstance(node.func, ast.Attribute) and isinstance(node.func.value, ast.Name):
            if node.func.value.id in DANGEROUS_MODULES:
                self.issues.append(ScanIssue(
                    line=node.lineno, col=node.col_offset,
                    severity=ScanSeverity.CRITICAL,
                    message=f"Dangerous module usage: {node.func.value.id}.{node.func.attr}",
                ))
        self.generic_visit(node)

    def visit_Import(self, node: ast.Import) -> None:
        for alias in node.names:
            mod = alias.name.split(".")[0]
            if mod in DANGEROUS_MODULES:
                self.issues.append(ScanIssue(
                    line=node.lineno, col=node.col_offset,
                    severity=ScanSeverity.ERROR,
                    message=f"Import of dangerous module: {alias.name}",
                ))
        self.generic_visit(node)

    def visit_ImportFrom(self, node: ast.ImportFrom) -> None:
        if node.module:
            mod = node.module.split(".")[0]
            if mod in DANGEROUS_MODULES:
                self.issues.append(ScanIssue(
                    line=node.lineno, col=node.col_offset,
                    severity=ScanSeverity.ERROR,
                    message=f"Import from dangerous module: {node.module}",
                ))
        self.generic_visit(node)

    def visit_Attribute(self, node: ast.Attribute) -> None:
        if node.attr in DANGEROUS_ATTRS:
            self.issues.append(ScanIssue(
                line=node.lineno, col=node.col_offset,
                severity=ScanSeverity.CRITICAL,
                message=f"Access to dangerous attribute: {node.attr}",
            ))
        self.generic_visit(node)


class SkillScanner:
    """Static analyser that scans Python skill source code for security issues."""

    @staticmethod
    def scan(code: str) -> dict:
        """
        Returns:
            {
                "ok": bool,
                "risk_level": "none" | "warning" | "error" | "critical",
                "issues": [{"line": int, "col": int, "severity": str, "message": str}, ...]
            }
        """
        try:
            tree = ast.parse(code)
        except SyntaxError as e:
            return {
                "ok": False,
                "risk_level": RiskLevel.ERROR,
                "issues": [{"line": e.lineno or 0, "col": e.offset or 0,
                            "severity": ScanSeverity.ERROR, "message": f"Syntax error: {e.msg}"}],
            }

        visitor = _Visitor()
        visitor.visit(tree)

        if not visitor.issues:
            return {"ok": True, "risk_level": RiskLevel.NONE, "issues": []}

        severities = {i.severity for i in visitor.issues}
        if ScanSeverity.CRITICAL in severities:
            risk = RiskLevel.CRITICAL
        elif ScanSeverity.ERROR in severities:
            risk = RiskLevel.ERROR
        else:
            risk = RiskLevel.WARNING

        return {
            "ok": risk not in (RiskLevel.CRITICAL, RiskLevel.ERROR),
            "risk_level": risk,
            "issues": [
                {"line": i.line, "col": i.col, "severity": i.severity, "message": i.message}
                for i in visitor.issues
            ],
        }
