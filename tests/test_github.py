"""Unit tests for GitHubClient URL parsing, error handling, and API mapping."""
import base64
from datetime import datetime, timezone
from unittest.mock import MagicMock, patch

import pytest
from github import GithubException, UnknownObjectException
from github.GithubException import BadCredentialsException, RateLimitExceededException

from mcp_server.github_client import (
    AuthenticationError,
    GitHubClient,
    RateLimitExceededError,
    RepositoryNotFoundError,
)


class TestGitHubClient:
    def test_parse_repo_url_formats(self):
        with patch("mcp_server.github_client.Github"):
            client = GitHubClient(token="ghp_test")
            assert client.parse_repo_url("owner/repo") == ("owner", "repo")
            assert client.parse_repo_url("owner/repo.git") == ("owner", "repo")
            assert client.parse_repo_url("https://github.com/owner/repo") == ("owner", "repo")
            assert client.parse_repo_url("https://github.com/owner/repo.git") == ("owner", "repo")
            assert client.parse_repo_url("https://github.com/owner/repo/tree/main/src") == ("owner", "repo")
            assert client.parse_repo_url("git@github.com:owner/repo.git") == ("owner", "repo")

    def test_parse_repo_url_invalid(self):
        with patch("mcp_server.github_client.Github"):
            client = GitHubClient(token="ghp_test")
            for bad in ["", "invalid", "https://gitlab.com/a/b", "onlyonepart"]:
                with pytest.raises(ValueError):
                    client.parse_repo_url(bad)

    def test_validate_token_success(self):
        with patch("mcp_server.github_client.Github") as mock_gh:
            mock_gh.return_value.get_user.return_value.login = "testuser"
            client = GitHubClient(token="ghp_test_token")
            assert client.validate_token() is True

    def test_validate_token_invalid(self):
        with patch("mcp_server.github_client.Github") as mock_gh:
            mock_gh.return_value.get_user.side_effect = BadCredentialsException(401, {"message": "Bad credentials"})
            client = GitHubClient(token="invalid_token")
            with pytest.raises(AuthenticationError):
                client.validate_token()

    def test_validate_token_rate_limit(self):
        with patch("mcp_server.github_client.Github") as mock_gh:
            mock_gh.return_value.get_user.side_effect = RateLimitExceededException(403, {"message": "Rate limit"})
            client = GitHubClient(token="ghp_test_token")
            with pytest.raises(RateLimitExceededError):
                client.validate_token()

    def test_auth_status_does_not_mark_failed_user_lookup_authenticated(self):
        class UserWithUnavailableLogin:
            @property
            def login(self):
                raise ConnectionError("proxy unavailable")

        with patch("mcp_server.github_client.Github") as mock_gh:
            mock_gh.return_value.get_rate_limit.side_effect = ConnectionError("proxy unavailable")
            mock_gh.return_value.get_user.return_value = UserWithUnavailableLogin()
            client = GitHubClient(token="ghp_test_token")

            status = client.get_auth_status()

        assert status["token_configured"] is True
        assert status["authenticated"] is False
        assert status["username"] is None
        assert "proxy unavailable" in status["error"]

    def test_get_repository_info_success(self):
        with patch("mcp_server.github_client.Github") as mock_gh:
            mock_repo = MagicMock()
            mock_repo.id = 123456
            mock_repo.name = "test-repo"
            mock_repo.full_name = "owner/test-repo"
            mock_repo.owner.login = "owner"
            mock_repo.description = "Test repository"
            mock_repo.private = False
            mock_repo.archived = False
            mock_repo.stargazers_count = 10
            mock_repo.forks_count = 2
            mock_repo.watchers_count = 10
            mock_repo.open_issues_count = 3
            mock_repo.size = 500
            mock_repo.language = "Python"
            mock_repo.license.spdx_id = "MIT"
            mock_repo.has_issues = True
            mock_repo.has_wiki = False
            mock_repo.default_branch = "main"
            mock_repo.html_url = "https://github.com/owner/test-repo"
            mock_repo.get_topics.return_value = ["python", "ai"]
            now = datetime(2025, 1, 1, tzinfo=timezone.utc)
            mock_repo.created_at = now
            mock_repo.updated_at = now
            mock_repo.pushed_at = now
            mock_gh.return_value.get_repo.return_value = mock_repo

            client = GitHubClient(token="ghp_test_token")
            info = client.get_repository_info("owner/test-repo")

            assert info["name"] == "test-repo"
            assert info["full_name"] == "owner/test-repo"
            assert info["stars"] == 10
            assert info["license"] == "MIT"

    def test_get_repository_info_not_found(self):
        with patch("mcp_server.github_client.Github") as mock_gh:
            mock_gh.return_value.get_repo.side_effect = UnknownObjectException(404, {"message": "Not Found"})
            client = GitHubClient(token="ghp_test_token")
            with pytest.raises(RepositoryNotFoundError):
                client.get_repository_info("nonexistent/repo")

    def test_list_repository_files_sorted_dirs_first(self):
        with patch("mcp_server.github_client.Github") as mock_gh:
            mock_repo = MagicMock()
            mock_file = MagicMock(name="main.py", path="main.py", type="file", size=120, sha="a1", html_url="u1")
            mock_file.name = "main.py"
            mock_dir = MagicMock(name="src", path="src", type="dir", size=0, sha="d1", html_url="u2")
            mock_dir.name = "src"
            mock_repo.get_contents.return_value = [mock_file, mock_dir]
            mock_gh.return_value.get_repo.return_value = mock_repo

            client = GitHubClient(token="ghp_test_token")
            items = client.list_repository_files("owner/test-repo")
            assert len(items) == 2
            assert items[0]["type"] == "dir"
            assert items[1]["name"] == "main.py"

    def test_read_repository_file_success(self):
        with patch("mcp_server.github_client.Github") as mock_gh:
            mock_repo = MagicMock()
            mock_file = MagicMock()
            mock_file.name = "main.py"
            mock_file.path = "main.py"
            mock_file.size = 14
            mock_file.sha = "def456"
            mock_file.html_url = "https://github.com/owner/repo/blob/main/main.py"
            mock_file.content = base64.b64encode(b"print('hello')").decode()
            mock_file.encoding = "base64"
            mock_repo.get_contents.return_value = mock_file
            mock_gh.return_value.get_repo.return_value = mock_repo

            client = GitHubClient(token="ghp_test_token")
            res = client.read_repository_file("owner/test-repo", "main.py")
            assert res["content"] == "print('hello')"
            assert res["line_count"] == 1

    def test_list_issues_skips_prs(self):
        with patch("mcp_server.github_client.Github") as mock_gh:
            mock_repo = MagicMock()
            pr_item = MagicMock(pull_request=MagicMock())
            real_issue = MagicMock()
            real_issue.pull_request = None
            real_issue.number = 7
            real_issue.title = "Real bug"
            real_issue.body = "Crash on startup"
            real_issue.state = "open"
            real_issue.user.login = "alice"
            real_issue.assignee = None
            lbl = MagicMock()
            lbl.name = "bug"
            real_issue.labels = [lbl]
            real_issue.comments = 2
            real_issue.created_at = datetime(2025, 1, 2, tzinfo=timezone.utc)
            real_issue.updated_at = datetime(2025, 1, 3, tzinfo=timezone.utc)
            real_issue.html_url = "https://github.com/owner/repo/issues/7"

            mock_repo.get_issues.return_value = [pr_item, real_issue]
            mock_gh.return_value.get_repo.return_value = mock_repo

            client = GitHubClient(token="ghp_test_token")
            issues = client.list_repository_issues("owner/test-repo", state="open", limit=10)
            assert len(issues) == 1
            assert issues[0]["number"] == 7
            assert issues[0]["labels"] == ["bug"]
