"""Backend API - FastAPI Router."""
import asyncio
import logging
from datetime import datetime
from typing import Any, Dict, List, Optional

import httpx
from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy import desc, select

from ai_engine.llm_client import LLMClient, LLMClientError
from ai_engine.orchestrator import AIOrchestrator
from backend.core.config import get_settings
from backend.core.database import (
    check_database_health,
    get_db_session,
    is_database_initialized,
)
from backend.models.database_models import (
    AnalysisHistory,
    ChatMessage,
    ChatSession,
    ConnectedRepository,
    RepositoryReport,
)
from backend.services.github_service import GitHubService

logger = logging.getLogger("repomind.api")
router = APIRouter(tags=["RepoMind"])

_service: Optional[GitHubService] = None


def set_service(service: GitHubService) -> None:
    """Set the shared GitHubService instance."""
    global _service
    _service = service


def get_service() -> GitHubService:
    """Get or lazily initialize the shared GitHubService instance."""
    global _service
    if _service is None:
        _service = GitHubService()
    return _service


# ---------- Request Models ----------

class ConnectRequest(BaseModel):
    repo_url: str = Field(..., min_length=3, description="GitHub URL or owner/repo")
    github_token: Optional[str] = Field(None, description="Optional PAT override")


class RepoOnlyRequest(BaseModel):
    repo_url: str = Field(..., min_length=3)
    github_token: Optional[str] = None


class LLMTestRequest(BaseModel):
    provider: Optional[str] = None
    model: Optional[str] = None
    base_url: Optional[str] = None
    send_probe: bool = False


class ChatRequestBody(BaseModel):
    message: str = Field(..., min_length=1)
    history: List[Dict[str, str]] = Field(default_factory=list)
    repo_url: Optional[str] = None
    repo_context: Optional[Dict[str, Any]] = None
    session_id: Optional[int] = None
    provider: Optional[str] = None
    model: Optional[str] = None
    base_url: Optional[str] = None
    temperature: Optional[float] = Field(None, ge=0.0, le=2.0)
    max_tokens: Optional[int] = Field(None, ge=64, le=16000)


class AnalyzeIssueRequest(BaseModel):
    repo_url: str = Field(..., min_length=3)
    issue_number: int = Field(..., ge=1)
    github_token: Optional[str] = None
    provider: Optional[str] = None
    model: Optional[str] = None
    base_url: Optional[str] = None
    temperature: Optional[float] = None
    max_tokens: Optional[int] = None


class AnalyzePRRequest(BaseModel):
    repo_url: str = Field(..., min_length=3)
    pr_number: int = Field(..., ge=1)
    github_token: Optional[str] = None
    provider: Optional[str] = None
    model: Optional[str] = None
    base_url: Optional[str] = None
    temperature: Optional[float] = None
    max_tokens: Optional[int] = None


class AnalyzeCodeRequest(BaseModel):
    repo_url: Optional[str] = None
    file_path: str = Field(..., min_length=1)
    branch: Optional[str] = None
    custom_code: Optional[str] = None
    github_token: Optional[str] = None
    provider: Optional[str] = None
    model: Optional[str] = None
    base_url: Optional[str] = None
    temperature: Optional[float] = None
    max_tokens: Optional[int] = None


# ---------- DB Helpers (best-effort persistence) ----------

