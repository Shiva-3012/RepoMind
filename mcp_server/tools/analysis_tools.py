"""MCP Server - Static Analysis & Health Tools."""
import ast
import logging
import re
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List, Optional

from ..github_client import GitHubClient

logger = logging.getLogger(__name__)


def detect_language(file_path: str) -> str:
    """Detect programming language from file extension."""
    ext = file_path.rsplit(".", 1)[-1].lower() if "." in file_path else ""
    mapping = {
        "py": "python",
        "js": "javascript",
        "jsx": "jsx",
        "ts": "typescript",
        "tsx": "tsx",
        "java": "java",
        "cpp": "cpp",
        "cc": "cpp",
        "c": "c",
        "h": "c",
        "go": "go",
        "rs": "rust",
        "rb": "ruby",
        "php": "php",
        "cs": "csharp",
        "swift": "swift",
        "kt": "kotlin",
        "html": "html",
        "css": "css",
        "json": "json",
        "yaml": "yaml",
        "yml": "yaml",
        "toml": "toml",
        "md": "markdown",
        "sql": "sql",
        "sh": "bash",
        "ps1": "powershell",
        "txt": "text",
    }
    return mapping.get(ext, "text")


def analyze_source_metrics(file_path: str, content: str) -> Dict[str, Any]:
    """Compute real static metrics for a source file using AST (Python) or regex."""
    lines = content.splitlines()
    non_empty = [ln for ln in lines if ln.strip()]
    language = detect_language(file_path)

    metrics: Dict[str, Any] = {
        "file_path": file_path,
        "language": language,
        "total_lines": len(lines),
        "non_empty_lines": len(non_empty),
        "blank_lines": len(lines) - len(non_empty),
        "functions": 0,
        "classes": 0,
        "imports": 0,
        "estimated_complexity": 1,
        "max_function_lines": 0,
        "static_signals": [],
        "syntax_error": None,
    }

    if language == "python":
        try:
            tree = ast.parse(content)
            funcs = [n for n in ast.walk(tree) if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef))]
            classes = [n for n in ast.walk(tree) if isinstance(n, ast.ClassDef)]
            imports = [n for n in ast.walk(tree) if isinstance(n, (ast.Import, ast.ImportFrom))]

            complexity = 1
            for node in ast.walk(tree):
                if isinstance(
                    node,
                    (ast.If, ast.For, ast.AsyncFor, ast.While, ast.ExceptHandler, ast.With, ast.AsyncWith, ast.IfExp),
                ):
                    complexity += 1
                elif isinstance(node, ast.BoolOp):
                    complexity += max(0, len(node.values) - 1)

            signals: List[Dict[str, Any]] = []
            max_fn_len = 0
            for fn in funcs:
                end_ln = getattr(fn, "end_lineno", fn.lineno) or fn.lineno
                length = max(1, end_ln - fn.lineno + 1)
                max_fn_len = max(max_fn_len, length)
                if length > 60:
                    signals.append(
                        {
                            "type": "Long function",
                            "severity": "medium",
                            "line": fn.lineno,
                            "detail": f"Function '{fn.name}' spans {length} lines.",
                        }
                    )

            for node in ast.walk(tree):
                if isinstance(node, ast.ExceptHandler) and node.type is None:
                    signals.append(
                        {
                            "type": "Bare except",
                            "severity": "medium",
                            "line": node.lineno,
                            "detail": "Bare 'except:' catches system-exiting exceptions; specify an exception type.",
                        }
                    )
                elif isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id in {"eval", "exec"}:
                    signals.append(
                        {
                            "type": "Dynamic execution",
                            "severity": "high",
                            "line": node.lineno,
                            "detail": f"Call to '{node.func.id}()' may introduce security risks if fed untrusted input.",
                        }
                    )

            # Flag TODO/FIXME comments
            for idx, ln in enumerate(lines, start=1):
                if re.search(r"#\s*(TODO|FIXME|HACK|XXX)\b", ln, re.IGNORECASE):
                    signals.append(
                        {
                            "type": "Comment marker",
                            "severity": "low",
                            "line": idx,
                            "detail": ln.strip()[:120],
                        }
                    )

            metrics.update(
                {
                    "functions": len(funcs),
                    "classes": len(classes),
                    "imports": len(imports),
                    "estimated_complexity": complexity,
                    "max_function_lines": max_fn_len,
                    "static_signals": signals[:25],
                }
            )
        except SyntaxError as e:
            metrics["syntax_error"] = f"Line {e.lineno}: {e.msg}"
            metrics["static_signals"].append(
                {
                    "type": "Syntax error",
                    "severity": "high",
                    "line": e.lineno,
                    "detail": e.msg,
                }
            )
    else:
        # Language-agnostic static heuristics
        fn_patterns = r"\b(function|def|fn|func)\s+\w+|=>\s*\{|\bpublic\s+\w+\s+\w+\s*\("
        cls_patterns = r"\b(class|interface|struct)\s+\w+"
        imp_patterns = r"^\s*(import|from|require|use|#include)\b"
        ctrl_patterns = r"\b(if|else\s+if|elif|for|while|switch|case|catch)\b"

        metrics["functions"] = len(re.findall(fn_patterns, content))
        metrics["classes"] = len(re.findall(cls_patterns, content))
        metrics["imports"] = len(re.findall(imp_patterns, content, re.MULTILINE))
        metrics["estimated_complexity"] = 1 + len(re.findall(ctrl_patterns, content))
        signals = []
        for idx, ln in enumerate(lines, start=1):
            if re.search(r"(//|#|/\*)\s*(TODO|FIXME|HACK|XXX)\b", ln, re.IGNORECASE):
                signals.append(
                    {
                        "type": "Comment marker",
                        "severity": "low",
                        "line": idx,
                        "detail": ln.strip()[:120],
                    }
                )
        metrics["static_signals"] = signals[:20]

    return metrics


