"""AI Engine - Repository-aware orchestration using real GitHub data + Ollama."""
import json
import logging
from typing import Any, Dict, List, Optional

from ai_engine.llm_client import LLMClient, LLMClientError
from backend.core.config import get_settings

logger = logging.getLogger(__name__)


class AIOrchestrator:
    """Coordinates LLM prompts with real GitHub repository context."""

    def __init__(
        self,
        provider: Optional[str] = None,
        model: Optional[str] = None,
        base_url: Optional[str] = None,
    ) -> None:
        self.settings = get_settings()
        self.llm_client = LLMClient(provider=provider, model=model, base_url=base_url)

    def _build_system_prompt(self, repository_context: Optional[Dict[str, Any]] = None) -> str:
        parts = [
            "You are RepoMind, a senior software engineering assistant specializing in GitHub repositories.",
            "Rules:",
            "1. Answer strictly using the provided repository context when discussing a repository.",
            "2. Never invent file names, line numbers, metrics, issues, or pull requests that are not in the context.",
            "3. If specific details are not in the provided context, state that clearly and suggest how to inspect them.",
            "4. Give clear, concise, actionable technical answers using clean Markdown.",
        ]

        if repository_context:
            parts.append("\n--- CONNECTED REPOSITORY CONTEXT ---")
            info = repository_context.get("repository_info") or repository_context
            if isinstance(info, dict) and info.get("full_name"):
                parts.append(f"Repository: {info.get('full_name')}")
                if info.get("description"):
                    parts.append(f"Description: {info.get('description')}")
                if info.get("language"):
                    parts.append(f"Primary language: {info.get('language')}")
                parts.append(
                    f"Stars: {info.get('stars', 0)} | Forks: {info.get('forks', 0)} | Default branch: {info.get('default_branch', 'main')}"
                )
            languages = repository_context.get("languages")
            if isinstance(languages, dict) and languages:
                numeric_langs = {
                    k: v for k, v in languages.items() if isinstance(v, (int, float)) and not isinstance(v, bool)
                }
                if numeric_langs:
                    total = sum(numeric_langs.values()) or 1
                    lang_str = ", ".join(
                        f"{k} ({(v / total) * 100:.1f}%)" for k, v in list(numeric_langs.items())[:8]
                    )
                    parts.append(f"Languages: {lang_str}")
            files = repository_context.get("root_files")
            if isinstance(files, list) and files:
                file_names = [f"{f['name']}{'/' if f.get('type') == 'dir' else ''}" for f in files[:40]]
                parts.append(f"Top-level files/folders: {', '.join(file_names)}")
            commits = repository_context.get("recent_commits")
            if isinstance(commits, list) and commits:
                commit_lines = [f"- {c.get('sha', '')}: {c.get('message', '')}" for c in commits[:8]]
                parts.append("Recent commits:\n" + "\n".join(commit_lines))
            readme = repository_context.get("readme_excerpt")
            if isinstance(readme, str) and readme.strip():
                parts.append(f"README excerpt:\n{readme[:1500]}")
            counts = repository_context.get("counts")
            if isinstance(counts, dict):
                parts.append(f"Counts: {json.dumps(counts)}")
            parts.append("--- END CONTEXT ---")

        return "\n".join(parts)

    async def chat_with_repo(
        self,
        message: str,
        history: Optional[List[Dict[str, str]]] = None,
        repository_context: Optional[Dict[str, Any]] = None,
        temperature: Optional[float] = None,
        max_tokens: Optional[int] = None,
    ) -> Dict[str, Any]:
        """Run a real multi-turn conversation grounded in repository context."""
        messages: List[Dict[str, str]] = [
            {"role": "system", "content": self._build_system_prompt(repository_context)}
        ]
        if history:
            for item in history[-10:]:
                role = item.get("role")
                content = item.get("content")
                if role in ("user", "assistant") and content:
                    messages.append({"role": role, "content": str(content)})
        messages.append({"role": "user", "content": message})

        result = await self.llm_client.generate_chat_completion(
            messages=messages,
            temperature=temperature,
            max_tokens=max_tokens,
        )
        return result

    async def analyze_issue(
        self,
        issue: Dict[str, Any],
        repo_info: Optional[Dict[str, Any]] = None,
        temperature: Optional[float] = None,
        max_tokens: Optional[int] = None,
    ) -> Dict[str, Any]:
        """Analyze a real GitHub issue using Ollama."""
        repo_name = (repo_info or {}).get("full_name", "the repository")
        labels = ", ".join(issue.get("labels") or []) or "none"
        comments_block = ""
        comments = issue.get("comments") or []
        if comments:
            rendered = [
                f"- {c.get('author', 'user')}: {(c.get('body') or '')[:400]}"
                for c in comments[:5]
            ]
            comments_block = "\nRecent comments:\n" + "\n".join(rendered)

        prompt = (
            f"Analyze the following real GitHub issue from {repo_name}.\n\n"
            f"Issue #{issue.get('number')}: {issue.get('title')}\n"
            f"State: {issue.get('state')} | Author: {issue.get('author')} | Labels: {labels}\n"
            f"Created: {issue.get('created_at')}\n\n"
            f"Description:\n{(issue.get('body') or '(empty description)')[:3500]}\n"
            f"{comments_block}\n\n"
            "Provide a structured analysis with these exact Markdown sections:\n"
            "### Summary\n"
            "### Issue Type\n"
            "### Potential Root Cause\n"
            "### Priority Assessment\n"
            "(Include Low, Medium, High, or Critical with clear justification.)\n"
            "### Suggested Solution & Next Steps\n"
            "Ground everything in the issue text above; do not fabricate missing details."
        )
        messages = [
            {
                "role": "system",
                "content": "You are a senior software engineer performing GitHub issue triage. Be precise and honest.",
            },
            {"role": "user", "content": prompt},
        ]
        return await self.llm_client.generate_chat_completion(
            messages=messages,
            temperature=0.2 if temperature is None else temperature,
            max_tokens=max_tokens or 1200,
        )

    async def analyze_pull_request(
        self,
        pr_details: Dict[str, Any],
        pr_files: List[Dict[str, Any]],
        repo_info: Optional[Dict[str, Any]] = None,
        temperature: Optional[float] = None,
        max_tokens: Optional[int] = None,
    ) -> Dict[str, Any]:
        """Analyze a real GitHub pull request and its diff patches using Ollama."""
        repo_name = (repo_info or {}).get("full_name", "the repository")
        diff_sections = []
        total_chars = 0
        for f in pr_files[:15]:
            patch = (f.get("patch") or "").strip()
            snippet = patch[:1200]
            block = (
                f"File: {f.get('filename')} ({f.get('status')}, "
                f"+{f.get('additions', 0)} / -{f.get('deletions', 0)})\n"
                f"{snippet if snippet else '(no text patch available)'}"
            )
            if total_chars + len(block) > 6500:
                diff_sections.append("... (remaining file diffs truncated for context window)")
                break
            diff_sections.append(block)
            total_chars += len(block)

        prompt = (
            f"Review the following real GitHub pull request from {repo_name}.\n\n"
            f"PR #{pr_details.get('number')}: {pr_details.get('title')}\n"
            f"State: {pr_details.get('state')} | Author: {pr_details.get('author')}\n"
            f"Branches: {pr_details.get('head_ref')} -> {pr_details.get('base_ref')}\n"
            f"Changed files: {pr_details.get('changed_files', len(pr_files))} | "
            f"+{pr_details.get('additions', 0)} / -{pr_details.get('deletions', 0)}\n\n"
            f"Description:\n{(pr_details.get('body') or '(no description provided)')[:2000]}\n\n"
            f"Changed files & patches:\n" + "\n\n".join(diff_sections) + "\n\n"
            "Provide a structured code review with these exact Markdown sections:\n"
            "### Summary\n"
            "### Key Changes\n"
            "### Potential Risks\n"
            "### Review Recommendations\n"
            "Base every point strictly on the PR metadata and diffs above."
        )
        messages = [
            {
                "role": "system",
                "content": "You are a principal software engineer performing a thorough, constructive pull request review.",
            },
            {"role": "user", "content": prompt},
        ]
        return await self.llm_client.generate_chat_completion(
            messages=messages,
            temperature=0.2 if temperature is None else temperature,
            max_tokens=max_tokens or 1400,
        )

    async def analyze_code(
        self,
        file_path: str,
        content: str,
        static_metrics: Optional[Dict[str, Any]] = None,
        repo_info: Optional[Dict[str, Any]] = None,
        temperature: Optional[float] = None,
        max_tokens: Optional[int] = None,
    ) -> Dict[str, Any]:
        """Analyze real source code with static metrics context using Ollama."""
        repo_name = (repo_info or {}).get("full_name", "custom snippet")
        truncated_code = content[:7000]
        trunc_note = "\n(Note: file truncated to first 7,000 characters for local model context.)" if len(content) > 7000 else ""
        metrics_text = json.dumps(static_metrics, indent=2) if static_metrics else "N/A"

        prompt = (
            f"Analyze the following source file from {repo_name}.\n\n"
            f"File: {file_path}\n"
            f"Static Metrics:\n{metrics_text}\n\n"
            f"Source Code:\n```\n{truncated_code}\n```{trunc_note}\n\n"
            "Provide a concrete, evidence-based review with these exact Markdown sections:\n"
            "### Overview\n"
            "### Potential Bugs & Risks\n"
            "### Code Quality Observations\n"
            "### Suggested Improvements\n"
            "Reference actual functions, lines, or patterns visible in the code above. Do not invent problems."
        )
        messages = [
            {
                "role": "system",
                "content": "You are a senior code reviewer. Be accurate, practical, and only report real issues visible in the provided code.",
            },
            {"role": "user", "content": prompt},
        ]
        return await self.llm_client.generate_chat_completion(
            messages=messages,
            temperature=0.2 if temperature is None else temperature,
            max_tokens=max_tokens or 1500,
        )