async def _upsert_repository(info: Dict[str, Any]) -> Optional[int]:
    if not is_database_initialized():
        return None
    try:
        async with get_db_session() as session:
            result = await session.execute(
                select(ConnectedRepository).where(ConnectedRepository.repository_url == info["url"])
            )
            row = result.scalar_one_or_none()
            if row:
                row.description = info.get("description")
                row.default_branch = info.get("default_branch", "main")
                row.is_private = bool(info.get("is_private", False))
                row.stars = int(info.get("stars", 0))
                row.forks = int(info.get("forks", 0))
                row.language = info.get("language")
                row.last_analyzed = datetime.utcnow()
                await session.flush()
                return row.id
            row = ConnectedRepository(
                repository_url=info["url"],
                owner=info["owner"],
                repo_name=info["name"],
                description=info.get("description"),
                default_branch=info.get("default_branch", "main"),
                is_private=bool(info.get("is_private", False)),
                stars=int(info.get("stars", 0)),
                forks=int(info.get("forks", 0)),
                language=info.get("language"),
                last_analyzed=datetime.utcnow(),
            )
            session.add(row)
            await session.flush()
            return row.id
    except Exception as e:
        logger.warning("Could not persist repository record: %s", e)
        return None


async def _record_analysis(
    repo_url: Optional[str],
    analysis_type: str,
    status: str,
    results: Dict[str, Any],
    error_message: Optional[str] = None,
) -> None:
    if not is_database_initialized() or not repo_url:
        return
    try:
        async with get_db_session() as session:
            res = await session.execute(
                select(ConnectedRepository).where(
                    (ConnectedRepository.repository_url == repo_url)
                    | (ConnectedRepository.repository_url == f"https://github.com/{repo_url.strip('/')}")
                )
            )
            repo = res.scalar_one_or_none()
            if repo is None:
                return
            entry = AnalysisHistory(
                repository_id=repo.id,
                analysis_type=analysis_type,
                status=status,
                results=results,
                error_message=error_message,
            )
            session.add(entry)
    except Exception as e:
        logger.warning("Could not persist analysis history: %s", e)


async def _check_mcp_health() -> Dict[str, Any]:
    settings = get_settings()
    host = "127.0.0.1" if settings.mcp_host == "localhost" else settings.mcp_host
    url = f"http://{host}:{settings.mcp_port}/health"
    try:
        async with httpx.AsyncClient(timeout=3.0) as client:
            resp = await client.get(url)
            resp.raise_for_status()
            data = resp.json()
            return {"reachable": True, "url": url, "details": data, "error": None}
    except Exception as e:
        return {"reachable": False, "url": url, "details": None, "error": str(e)}


# ---------- System / Status Endpoints ----------

@router.get("/status")
async def get_system_status():
    """Return live health of Backend, Database, GitHub auth, Ollama, and MCP server."""
    settings = get_settings()
    service = get_service()
    # These probes are independent. Run them concurrently so one slow external
    # service does not add its full timeout to every other check.
    db_ok, github_status, ollama_status, mcp_status = await asyncio.gather(
        check_database_health(),
        service.get_auth_status(),
        LLMClient.check_ollama_health(),
        _check_mcp_health(),
    )
    return {
        "status": "ok",
        "backend": {"reachable": True, "version": "1.0.0"},
        "database": {"connected": db_ok, "engine": "sqlite+aiosqlite"},
        "github": github_status,
        "ollama": ollama_status,
        "mcp_server": mcp_status,
        "config": settings.safe_public_summary(),
    }


@router.get("/config")
async def get_public_config():
    """Return non-secret application configuration."""
    return {"status": "success", "data": get_settings().safe_public_summary()}


@router.get("/bootstrap")
async def get_frontend_bootstrap():
    """Return session-safe configuration and recent repository history together."""
    history = await list_connected_history(4)
    return {
        "status": "success",
        "data": {
            "config": get_settings().safe_public_summary(),
            "recent_repositories": history.get("data", []),
        },
    }


# ---------- Repository Endpoints ----------

@router.post("/connect")
async def connect_repository(payload: ConnectRequest):
    """Validate and connect a GitHub repository, persisting metadata in SQLite."""
    service = get_service()
    result = await service.connect_repository(payload.repo_url, payload.github_token)
    if not result.get("success"):
        raise HTTPException(
            status_code=int(result.get("status_code", 400)),
            detail=result.get("error", "Failed to connect repository"),
        )
    repo_db_id = await _upsert_repository(result["repository_info"])
    return {
        "status": "success",
        "data": {
            "db_id": repo_db_id,
            "repository_info": result["repository_info"],
            "languages": result["languages"],
            "root_files": result["root_files"],
            "authenticated_request": result["authenticated_request"],
        },
    }


