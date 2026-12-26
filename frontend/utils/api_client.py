"""HTTP API client connecting Streamlit frontend to FastAPI backend."""
import os
from typing import Any, Dict, List, Optional, Tuple

import httpx

DEFAULT_API_BASE_URL = os.getenv("API_BASE_URL", "http://127.0.0.1:8000").rstrip("/")


def get_api_base_url() -> str:
    return os.getenv("API_BASE_URL", DEFAULT_API_BASE_URL).rstrip("/")


def _request(
    method: str,
    path: str,
    *,
    json_body: Optional[Dict[str, Any]] = None,
    params: Optional[Dict[str, Any]] = None,
    timeout: float = 45.0,
) -> Tuple[bool, Any, Optional[str]]:
    """Execute an HTTP request against the FastAPI backend with clean error messages."""
    url = f"{get_api_base_url()}{path}"
    try:
        with httpx.Client(timeout=timeout) as client:
            resp = client.request(method, url, json=json_body, params=params)
        if resp.status_code >= 400:
            detail = None
            try:
                body = resp.json()
                detail = body.get("detail") or body.get("error") or resp.text
            except Exception:
                detail = resp.text
            return False, None, str(detail)[:600]
        return True, resp.json(), None
    except httpx.ConnectError:
        return (
            False,
            None,
            f"Cannot reach FastAPI backend at {get_api_base_url()}. Start services with run_dev.ps1.",
        )
    except httpx.TimeoutException:
        return False, None, "Request timed out. The repository query or local Ollama model is still busy."
    except Exception as e:
        return False, None, f"API request failed: {e}"


def get_backend_health() -> Tuple[bool, Optional[Dict[str, Any]], Optional[str]]:
    return _request("GET", "/health", timeout=5.0)


def get_system_status() -> Tuple[bool, Optional[Dict[str, Any]], Optional[str]]:
    return _request("GET", "/api/status", timeout=15.0)


def get_public_config() -> Tuple[bool, Optional[Dict[str, Any]], Optional[str]]:
    ok, data, err = _request("GET", "/api/config", timeout=8.0)
    return ok, (data or {}).get("data") if ok else None, err


def get_frontend_bootstrap() -> Tuple[bool, Optional[Dict[str, Any]], Optional[str]]:
    ok, data, err = _request("GET", "/api/bootstrap", timeout=8.0)
    return ok, (data or {}).get("data") if ok else None, err


def connect_repository(repo_url: str, github_token: Optional[str] = None) -> Tuple[bool, Optional[Dict[str, Any]], Optional[str]]:
    payload: Dict[str, Any] = {"repo_url": repo_url.strip()}
    if github_token and github_token.strip():
        payload["github_token"] = github_token.strip()
    ok, data, err = _request("POST", "/api/connect", json_body=payload, timeout=30.0)
    return ok, (data or {}).get("data") if ok else None, err


def fetch_repository_overview(repo_url: str) -> Tuple[bool, Optional[Dict[str, Any]], Optional[str]]:
    ok, data, err = _request("POST", "/api/repository/overview", json_body={"repo_url": repo_url}, timeout=60.0)
    return ok, (data or {}).get("data") if ok else None, err


def fetch_repository_files(repo_url: str, path: str = "", branch: Optional[str] = None) -> Tuple[bool, Optional[List[Dict[str, Any]]], Optional[str]]:
    params: Dict[str, Any] = {"repo_url": repo_url, "path": path}
    if branch:
        params["branch"] = branch
    ok, data, err = _request("GET", "/api/repository/files", params=params, timeout=30.0)
    return ok, (data or {}).get("data") if ok else None, err


def fetch_repository_tree(repo_url: str, branch: Optional[str] = None, max_files: int = 400) -> Tuple[bool, Optional[List[Dict[str, Any]]], Optional[str]]:
    params: Dict[str, Any] = {"repo_url": repo_url, "max_files": max_files}
    if branch:
        params["branch"] = branch
    ok, data, err = _request("GET", "/api/repository/tree", params=params, timeout=30.0)
    return ok, (data or {}).get("data") if ok else None, err


def fetch_repository_file(repo_url: str, file_path: str, branch: Optional[str] = None) -> Tuple[bool, Optional[Dict[str, Any]], Optional[str]]:
    params: Dict[str, Any] = {"repo_url": repo_url, "file_path": file_path}
    if branch:
        params["branch"] = branch
    ok, data, err = _request("GET", "/api/repository/file", params=params, timeout=30.0)
    return ok, (data or {}).get("data") if ok else None, err


def fetch_issues(repo_url: str, state: str = "open", limit: int = 30) -> Tuple[bool, Optional[List[Dict[str, Any]]], Optional[str]]:
    ok, data, err = _request(
        "GET",
        "/api/repository/issues",
        params={"repo_url": repo_url, "state": state, "limit": limit},
        timeout=30.0,
    )
    return ok, (data or {}).get("data") if ok else None, err


