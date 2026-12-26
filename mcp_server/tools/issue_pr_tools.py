"""MCP Server - Issue and Pull Request Tools."""
import logging
from typing import Any, Dict

from ..github_client import (
    AuthenticationError,
    GitHubClient,
    GitHubClientError,
    RepositoryNotFoundError,
)

logger = logging.getLogger(__name__)


def register_issue_pr_tools(mcp) -> Dict[str, Any]:
    """Register issue and pull request tools on an MCPServer instance."""

    @mcp.tool()
    def list_repository_issues(
        repository_url: str,
        state: str = "open",
        limit: int = 30,
    ) -> Dict[str, Any]:
        """List real GitHub issues (excluding pull requests) for a repository."""
        try:
            client = GitHubClient()
            return {
                "success": True,
                "data": client.list_repository_issues(repository_url, state, int(limit)),
            }
        except (RepositoryNotFoundError, AuthenticationError, GitHubClientError, ValueError) as e:
            return {"success": False, "error": str(e)}
        except Exception as e:
            logger.error("Error in list_repository_issues: %s", e)
            return {"success": False, "error": f"Failed to list issues: {e}"}

    @mcp.tool()
    def get_issue_details(repository_url: str, issue_number: int) -> Dict[str, Any]:
        """Get full details and recent comments for a GitHub issue."""
        try:
            client = GitHubClient()
            return {
                "success": True,
                "data": client.get_issue_details(repository_url, int(issue_number)),
            }
        except (RepositoryNotFoundError, AuthenticationError, GitHubClientError, ValueError) as e:
            return {"success": False, "error": str(e)}
        except Exception as e:
            logger.error("Error in get_issue_details: %s", e)
            return {"success": False, "error": f"Failed to get issue details: {e}"}

    @mcp.tool()
    def list_pull_requests(
        repository_url: str,
        state: str = "open",
        limit: int = 30,
    ) -> Dict[str, Any]:
        """List pull requests for a repository (open, closed, merged, or all)."""
        try:
            client = GitHubClient()
            return {
                "success": True,
                "data": client.list_pull_requests(repository_url, state, int(limit)),
            }
        except (RepositoryNotFoundError, AuthenticationError, GitHubClientError, ValueError) as e:
            return {"success": False, "error": str(e)}
        except Exception as e:
            logger.error("Error in list_pull_requests: %s", e)
            return {"success": False, "error": f"Failed to list pull requests: {e}"}

    @mcp.tool()
    def get_pull_request_details(repository_url: str, pr_number: int) -> Dict[str, Any]:
        """Get detailed metadata and diff statistics for a pull request."""
        try:
            client = GitHubClient()
            return {
                "success": True,
                "data": client.get_pull_request_details(repository_url, int(pr_number)),
            }
        except (RepositoryNotFoundError, AuthenticationError, GitHubClientError, ValueError) as e:
            return {"success": False, "error": str(e)}
        except Exception as e:
            logger.error("Error in get_pull_request_details: %s", e)
            return {"success": False, "error": f"Failed to get PR details: {e}"}

    @mcp.tool()
    def get_pull_request_files(repository_url: str, pr_number: int) -> Dict[str, Any]:
        """Get changed files and diff patches for a pull request."""
        try:
            client = GitHubClient()
            return {
                "success": True,
                "data": client.get_pull_request_files(repository_url, int(pr_number)),
            }
        except (RepositoryNotFoundError, AuthenticationError, GitHubClientError, ValueError) as e:
            return {"success": False, "error": str(e)}
        except Exception as e:
            logger.error("Error in get_pull_request_files: %s", e)
            return {"success": False, "error": f"Failed to get PR files: {e}"}

    return {
        "list_repository_issues": list_repository_issues,
        "get_issue_details": get_issue_details,
        "list_pull_requests": list_pull_requests,
        "get_pull_request_details": get_pull_request_details,
        "get_pull_request_files": get_pull_request_files,
    }