@router.post("/repository/overview")
async def repository_overview(payload: RepoOnlyRequest):
    """Return real GitHub dashboard data (info, languages, commits, counts, health)."""
    service = get_service()
    result = await service.get_repository_overview(payload.repo_url, payload.github_token)
    if not result.get("success"):
        raise HTTPException(
            status_code=int(result.get("status_code", 400)),
            detail=result.get("error", "Failed to fetch repository overview"),
        )
    await _upsert_repository(result["data"]["repository_info"])
    return {"status": "success", "data": result["data"]}


@router.get("/repository/files")
async def list_repository_files(
    repo_url: str = Query(...),
    path: str = Query(""),
    branch: Optional[str] = Query(None),
):
    """Browse files and directories inside a GitHub repository."""
    service = get_service()
    result = await service.list_files(repo_url, path=path, branch=branch)
    if not result.get("success"):
        raise HTTPException(
            status_code=int(result.get("status_code", 400)),
            detail=result.get("error", "Failed to list repository files"),
        )
    return {"status": "success", "data": result["data"]}


@router.get("/repository/tree")
async def list_repository_tree(
    repo_url: str = Query(...),
    branch: Optional[str] = Query(None),
    max_files: int = Query(400, ge=10, le=1000),
):
    """List repository file paths recursively using Git Trees API."""
    service = get_service()
    result = await service.list_tree(repo_url, branch=branch, max_files=max_files)
    if not result.get("success"):
        raise HTTPException(
            status_code=int(result.get("status_code", 400)),
            detail=result.get("error", "Failed to load repository tree"),
        )
    return {"status": "success", "data": result["data"]}


@router.get("/repository/file")
async def read_repository_file(
    repo_url: str = Query(...),
    file_path: str = Query(...),
    branch: Optional[str] = Query(None),
):
    """Read a real UTF-8 text file from a GitHub repository."""
    service = get_service()
    result = await service.read_file(repo_url, file_path=file_path, branch=branch)
    if not result.get("success"):
        raise HTTPException(
            status_code=int(result.get("status_code", 400)),
            detail=result.get("error", "Failed to read file"),
        )
    return {"status": "success", "data": result["data"]}


@router.get("/repository/issues")
async def get_repository_issues(
    repo_url: str = Query(...),
    state: str = Query("open"),
    limit: int = Query(30, ge=1, le=100),
):
    """List real GitHub issues (excluding PRs)."""
    service = get_service()
    result = await service.get_issues(repo_url, state=state, limit=limit)
    if not result.get("success"):
        raise HTTPException(
            status_code=int(result.get("status_code", 400)),
            detail=result.get("error", "Failed to fetch issues"),
        )
    return {"status": "success", "data": result["data"]}


@router.get("/repository/issues/{issue_number}")
async def get_issue_detail(issue_number: int, repo_url: str = Query(...)):
    """Fetch full details and comments for a specific GitHub issue."""
    service = get_service()
    result = await service.get_issue_details(repo_url, issue_number)
    if not result.get("success"):
        raise HTTPException(
            status_code=int(result.get("status_code", 400)),
            detail=result.get("error", "Failed to fetch issue details"),
        )
    return {"status": "success", "data": result["data"]}


@router.get("/repository/prs")
async def get_pull_requests(
    repo_url: str = Query(...),
    state: str = Query("open"),
    limit: int = Query(20, ge=1, le=50),
):
    """List real GitHub pull requests."""
    service = get_service()
    result = await service.get_pull_requests(repo_url, state=state, limit=limit)
    if not result.get("success"):
        raise HTTPException(
            status_code=int(result.get("status_code", 400)),
            detail=result.get("error", "Failed to fetch pull requests"),
        )
    return {"status": "success", "data": result["data"]}


