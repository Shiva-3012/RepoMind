"""MCP Server - GitHub API Client."""
import base64
import logging
import re
from typing import Any, Dict, List, Optional, Tuple

from github import Auth, Github, GithubException, UnknownObjectException
from github.GithubException import BadCredentialsException, RateLimitExceededException

from backend.core.config import get_settings

logger = logging.getLogger(__name__)


class GitHubClientError(Exception):
    """Raised when GitHub API calls fail."""


class RateLimitExceededError(GitHubClientError):
    """Raised when GitHub API rate limits are exceeded."""


class RepositoryNotFoundError(GitHubClientError):
    """Raised when repository or resource is not found."""


class AuthenticationError(GitHubClientError):
    """Raised when authentication fails."""


class GitHubClient:
    """GitHub API client with robust URL parsing, error handling, and real metrics."""

    def __init__(self, token: Optional[str] = None):
        self.settings = get_settings()
        raw_token = token if token is not None else self.settings.github_token
        if raw_token and raw_token.strip().startswith("your_"):
            raw_token = None
        self.token = raw_token.strip() if raw_token and raw_token.strip() else None
        self._gh: Optional[Github] = None
        self._init_client()

    def _init_client(self) -> None:
        """Initialize PyGithub client with optional token authentication."""
        try:
            if self.token:
                self._gh = Github(auth=Auth.Token(self.token), timeout=20, retry=2)
            else:
                self._gh = Github(timeout=20, retry=2)
        except Exception as e:
            logger.error("Failed to initialize GitHub client: %s", e)
            raise AuthenticationError(f"Failed to initialize GitHub client: {e}") from e

    def close(self) -> None:
        """Close underlying HTTP session."""
        if self._gh is not None:
            try:
                self._gh.close()
            except Exception:
                pass

    def validate_token(self) -> bool:
        """Validate whether the configured token is valid with GitHub."""
        if not self.token:
            return False
        try:
            user = self._gh.get_user()
            _ = user.login
            return True
        except BadCredentialsException as e:
            raise AuthenticationError("Invalid or expired GitHub token") from e
        except RateLimitExceededException as e:
            raise RateLimitExceededError("GitHub API rate limit exceeded") from e
        except GithubException as e:
            self._handle_github_exception(e)
            return False

    def get_auth_status(self) -> Dict[str, Any]:
        """Return safe authentication status without exposing any secret."""
        result: Dict[str, Any] = {
            "token_configured": bool(self.token),
            "authenticated": False,
            "username": None,
            "scopes_note": None,
            "rate_limit_remaining": None,
            "rate_limit_total": None,
            "error": None,
        }
        if not self.token:
            result["scopes_note"] = "No token configured; public repositories only (60 req/hr limit)."
            return result

        try:
            user = self._gh.get_user()
            username = user.login
            result["username"] = username
            result["authenticated"] = True
            result["scopes_note"] = "Authenticated via configured GitHub token."
        except BadCredentialsException:
            result["error"] = "Configured GitHub token is invalid or expired (401)."
        except RateLimitExceededException:
            result["error"] = "GitHub API rate limit exceeded."
        except GithubException as e:
            result["error"] = f"GitHub API error ({e.status})."
        except Exception as e:
            result["error"] = f"Network or client error: {e}"
            return result

        try:
            rate = self._gh.get_rate_limit()
            core = getattr(rate, "resources", None)
            if core and hasattr(core, "core"):
                result["rate_limit_remaining"] = core.core.remaining
                result["rate_limit_total"] = core.core.limit
            elif hasattr(rate, "core"):
                result["rate_limit_remaining"] = rate.core.remaining
                result["rate_limit_total"] = rate.core.limit
        except Exception:
            # Authentication is already confirmed; quota is an optional detail.
            pass
        return result

    def parse_repo_url(self, repo_url: str) -> Tuple[str, str]:
        """Parse GitHub repository URL, SSH URL, or owner/repo into (owner, repo)."""
        if not repo_url or not isinstance(repo_url, str):
            raise ValueError("Repository URL cannot be empty")

        clean = repo_url.strip().rstrip("/")

        # SSH format: git@github.com:owner/repo.git
        ssh_match = re.match(r"^git@github\.com:([^/\s]+)/([^/\s]+?)(?:\.git)?$", clean)
        if ssh_match:
            return ssh_match.group(1), ssh_match.group(2)

        # Full HTTP(S) URL: https://github.com/owner/repo[.git][/...]
        if "github.com" in clean:
            match = re.search(r"github\.com[:/]([^/\s?#]+)/([^/\s?#]+)", clean)
            if match:
                owner = match.group(1).strip()
                repo = match.group(2).strip()
                if repo.endswith(".git"):
                    repo = repo[:-4]
                if owner and repo:
                    return owner, repo
            raise ValueError(f"Invalid GitHub repository URL: {repo_url}")

        # Simple owner/repo format
        if "/" in clean and not clean.startswith(("http://", "https://")):
            parts = [p for p in clean.split("/") if p]
            if len(parts) == 2:
                owner, repo = parts[0].strip(), parts[1].strip()
                if repo.endswith(".git"):
                    repo = repo[:-4]
                if re.match(r"^[A-Za-z0-9_.-]+$", owner) and re.match(r"^[A-Za-z0-9_.-]+$", repo):
                    return owner, repo

        raise ValueError(
            f"Invalid repository format: '{repo_url}'. Use 'owner/repo' or 'https://github.com/owner/repo'."
        )

    def _get_repo(self, repo_url: str):
        owner, repo_name = self.parse_repo_url(repo_url)
        try:
            return self._gh.get_repo(f"{owner}/{repo_name}")
        except UnknownObjectException as e:
            msg = (
                f"Repository '{owner}/{repo_name}' not found or private without valid token access."
            )
            raise RepositoryNotFoundError(msg) from e
        except BadCredentialsException as e:
            raise AuthenticationError("Invalid or expired GitHub token.") from e
        except RateLimitExceededException as e:
            raise RateLimitExceededError("GitHub API rate limit exceeded.") from e
        except GithubException as e:
            self._handle_github_exception(e)

    def get_repository_info(self, repo_url: str) -> Dict[str, Any]:
        """Retrieve real repository metadata from GitHub."""
        repo = self._get_repo(repo_url)
        try:
            license_name = None
            try:
                if repo.license and repo.license.spdx_id:
                    license_name = repo.license.spdx_id
            except Exception:
                license_name = None

            topics: List[str] = []
            try:
                topics = repo.get_topics()
            except Exception:
                topics = []

            return {
                "id": repo.id,
                "name": repo.name,
                "full_name": repo.full_name,
                "owner": repo.owner.login if repo.owner else "unknown",
                "description": repo.description,
                "url": repo.html_url,
                "default_branch": repo.default_branch,
                "is_private": bool(repo.private),
                "is_archived": bool(getattr(repo, "archived", False)),
                "stars": int(repo.stargazers_count or 0),
                "forks": int(repo.forks_count or 0),
                "watchers": int(getattr(repo, "watchers_count", 0) or 0),
                "open_issues_and_prs": int(getattr(repo, "open_issues_count", 0) or 0),
                "size_kb": int(getattr(repo, "size", 0) or 0),
                "language": repo.language,
                "license": license_name,
                "has_issues": bool(getattr(repo, "has_issues", True)),
                "has_wiki": bool(getattr(repo, "has_wiki", False)),
                "topics": topics,
                "created_at": repo.created_at.isoformat() if repo.created_at else None,
                "updated_at": repo.updated_at.isoformat() if repo.updated_at else None,
                "pushed_at": repo.pushed_at.isoformat() if getattr(repo, "pushed_at", None) else None,
            }
        except GithubException as e:
            self._handle_github_exception(e)
            raise GitHubClientError(str(e)) from e

    def list_repository_files(
        self,
        repo_url: str,
        path: str = "",
        branch: Optional[str] = None,
    ) -> List[Dict[str, Any]]:
        """List files and folders inside a repository directory (folders first)."""
        repo = self._get_repo(repo_url)
        clean_path = (path or "").strip().strip("/")
        try:
            ref = branch or repo.default_branch
            contents = repo.get_contents(clean_path, ref=ref)
            if not isinstance(contents, list):
                contents = [contents]

            results = []
            for item in contents:
                results.append(
                    {
                        "name": item.name,
                        "path": item.path,
                        "type": item.type,
                        "size": int(item.size) if item.type == "file" and item.size is not None else 0,
                        "sha": item.sha,
                        "url": item.html_url,
                    }
                )
            results.sort(key=lambda x: (0 if x["type"] == "dir" else 1, x["name"].lower()))
            return results
        except UnknownObjectException as e:
            raise RepositoryNotFoundError(f"Path '{clean_path or '/'}' not found in repository.") from e
        except GithubException as e:
            self._handle_github_exception(e)
            raise GitHubClientError(str(e)) from e

    def list_repository_tree(
        self,
        repo_url: str,
        branch: Optional[str] = None,
        max_files: int = 400,
    ) -> List[Dict[str, Any]]:
        """Fetch flat list of repository source files using Git Trees API (1 API call)."""
        repo = self._get_repo(repo_url)
        try:
            ref = branch or repo.default_branch
            tree = repo.get_git_tree(sha=ref, recursive=True)
            files: List[Dict[str, Any]] = []
            for entry in tree.tree:
                if entry.type == "blob":
                    files.append(
                        {
                            "path": entry.path,
                            "name": entry.path.split("/")[-1],
                            "type": "file",
                            "size": int(entry.size or 0),
                            "sha": entry.sha,
                        }
                    )
                    if len(files) >= max_files:
                        break
            files.sort(key=lambda x: x["path"].lower())
            return files
        except GithubException as e:
            self._handle_github_exception(e)
            raise GitHubClientError(str(e)) from e

    def read_repository_file(
        self,
        repo_url: str,
        file_path: str,
        branch: Optional[str] = None,
    ) -> Dict[str, Any]:
        """Read a UTF-8 text file's content from GitHub."""
        repo = self._get_repo(repo_url)
        clean_path = (file_path or "").strip().strip("/")
        if not clean_path:
            raise ValueError("file_path is required")
        try:
            ref = branch or repo.default_branch
            content_file = repo.get_contents(clean_path, ref=ref)
            if isinstance(content_file, list):
                raise ValueError(f"'{clean_path}' is a directory, not a file")

            if content_file.size and content_file.size > self.settings.max_file_size:
                raise GitHubClientError(
                    f"File '{clean_path}' is too large ({content_file.size} bytes; max {self.settings.max_file_size} bytes)."
                )

            if content_file.encoding == "base64" and content_file.content is not None:
                raw_bytes = base64.b64decode(content_file.content)
                if b"\x00" in raw_bytes[:2048]:
                    raise GitHubClientError(f"'{clean_path}' appears to be a binary file and cannot be displayed as text.")
                content = raw_bytes.decode("utf-8", errors="replace")
            elif content_file.content is not None:
                content = content_file.content
            else:
                raise GitHubClientError(
                    f"Unable to read content for '{clean_path}' (file may be too large or empty)."
                )

            return {
                "name": content_file.name,
                "path": content_file.path,
                "content": content,
                "size": int(content_file.size or 0),
                "line_count": len(content.splitlines()),
                "sha": content_file.sha,
                "encoding": content_file.encoding,
                "url": content_file.html_url,
            }
        except UnknownObjectException as e:
            raise RepositoryNotFoundError(f"File '{clean_path}' not found in repository.") from e
        except GithubException as e:
            self._handle_github_exception(e)
            raise GitHubClientError(str(e)) from e

    def get_repository_languages(self, repo_url: str) -> Dict[str, int]:
        """Retrieve programming language byte distribution (excluding non-numeric metadata keys)."""
        repo = self._get_repo(repo_url)
        try:
            raw = repo.get_languages() or {}
            return {
                str(lang): int(count)
                for lang, count in raw.items()
                if isinstance(count, (int, float)) and not isinstance(count, bool) and count > 0
            }
        except GithubException as e:
            self._handle_github_exception(e)
            raise GitHubClientError(str(e)) from e

    def list_repository_commits(
        self,
        repo_url: str,
        branch: Optional[str] = None,
        limit: int = 30,
    ) -> List[Dict[str, Any]]:
        """List recent commits safely handling missing author metadata."""
        repo = self._get_repo(repo_url)
        try:
            ref = branch or repo.default_branch
            commits = repo.get_commits(sha=ref)
            results: List[Dict[str, Any]] = []
            for idx, commit in enumerate(commits):
                if idx >= limit:
                    break
                c_author = commit.commit.author if commit.commit else None
                author_name = (
                    c_author.name
                    if c_author and c_author.name
                    else (commit.author.login if commit.author else "unknown")
                )
                commit_date = (
                    c_author.date.isoformat()
                    if c_author and c_author.date
                    else None
                )
                results.append(
                    {
                        "sha": commit.sha[:7],
                        "full_sha": commit.sha,
                        "message": (commit.commit.message or "").splitlines()[0] if commit.commit and commit.commit.message else "(no message)",
                        "full_message": commit.commit.message if commit.commit else "",
                        "author": author_name,
                        "date": commit_date,
                        "url": commit.html_url,
                    }
                )
            return results
        except GithubException as e:
            # Empty repository returns 409 Conflict
            if e.status == 409:
                return []
            self._handle_github_exception(e)
            raise GitHubClientError(str(e)) from e

    def list_repository_issues(
        self,
        repo_url: str,
        state: str = "open",
        limit: int = 30,
    ) -> List[Dict[str, Any]]:
        """List real GitHub issues (excluding pull requests)."""
        repo = self._get_repo(repo_url)
        try:
            valid_state = state if state in ("open", "closed", "all") else "open"
            issues = repo.get_issues(state=valid_state, sort="updated", direction="desc")
            results: List[Dict[str, Any]] = []
            max_scan = max(limit * 4, 60)
            for scanned, issue in enumerate(issues):
                if scanned >= max_scan or len(results) >= limit:
                    break
                if issue.pull_request is not None:
                    continue
                results.append(
                    {
                        "number": issue.number,
                        "title": issue.title,
                        "body": issue.body or "",
                        "state": issue.state,
                        "author": issue.user.login if issue.user else "ghost",
                        "assignee": issue.assignee.login if issue.assignee else None,
                        "labels": [label.name for label in (issue.labels or [])],
                        "comments_count": int(issue.comments or 0),
                        "created_at": issue.created_at.isoformat() if issue.created_at else None,
                        "updated_at": issue.updated_at.isoformat() if issue.updated_at else None,
                        "url": issue.html_url,
                    }
                )
            return results
        except GithubException as e:
            self._handle_github_exception(e)
            raise GitHubClientError(str(e)) from e

    def get_issue_details(self, repo_url: str, issue_number: int) -> Dict[str, Any]:
        """Get full details and recent comments for a specific issue."""
        repo = self._get_repo(repo_url)
        try:
            issue = repo.get_issue(number=int(issue_number))
            comments: List[Dict[str, Any]] = []
            try:
                for idx, c in enumerate(issue.get_comments()):
                    if idx >= 10:
                        break
                    comments.append(
                        {
                            "author": c.user.login if c.user else "ghost",
                            "body": c.body or "",
                            "created_at": c.created_at.isoformat() if c.created_at else None,
                        }
                    )
            except Exception:
                pass
            return {
                "number": issue.number,
                "title": issue.title,
                "body": issue.body or "",
                "state": issue.state,
                "author": issue.user.login if issue.user else "ghost",
                "assignee": issue.assignee.login if issue.assignee else None,
                "labels": [label.name for label in (issue.labels or [])],
                "comments_count": int(issue.comments or 0),
                "comments": comments,
                "created_at": issue.created_at.isoformat() if issue.created_at else None,
                "updated_at": issue.updated_at.isoformat() if issue.updated_at else None,
                "url": issue.html_url,
            }
        except UnknownObjectException as e:
            raise RepositoryNotFoundError(f"Issue #{issue_number} not found.") from e
        except GithubException as e:
            self._handle_github_exception(e)
            raise GitHubClientError(str(e)) from e

    def list_pull_requests(
        self,
        repo_url: str,
        state: str = "open",
        limit: int = 30,
    ) -> List[Dict[str, Any]]:
        """List pull requests with support for open, closed, merged, and all."""
        repo = self._get_repo(repo_url)
        try:
            gh_state = "closed" if state == "merged" else (state if state in ("open", "closed", "all") else "open")
            prs = repo.get_pulls(state=gh_state, sort="updated", direction="desc")
            results: List[Dict[str, Any]] = []
            max_scan = max(limit * 3, 45)
            for scanned, pr in enumerate(prs):
                if scanned >= max_scan or len(results) >= limit:
                    break
                is_merged = bool(pr.merged_at is not None)
                if state == "merged" and not is_merged:
                    continue
                results.append(
                    {
                        "number": pr.number,
                        "title": pr.title,
                        "body": pr.body or "",
                        "state": "merged" if is_merged else pr.state,
                        "raw_state": pr.state,
                        "merged": is_merged,
                        "draft": bool(getattr(pr, "draft", False)),
                        "author": pr.user.login if pr.user else "ghost",
                        "head_ref": pr.head.ref if pr.head else None,
                        "base_ref": pr.base.ref if pr.base else None,
                        "created_at": pr.created_at.isoformat() if pr.created_at else None,
                        "updated_at": pr.updated_at.isoformat() if pr.updated_at else None,
                        "merged_at": pr.merged_at.isoformat() if pr.merged_at else None,
                        "url": pr.html_url,
                    }
                )
            return results
        except GithubException as e:
            self._handle_github_exception(e)
            raise GitHubClientError(str(e)) from e

    def get_pull_request_details(self, repo_url: str, pr_number: int) -> Dict[str, Any]:
        """Get full details for a specific pull request including diff counts."""
        repo = self._get_repo(repo_url)
        try:
            pr = repo.get_pull(number=int(pr_number))
            is_merged = bool(pr.merged)
            return {
                "number": pr.number,
                "title": pr.title,
                "body": pr.body or "",
                "state": "merged" if is_merged else pr.state,
                "raw_state": pr.state,
                "merged": is_merged,
                "draft": bool(getattr(pr, "draft", False)),
                "author": pr.user.login if pr.user else "ghost",
                "head_ref": pr.head.ref if pr.head else None,
                "base_ref": pr.base.ref if pr.base else None,
                "additions": int(pr.additions or 0),
                "deletions": int(pr.deletions or 0),
                "changed_files": int(pr.changed_files or 0),
                "commits_count": int(pr.commits or 0),
                "comments_count": int((pr.comments or 0) + (pr.review_comments or 0)),
                "created_at": pr.created_at.isoformat() if pr.created_at else None,
                "updated_at": pr.updated_at.isoformat() if pr.updated_at else None,
                "merged_at": pr.merged_at.isoformat() if pr.merged_at else None,
                "url": pr.html_url,
            }
        except UnknownObjectException as e:
            raise RepositoryNotFoundError(f"Pull Request #{pr_number} not found.") from e
        except GithubException as e:
            self._handle_github_exception(e)
            raise GitHubClientError(str(e)) from e

    def get_pull_request_files(
        self,
        repo_url: str,
        pr_number: int,
        limit: int = 30,
    ) -> List[Dict[str, Any]]:
        """Get files and patches changed in a pull request."""
        repo = self._get_repo(repo_url)
        try:
            pr = repo.get_pull(number=int(pr_number))
            results: List[Dict[str, Any]] = []
            for idx, f in enumerate(pr.get_files()):
                if idx >= limit:
                    break
                results.append(
                    {
                        "filename": f.filename,
                        "status": f.status,
                        "additions": int(f.additions or 0),
                        "deletions": int(f.deletions or 0),
                        "changes": int(f.changes or 0),
                        "patch": f.patch or "",
                    }
                )
            return results
        except UnknownObjectException as e:
            raise RepositoryNotFoundError(f"Pull Request #{pr_number} not found.") from e
        except GithubException as e:
            self._handle_github_exception(e)
            raise GitHubClientError(str(e)) from e

    def get_counts_via_search(self, repo_url: str) -> Dict[str, Optional[int]]:
        """Fetch exact open/closed issue & PR counts from GitHub Search API."""
        owner, repo_name = self.parse_repo_url(repo_url)
        full_name = f"{owner}/{repo_name}"
        counts: Dict[str, Optional[int]] = {
            "open_issues": None,
            "closed_issues": None,
            "open_prs": None,
            "closed_prs": None,
            "merged_prs": None,
        }
        queries = {
            "open_issues": f"repo:{full_name} is:issue is:open",
            "closed_issues": f"repo:{full_name} is:issue is:closed",
            "open_prs": f"repo:{full_name} is:pr is:open",
            "closed_prs": f"repo:{full_name} is:pr is:closed",
            "merged_prs": f"repo:{full_name} is:pr is:merged",
        }
        for key, q in queries.items():
            try:
                counts[key] = int(self._gh.search_issues(query=q).totalCount)
            except Exception as e:
                logger.debug("Search count failed for %s: %s", key, e)
                counts[key] = None
        return counts

    def get_contributors_count(self, repo_url: str, max_sample: int = 100) -> int:
        """Return count of contributors (capped at max_sample for speed)."""
        repo = self._get_repo(repo_url)
        try:
            contributors = repo.get_contributors()
            count = 0
            for _ in contributors:
                count += 1
                if count >= max_sample:
                    break
            return count
        except Exception:
            return 0

    def get_readme_excerpt(self, repo_url: str, max_chars: int = 2500) -> Dict[str, Any]:
        """Check whether README exists and return a safe excerpt."""
        repo = self._get_repo(repo_url)
        try:
            readme = repo.get_readme()
            raw = base64.b64decode(readme.content).decode("utf-8", errors="replace")
            return {
                "exists": True,
                "name": readme.name,
                "size": int(readme.size or 0),
                "excerpt": raw[:max_chars],
            }
        except UnknownObjectException:
            return {"exists": False, "name": None, "size": 0, "excerpt": ""}
        except Exception:
            return {"exists": False, "name": None, "size": 0, "excerpt": ""}

    def _handle_github_exception(self, e: GithubException) -> None:
        """Standardized error handler for PyGithub exceptions."""
        if isinstance(e, BadCredentialsException) or e.status == 401:
            raise AuthenticationError("Invalid or missing GitHub token.") from e
        if isinstance(e, RateLimitExceededException) or (
            e.status == 403 and "rate limit" in str(e).lower()
        ):
            raise RateLimitExceededError("GitHub API rate limit exceeded. Try again later or use a token.") from e
        if e.status == 404:
            raise RepositoryNotFoundError("Resource not found on GitHub.") from e
        msg = e.data.get("message", str(e)) if isinstance(e.data, dict) else str(e)
        raise GitHubClientError(f"GitHub API error [{e.status}]: {msg}") from e
