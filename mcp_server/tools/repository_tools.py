"""MCP Server - Repository Tools."""
import logging
from typing import Any, Dict, Optional

from ..github_client import (
    AuthenticationError,
    GitHubClient,
    GitHubClientError,
    RepositoryNotFoundError,
)

logger = logging.getLogger(__name__)


def register_repository_tools(mcp) -> Dict[str, Any]:
    """Register repository browsing and metadata tools on an MCPServer instance."""

    @mcp.tool()
    def get_repository_info(repository_url: str) -> Dict[str, Any]:
        """Get real repository metadata, statistics, default branch, license, and topics."""
        try:
            client = GitHubClient()
            return {"success": True, "data": client.get_repository_info(repository_url)}
        except (RepositoryNotFoundError, AuthenticationError, GitHubClientError, ValueError) as e:
            return {"success": False, "error": str(e)}
        except Exception as e:
            logger.error("Error in get_repository_info: %s", e)
            return {"success": False, "error": f"Failed to get repository info: {e}"}

    @mcp.tool()
    def list_repository_files(
        repository_url: str,
        path: str = "",
        branch: Optional[str] = None,
    ) -> Dict[str, Any]:
        """List files and directories at a given path in a GitHub repository."""
        try:
            client = GitHubClient()
            return {
                "success": True,
                "data": client.list_repository_files(repository_url, path, branch),
            }
        except (RepositoryNotFoundError, AuthenticationError, GitHubClientError, ValueError) as e:
            return {"success": False, "error": str(e)}
        except Exception as e:
            logger.error("Error in list_repository_files: %s", e)
            return {"success": False, "error": f"Failed to list files: {e}"}

    @mcp.tool()
    def read_repository_file(
        repository_url: str,
        file_path: str,
        branch: Optional[str] = None,
    ) -> Dict[str, Any]:
        """Read UTF-8 text content of a file in a GitHub repository."""
        try:
            client = GitHubClient()
            return {
                "success": True,
                "data": client.read_repository_file(repository_url, file_path, branch),
            }
        except (RepositoryNotFoundError, AuthenticationError, GitHubClientError, ValueError) as e:
            return {"success": False, "error": str(e)}
        except Exception as e:
            logger.error("Error in read_repository_file: %s", e)
            return {"success": False, "error": f"Failed to read file: {e}"}

    @mcp.tool()
    def get_repository_languages(repository_url: str) -> Dict[str, Any]:
        """Get programming languages (byte counts) used in a GitHub repository."""
        try:
            client = GitHubClient()
            return {"success": True, "data": client.get_repository_languages(repository_url)}
        except (RepositoryNotFoundError, AuthenticationError, GitHubClientError, ValueError) as e:
            return {"success": False, "error": str(e)}
        except Exception as e:
            logger.error("Error in get_repository_languages: %s", e)
            return {"success": False, "error": f"Failed to get languages: {e}"}

    @mcp.tool()
    def list_repository_commits(
        repository_url: str,
        branch: Optional[str] = None,
        limit: int = 30,
    ) -> Dict[str, Any]:
        """List recent commits in a GitHub repository."""
        try:
            client = GitHubClient()
            return {
                "success": True,
                "data": client.list_repository_commits(repository_url, branch, limit),
            }
        except (RepositoryNotFoundError, AuthenticationError, GitHubClientError, ValueError) as e:
            return {"success": False, "error": str(e)}
        except Exception as e:
            logger.error("Error in list_repository_commits: %s", e)
            return {"success": False, "error": f"Failed to list commits: {e}"}

    return {
        "get_repository_info": get_repository_info,
        "list_repository_files": list_repository_files,
        "read_repository_file": read_repository_file,
        "get_repository_languages": get_repository_languages,
        "list_repository_commits": list_repository_commits,
    }