@router.get("/repository/prs/{pr_number}")
async def get_pull_request_detail(pr_number: int, repo_url: str = Query(...)):
    """Fetch PR details and changed file diffs."""
    service = get_service()
    result = await service.get_pull_request_bundle(repo_url, pr_number)
    if not result.get("success"):
        raise HTTPException(
            status_code=int(result.get("status_code", 400)),
            detail=result.get("error", "Failed to fetch pull request details"),
        )
    return {"status": "success", "data": result["data"]}


@router.post("/repository/health")
async def get_repository_health(payload: RepoOnlyRequest):
    """Calculate and return transparent health metrics from real GitHub data."""
    service = get_service()
    result = await service.get_health_report(payload.repo_url, payload.github_token)
    if not result.get("success"):
        raise HTTPException(
            status_code=int(result.get("status_code", 400)),
            detail=result.get("error", "Failed to compute repository health"),
        )
    repo_id = await _upsert_repository(result["data"]["repository_info"])
    if repo_id and is_database_initialized():
        try:
            async with get_db_session() as session:
                session.add(
                    RepositoryReport(
                        repository_id=repo_id,
                        report_type="health",
                        data=result["data"]["health"],
                        is_latest=True,
                    )
                )
        except Exception as e:
            logger.warning("Could not save health report: %s", e)
    return {"status": "success", "data": result["data"]}


# ---------- History Endpoints ----------

@router.get("/repositories/history")
async def list_connected_history(limit: int = Query(10, ge=1, le=50)):
    """List recently connected repositories stored in SQLite."""
    if not is_database_initialized():
        return {"status": "success", "data": []}
    try:
        async with get_db_session() as session:
            result = await session.execute(
                select(ConnectedRepository)
                .order_by(desc(ConnectedRepository.updated_at))
                .limit(limit)
            )
            rows = result.scalars().all()
            return {
                "status": "success",
                "data": [
                    {
                        "id": r.id,
                        "url": r.repository_url,
                        "full_name": f"{r.owner}/{r.repo_name}",
                        "language": r.language,
                        "stars": r.stars,
                        "default_branch": r.default_branch,
                        "last_analyzed": r.last_analyzed.isoformat() if r.last_analyzed else None,
                    }
                    for r in rows
                ],
            }
    except Exception as e:
        logger.warning("Could not load repository history: %s", e)
        return {"status": "success", "data": []}


@router.get("/analysis/history")
async def list_analysis_history(limit: int = Query(20, ge=1, le=100)):
    """List recent AI analyses saved in SQLite."""
    if not is_database_initialized():
        return {"status": "success", "data": []}
    try:
        async with get_db_session() as session:
            result = await session.execute(
                select(AnalysisHistory)
                .order_by(desc(AnalysisHistory.timestamp))
                .limit(limit)
            )
            rows = result.scalars().all()
            return {
                "status": "success",
                "data": [
                    {
                        "id": r.id,
                        "repository_id": r.repository_id,
                        "analysis_type": r.analysis_type,
                        "status": r.status,
                        "timestamp": r.timestamp.isoformat() if r.timestamp else None,
                    }
                    for r in rows
                ],
            }
    except Exception as e:
        logger.warning("Could not load analysis history: %s", e)
        return {"status": "success", "data": []}


# ---------- LLM & AI Analysis Endpoints ----------