def register_analysis_tools(mcp) -> Dict[str, Any]:
    """Register repository & code analysis tools on an MCPServer instance."""

    @mcp.tool()
    def analyze_repository_structure(
        repository_url: str,
        branch: Optional[str] = None,
    ) -> Dict[str, Any]:
        """Analyze top-level structure, entry points, and languages of a repository."""
        try:
            client = GitHubClient()
            repo_info = client.get_repository_info(repository_url)
            files = client.list_repository_files(repository_url, "", branch)
            languages = client.get_repository_languages(repository_url)

            root_files = [f for f in files if f["type"] == "file"]
            directories = [f for f in files if f["type"] == "dir"]
            entry_points = [
                f["name"]
                for f in root_files
                if f["name"].lower()
                in {
                    "readme.md",
                    "readme.rst",
                    "license",
                    "pyproject.toml",
                    "requirements.txt",
                    "package.json",
                    "main.py",
                    "app.py",
                    "index.js",
                    "index.ts",
                    "dockerfile",
                }
            ]
            return {
                "success": True,
                "data": {
                    "repository": repo_info,
                    "root_files_count": len(root_files),
                    "directories_count": len(directories),
                    "languages": languages,
                    "entry_points": entry_points,
                },
            }
        except Exception as e:
            logger.error("Error in analyze_repository_structure: %s", e)
            return {"success": False, "error": str(e)}

    @mcp.tool()
    def analyze_code_file(
        repository_url: str,
        file_path: str,
        branch: Optional[str] = None,
    ) -> Dict[str, Any]:
        """Compute static code metrics for a real file from a GitHub repository."""
        try:
            client = GitHubClient()
            file_data = client.read_repository_file(repository_url, file_path, branch)
            metrics = analyze_source_metrics(file_path, file_data["content"])
            return {"success": True, "data": metrics}
        except Exception as e:
            return {"success": False, "error": str(e)}

    @mcp.tool()
    def generate_repository_health_report(
        repository_url: str,
        branch: Optional[str] = None,
    ) -> Dict[str, Any]:
        """Generate a real activity & documentation snapshot for a repository."""
        try:
            client = GitHubClient()
            repo_info = client.get_repository_info(repository_url)
            commits = client.list_repository_commits(repository_url, branch, limit=30)
            cutoff = datetime.now(timezone.utc) - timedelta(days=30)
            recent_30d = 0
            for c in commits:
                if c.get("date"):
                    try:
                        dt = datetime.fromisoformat(c["date"].replace("Z", "+00:00"))
                        if dt >= cutoff:
                            recent_30d += 1
                    except Exception:
                        pass
            return {
                "success": True,
                "data": {
                    "repository": repo_info,
                    "recent_commits_30d": recent_30d,
                    "generated_at": datetime.now(timezone.utc).isoformat(),
                },
            }
        except Exception as e:
            return {"success": False, "error": str(e)}

    return {
        "analyze_repository_structure": analyze_repository_structure,
        "analyze_code_file": analyze_code_file,
        "generate_repository_health_report": generate_repository_health_report,
    }