def fetch_issue_detail(repo_url: str, issue_number: int) -> Tuple[bool, Optional[Dict[str, Any]], Optional[str]]:
    ok, data, err = _request(
        "GET",
        f"/api/repository/issues/{issue_number}",
        params={"repo_url": repo_url},
        timeout=30.0,
    )
    return ok, (data or {}).get("data") if ok else None, err


def fetch_pull_requests(repo_url: str, state: str = "open", limit: int = 20) -> Tuple[bool, Optional[List[Dict[str, Any]]], Optional[str]]:
    ok, data, err = _request(
        "GET",
        "/api/repository/prs",
        params={"repo_url": repo_url, "state": state, "limit": limit},
        timeout=30.0,
    )
    return ok, (data or {}).get("data") if ok else None, err


def fetch_pull_request_detail(repo_url: str, pr_number: int) -> Tuple[bool, Optional[Dict[str, Any]], Optional[str]]:
    ok, data, err = _request(
        "GET",
        f"/api/repository/prs/{pr_number}",
        params={"repo_url": repo_url},
        timeout=30.0,
    )
    return ok, (data or {}).get("data") if ok else None, err


def fetch_health_report(repo_url: str) -> Tuple[bool, Optional[Dict[str, Any]], Optional[str]]:
    ok, data, err = _request("POST", "/api/repository/health", json_body={"repo_url": repo_url}, timeout=60.0)
    return ok, (data or {}).get("data") if ok else None, err


def fetch_connected_history(limit: int = 8) -> Tuple[bool, Optional[List[Dict[str, Any]]], Optional[str]]:
    ok, data, err = _request("GET", "/api/repositories/history", params={"limit": limit}, timeout=10.0)
    return ok, (data or {}).get("data") if ok else None, err


def test_ollama(
    base_url: str,
    model: str,
    send_probe: bool = False,
) -> Tuple[bool, Optional[Dict[str, Any]], Optional[str]]:
    ok, data, err = _request(
        "POST",
        "/api/llm/test",
        json_body={
            "provider": "ollama",
            "base_url": base_url,
            "model": model,
            "send_probe": send_probe,
        },
        timeout=60.0 if send_probe else 15.0,
    )
    return ok, (data or {}).get("data") if ok else None, err


def send_chat(
    *,
    message: str,
    history: List[Dict[str, str]],
    repo_url: Optional[str],
    repo_context: Optional[Dict[str, Any]],
    session_id: Optional[int],
    provider: str,
    model: str,
    base_url: str,
    temperature: float,
    max_tokens: int,
) -> Tuple[bool, Optional[Dict[str, Any]], Optional[str]]:
    ok, data, err = _request(
        "POST",
        "/api/llm/chat",
        json_body={
            "message": message,
            "history": history,
            "repo_url": repo_url,
            "repo_context": repo_context,
            "session_id": session_id,
            "provider": provider,
            "model": model,
            "base_url": base_url,
            "temperature": temperature,
            "max_tokens": max_tokens,
        },
        timeout=180.0,
    )
    return ok, (data or {}).get("data") if ok else None, err


def run_issue_analysis(
    *,
    repo_url: str,
    issue_number: int,
    provider: str,
    model: str,
    base_url: str,
    temperature: float,
    max_tokens: int,
) -> Tuple[bool, Optional[Dict[str, Any]], Optional[str]]:
    ok, data, err = _request(
        "POST",
        "/api/analyze/issue",
        json_body={
            "repo_url": repo_url,
            "issue_number": issue_number,
            "provider": provider,
            "model": model,
            "base_url": base_url,
            "temperature": temperature,
            "max_tokens": max_tokens,
        },
        timeout=180.0,
    )
    return ok, (data or {}).get("data") if ok else None, err


def run_pr_analysis(
    *,
    repo_url: str,
    pr_number: int,
    provider: str,
    model: str,
    base_url: str,
    temperature: float,
    max_tokens: int,
) -> Tuple[bool, Optional[Dict[str, Any]], Optional[str]]:
    ok, data, err = _request(
        "POST",
        "/api/analyze/pr",
        json_body={
            "repo_url": repo_url,
            "pr_number": pr_number,
            "provider": provider,
            "model": model,
            "base_url": base_url,
            "temperature": temperature,
            "max_tokens": max_tokens,
        },
        timeout=180.0,
    )
    return ok, (data or {}).get("data") if ok else None, err


def run_code_analysis(
    *,
    repo_url: Optional[str],
    file_path: str,
    branch: Optional[str],
    custom_code: Optional[str],
    provider: str,
    model: str,
    base_url: str,
    temperature: float,
    max_tokens: int,
) -> Tuple[bool, Optional[Dict[str, Any]], Optional[str]]:
    payload: Dict[str, Any] = {
        "file_path": file_path,
        "provider": provider,
        "model": model,
        "base_url": base_url,
        "temperature": temperature,
        "max_tokens": max_tokens,
    }
    if custom_code is not None:
        payload["custom_code"] = custom_code
    else:
        payload["repo_url"] = repo_url
        if branch:
            payload["branch"] = branch
    ok, data, err = _request("POST", "/api/analyze/code", json_body=payload, timeout=180.0)
    return ok, (data or {}).get("data") if ok else None, err