@router.post("/llm/test")
async def test_llm_connection(payload: LLMTestRequest):
    """Test live Ollama connectivity, installed models, and optional prompt probe."""
    settings = get_settings()
    base_url = (payload.base_url or settings.ollama_base_url).rstrip("/")
    model = (payload.model or settings.ollama_model).strip()
    health = await LLMClient.check_ollama_health(base_url=base_url, expected_model=model)
    probe_response = None
    probe_error = None

    if payload.send_probe and health.get("reachable") and health.get("model_available"):
        try:
            client = LLMClient(provider=payload.provider or "ollama", model=model, base_url=base_url)
            res = await client.generate_chat_completion(
                messages=[{"role": "user", "content": "Reply with exactly: RepoMind Ollama check OK."}],
                temperature=0.0,
                max_tokens=40,
            )
            probe_response = res.get("content", "").strip()
        except LLMClientError as e:
            probe_error = str(e)

    return {
        "status": "success" if health.get("reachable") and not probe_error else "warning",
        "data": {
            **health,
            "probe_response": probe_response,
            "probe_error": probe_error,
        },
    }


@router.post("/llm/chat")
async def chat_with_llm(payload: ChatRequestBody):
    """Send a real chat message to Ollama (with optional repository context)."""
    orchestrator = AIOrchestrator(
        provider=payload.provider or "ollama",
        model=payload.model,
        base_url=payload.base_url,
    )
    try:
        result = await orchestrator.chat_with_repo(
            message=payload.message,
            history=payload.history,
            repository_context=payload.repo_context,
            temperature=payload.temperature,
            max_tokens=payload.max_tokens,
        )

        # Persist chat turns in SQLite (best effort)
        session_id = payload.session_id
        if is_database_initialized():
            try:
                async with get_db_session() as db:
                    if session_id is None:
                        cs = ChatSession(
                            session_title=payload.message[:80],
                            context={"repo_url": payload.repo_url} if payload.repo_url else None,
                        )
                        db.add(cs)
                        await db.flush()
                        session_id = cs.id
                    db.add(ChatMessage(session_id=session_id, role="user", content=payload.message))
                    db.add(
                        ChatMessage(
                            session_id=session_id,
                            role="assistant",
                            content=result.get("content", ""),
                        )
                    )
            except Exception as db_err:
                logger.warning("Could not persist chat message: %s", db_err)

        return {
            "status": "success",
            "data": {
                "response": result.get("content", ""),
                "model": result.get("model"),
                "provider": result.get("provider"),
                "session_id": session_id,
            },
        }
    except LLMClientError as e:
        raise HTTPException(status_code=503, detail=str(e))
    except Exception as e:
        logger.error("Chat error: %s", e)
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/analyze/issue")
async def analyze_issue(payload: AnalyzeIssueRequest):
    """Fetch a real GitHub issue and analyze it using Ollama."""
    service = get_service()
    issue_res = await service.get_issue_details(payload.repo_url, payload.issue_number, payload.github_token)
    if not issue_res.get("success"):
        raise HTTPException(
            status_code=int(issue_res.get("status_code", 400)),
            detail=issue_res.get("error", "Failed to load issue"),
        )
    repo_res = await service.connect_repository(payload.repo_url, payload.github_token)
    repo_info = repo_res.get("repository_info") if repo_res.get("success") else {"full_name": payload.repo_url}

    orchestrator = AIOrchestrator(
        provider=payload.provider or "ollama",
        model=payload.model,
        base_url=payload.base_url,
    )
    try:
        llm_res = await orchestrator.analyze_issue(
            issue=issue_res["data"],
            repo_info=repo_info,
            temperature=payload.temperature,
            max_tokens=payload.max_tokens,
        )
        await _record_analysis(
            repo_url=repo_info.get("url") if isinstance(repo_info, dict) else payload.repo_url,
            analysis_type="issue",
            status="completed",
            results={"issue_number": payload.issue_number, "model": llm_res.get("model")},
        )
        return {
            "status": "success",
            "data": {
                "issue": issue_res["data"],
                "analysis": llm_res.get("content", ""),
                "model": llm_res.get("model"),
                "provider": llm_res.get("provider"),
            },
        }
    except LLMClientError as e:
        raise HTTPException(status_code=503, detail=str(e))


