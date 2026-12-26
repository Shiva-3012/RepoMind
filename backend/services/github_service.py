"""Backend Services - GitHub Service."""
import asyncio
import logging
from typing import Any, Dict, List, Optional

from backend.core.config import get_settings
from backend.services.health_service import calculate_repository_health
from mcp_server.github_client import (
    AuthenticationError,
    GitHubClient,
    GitHubClientError,
    RateLimitExceededError,
    RepositoryNotFoundError,
)
from mcp_server.tools.analysis_tools import analyze_source_metrics

logger = logging.getLogger(__name__)


class GitHubServiceError(Exception):
    """Raised when GitHub service operations fail."""


class GitHubService:
    """Async-friendly service wrapping real GitHubClient operations."""

    def __init__(self, token: Optional[str] = None) -> None:
        self.settings = get_settings()
        self.token = token

    def _make_client(self, github_token: Optional[str] = None) -> GitHubClient:
        effective_token = github_token if (github_token and github_token.strip()) else self.token
        return GitHubClient(token=effective_token)

    async def get_auth_status(self, github_token: Optional[str] = None) -> Dict[str, Any]:
        def _run() -> Dict[str, Any]:
            client = self._make_client(github_token)
            try:
                return client.get_auth_status()
            finally:
                client.close()

        return await asyncio.to_thread(_run)

    async def connect_repository(
        self,
        repo_url: str,
        github_token: Optional[str] = None,
    ) -> Dict[str, Any]:
        """Validate URL and fetch live repository metadata."""
        def _run() -> Dict[str, Any]:
            client = self._make_client(github_token)
            try:
                info = client.get_repository_info(repo_url)
                languages = client.get_repository_languages(repo_url)
                root_files = client.list_repository_files(repo_url, "", info.get("default_branch"))
                return {
                    "success": True,
                    "repository_info": info,
                    "languages": languages,
                    "root_files": root_files,
                    "authenticated_request": bool(client.token),
                }
            finally:
                client.close()

        try:
            if not repo_url or not repo_url.strip():
                return {"success": False, "error": "Repository URL is required.", "status_code": 400}
            return await asyncio.to_thread(_run)
        except ValueError as e:
            return {"success": False, "error": str(e), "status_code": 400}
        except AuthenticationError as e:
            return {"success": False, "error": str(e), "status_code": 401}
        except RepositoryNotFoundError as e:
            return {"success": False, "error": str(e), "status_code": 404}
        except RateLimitExceededError as e:
            return {"success": False, "error": str(e), "status_code": 429}
        except GitHubClientError as e:
            return {"success": False, "error": str(e), "status_code": 502}
        except Exception as e:
            logger.error("Unexpected error connecting repository: %s", e)
            return {"success": False, "error": f"Failed to connect to repository: {e}", "status_code": 500}

    async def get_repository_overview(
        self,
        repo_url: str,
        github_token: Optional[str] = None,
    ) -> Dict[str, Any]:
        """Fetch real dashboard overview metrics from GitHub."""
        def _run() -> Dict[str, Any]:
            client = self._make_client(github_token)
            try:
                info = client.get_repository_info(repo_url)
                branch = info.get("default_branch")
                languages = client.get_repository_languages(repo_url)
                commits = client.list_repository_commits(repo_url, branch=branch, limit=50)
                root_files = client.list_repository_files(repo_url, "", branch=branch)
                counts = client.get_counts_via_search(repo_url)
                readme = client.get_readme_excerpt(repo_url)
                contributors_count = client.get_contributors_count(repo_url, max_sample=100)
                health = calculate_repository_health(
                    repo_info=info,
                    commits=commits,
                    counts=counts,
                    root_files=root_files,
                    readme_info=readme,
                    contributors_count=contributors_count,
                )
                return {
                    "success": True,
                    "data": {
                        "repository_info": info,
                        "languages": languages,
                        "recent_commits": commits,
                        "root_files": root_files,
                        "counts": counts,
                        "readme": {
                            "exists": readme.get("exists"),
                            "name": readme.get("name"),
                            "size": readme.get("size"),
                            "excerpt": readme.get("excerpt"),
                        },
                        "contributors_count": contributors_count,
                        "health": health,
                    },
                }
            finally:
                client.close()

        try:
            return await asyncio.to_thread(_run)
        except ValueError as e:
            return {"success": False, "error": str(e), "status_code": 400}
        except AuthenticationError as e:
            return {"success": False, "error": str(e), "status_code": 401}
        except RepositoryNotFoundError as e:
            return {"success": False, "error": str(e), "status_code": 404}
        except RateLimitExceededError as e:
            return {"success": False, "error": str(e), "status_code": 429}
        except GitHubClientError as e:
            return {"success": False, "error": str(e), "status_code": 502}
        except Exception as e:
            logger.error("Error fetching repository overview: %s", e)
            return {"success": False, "error": str(e), "status_code": 500}

    async def list_files(
        self,
        repo_url: str,
        path: str = "",
        branch: Optional[str] = None,
        github_token: Optional[str] = None,
    ) -> Dict[str, Any]:
        def _run() -> List[Dict[str, Any]]:
            client = self._make_client(github_token)
            try:
                return client.list_repository_files(repo_url, path=path, branch=branch)
            finally:
                client.close()

        try:
            files = await asyncio.to_thread(_run)
            return {"success": True, "data": files}
        except (ValueError, RepositoryNotFoundError, AuthenticationError, RateLimitExceededError, GitHubClientError) as e:
            code = 404 if isinstance(e, RepositoryNotFoundError) else (401 if isinstance(e, AuthenticationError) else (429 if isinstance(e, RateLimitExceededError) else 400))
            return {"success": False, "error": str(e), "status_code": code}
        except Exception as e:
            return {"success": False, "error": str(e), "status_code": 500}

    async def list_tree(
        self,
        repo_url: str,
        branch: Optional[str] = None,
        max_files: int = 400,
        github_token: Optional[str] = None,
    ) -> Dict[str, Any]:
        def _run() -> List[Dict[str, Any]]:
            client = self._make_client(github_token)
            try:
                return client.list_repository_tree(repo_url, branch=branch, max_files=max_files)
            finally:
                client.close()

        try:
            files = await asyncio.to_thread(_run)
            return {"success": True, "data": files}
        except (ValueError, RepositoryNotFoundError, AuthenticationError, RateLimitExceededError, GitHubClientError) as e:
            code = 404 if isinstance(e, RepositoryNotFoundError) else (401 if isinstance(e, AuthenticationError) else (429 if isinstance(e, RateLimitExceededError) else 400))
            return {"success": False, "error": str(e), "status_code": code}
        except Exception as e:
            return {"success": False, "error": str(e), "status_code": 500}

    async def read_file(
        self,
        repo_url: str,
        file_path: str,
        branch: Optional[str] = None,
        github_token: Optional[str] = None,
    ) -> Dict[str, Any]:
        def _run() -> Dict[str, Any]:
            client = self._make_client(github_token)
            try:
                return client.read_repository_file(repo_url, file_path=file_path, branch=branch)
            finally:
                client.close()

        try:
            data = await asyncio.to_thread(_run)
            return {"success": True, "data": data}
        except (ValueError, RepositoryNotFoundError, AuthenticationError, RateLimitExceededError, GitHubClientError) as e:
            code = 404 if isinstance(e, RepositoryNotFoundError) else (401 if isinstance(e, AuthenticationError) else (429 if isinstance(e, RateLimitExceededError) else 400))
            return {"success": False, "error": str(e), "status_code": code}
        except Exception as e:
            return {"success": False, "error": str(e), "status_code": 500}

    async def get_issues(
        self,
        repo_url: str,
        state: str = "open",
        limit: int = 30,
        github_token: Optional[str] = None,
    ) -> Dict[str, Any]:
        def _run() -> List[Dict[str, Any]]:
            client = self._make_client(github_token)
            try:
                return client.list_repository_issues(repo_url, state=state, limit=limit)
            finally:
                client.close()

        try:
            return {"success": True, "data": await asyncio.to_thread(_run)}
        except (ValueError, RepositoryNotFoundError, AuthenticationError, RateLimitExceededError, GitHubClientError) as e:
            code = 404 if isinstance(e, RepositoryNotFoundError) else (401 if isinstance(e, AuthenticationError) else (429 if isinstance(e, RateLimitExceededError) else 400))
            return {"success": False, "error": str(e), "status_code": code}
        except Exception as e:
            return {"success": False, "error": str(e), "status_code": 500}

    async def get_issue_details(
        self,
        repo_url: str,
        issue_number: int,
        github_token: Optional[str] = None,
    ) -> Dict[str, Any]:
        def _run() -> Dict[str, Any]:
            client = self._make_client(github_token)
            try:
                return client.get_issue_details(repo_url, issue_number)
            finally:
                client.close()

        try:
            return {"success": True, "data": await asyncio.to_thread(_run)}
        except (ValueError, RepositoryNotFoundError, AuthenticationError, RateLimitExceededError, GitHubClientError) as e:
            code = 404 if isinstance(e, RepositoryNotFoundError) else (401 if isinstance(e, AuthenticationError) else (429 if isinstance(e, RateLimitExceededError) else 400))
            return {"success": False, "error": str(e), "status_code": code}
        except Exception as e:
            return {"success": False, "error": str(e), "status_code": 500}

    async def get_pull_requests(
        self,
        repo_url: str,
        state: str = "open",
        limit: int = 20,
        github_token: Optional[str] = None,
    ) -> Dict[str, Any]:
        def _run() -> List[Dict[str, Any]]:
            client = self._make_client(github_token)
            try:
                return client.list_pull_requests(repo_url, state=state, limit=limit)
            finally:
                client.close()

        try:
            return {"success": True, "data": await asyncio.to_thread(_run)}
        except (ValueError, RepositoryNotFoundError, AuthenticationError, RateLimitExceededError, GitHubClientError) as e:
            code = 404 if isinstance(e, RepositoryNotFoundError) else (401 if isinstance(e, AuthenticationError) else (429 if isinstance(e, RateLimitExceededError) else 400))
            return {"success": False, "error": str(e), "status_code": code}
        except Exception as e:
            return {"success": False, "error": str(e), "status_code": 500}

    async def get_pull_request_bundle(
        self,
        repo_url: str,
        pr_number: int,
        github_token: Optional[str] = None,
    ) -> Dict[str, Any]:
        """Fetch PR details and changed files together."""
        def _run() -> Dict[str, Any]:
            client = self._make_client(github_token)
            try:
                details = client.get_pull_request_details(repo_url, pr_number)
                files = client.get_pull_request_files(repo_url, pr_number, limit=30)
                return {"details": details, "files": files}
            finally:
                client.close()

        try:
            return {"success": True, "data": await asyncio.to_thread(_run)}
        except (ValueError, RepositoryNotFoundError, AuthenticationError, RateLimitExceededError, GitHubClientError) as e:
            code = 404 if isinstance(e, RepositoryNotFoundError) else (401 if isinstance(e, AuthenticationError) else (429 if isinstance(e, RateLimitExceededError) else 400))
            return {"success": False, "error": str(e), "status_code": code}
        except Exception as e:
            return {"success": False, "error": str(e), "status_code": 500}

    async def get_health_report(
        self,
        repo_url: str,
        github_token: Optional[str] = None,
    ) -> Dict[str, Any]:
        overview = await self.get_repository_overview(repo_url, github_token)
        if not overview.get("success"):
            return overview
        return {
            "success": True,
            "data": {
                "repository_info": overview["data"]["repository_info"],
                "health": overview["data"]["health"],
                "languages": overview["data"]["languages"],
                "counts": overview["data"]["counts"],
            },
        }

    def static_analyze_code(self, file_path: str, content: str) -> Dict[str, Any]:
        """Compute static AST/heuristic metrics for code."""
        return analyze_source_metrics(file_path, content)