@router.post("/analyze/pr")
async def analyze_pull_request(payload: AnalyzePRRequest):
    """Fetch a real GitHub PR and its diffs, then analyze using Ollama."""
    service = get_service()
    bundle_res = await service.get_pull_request_bundle(payload.repo_url, payload.pr_number, payload.github_token)
    if not bundle_res.get("success"):
        raise HTTPException(
            status_code=int(bundle_res.get("status_code", 400)),
            detail=bundle_res.get("error", "Failed to load pull request"),
        )
    repo_res = await service.connect_repository(payload.repo_url, payload.github_token)
    repo_info = repo_res.get("repository_info") if repo_res.get("success") else {"full_name": payload.repo_url}

    orchestrator = AIOrchestrator(
        provider=payload.provider or "ollama",
        model=payload.model,
        base_url=payload.base_url,
    )
    try:
        llm_res = await orchestrator.analyze_pull_request(
            pr_details=bundle_res["data"]["details"],
            pr_files=bundle_res["data"]["files"],
            repo_info=repo_info,
            temperature=payload.temperature,
            max_tokens=payload.max_tokens,
        )
        await _record_analysis(
            repo_url=repo_info.get("url") if isinstance(repo_info, dict) else payload.repo_url,
            analysis_type="pull_request",
            status="completed",
            results={"pr_number": payload.pr_number, "model": llm_res.get("model")},
        )
        return {
            "status": "success",
            "data": {
                "pr": bundle_res["data"]["details"],
                "files": bundle_res["data"]["files"],
                "analysis": llm_res.get("content", ""),
                "model": llm_res.get("model"),
                "provider": llm_res.get("provider"),
            },
        }
    except LLMClientError as e:
        raise HTTPException(status_code=503, detail=str(e))


@router.post("/analyze/code")
async def analyze_code(payload: AnalyzeCodeRequest):
    """Analyze a real repository file (or user-provided code snippet) using static analysis + Ollama."""
    service = get_service()
    repo_info: Dict[str, Any] = {"full_name": "user-provided snippet"}

    if payload.custom_code is not None and payload.custom_code.strip():
        content = payload.custom_code
        source = "custom"
    elif payload.repo_url:
        file_res = await service.read_file(
            repo_url=payload.repo_url,
            file_path=payload.file_path,
            branch=payload.branch,
            github_token=payload.github_token,
        )
        if not file_res.get("success"):
            raise HTTPException(
                status_code=int(file_res.get("status_code", 400)),
                detail=file_res.get("error", "Failed to read repository file"),
            )
        content = file_res["data"]["content"]
        repo_info = {"full_name": payload.repo_url}
        source = "github"
    else:
        raise HTTPException(
            status_code=400,
            detail="Either connect a repository and choose a file, or explicitly supply custom code.",
        )

    static_metrics = service.static_analyze_code(payload.file_path, content)
    orchestrator = AIOrchestrator(
        provider=payload.provider or "ollama",
        model=payload.model,
        base_url=payload.base_url,
    )
    try:
        llm_res = await orchestrator.analyze_code(
            file_path=payload.file_path,
            content=content,
            static_metrics=static_metrics,
            repo_info=repo_info,
            temperature=payload.temperature,
            max_tokens=payload.max_tokens,
        )
        if source == "github":
            await _record_analysis(
                repo_url=payload.repo_url,
                analysis_type="code",
                status="completed",
                results={"file_path": payload.file_path, "model": llm_res.get("model")},
            )
        return {
            "status": "success",
            "data": {
                "file_path": payload.file_path,
                "source": source,
                "content": content,
                "static_metrics": static_metrics,
                "analysis": llm_res.get("content", ""),
                "model": llm_res.get("model"),
                "provider": llm_res.get("provider"),
            },
        }
    except LLMClientError as e:
        raise HTTPException(status_code=503, detail=str(e))
