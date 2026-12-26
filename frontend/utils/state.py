"""Centralized Streamlit session state management."""
from typing import Any, Dict, Optional

import streamlit as st

from frontend.utils.api_client import get_frontend_bootstrap


def init_session_state() -> None:
    """Initialize all shared session state keys exactly once per session."""
    defaults: Dict[str, Any] = {
        "connected_repository": None,
        "repo_overview": None,
        "repo_tree": None,
        "explorer_directory_cache": {},
        "explorer_path": "",
        "explorer_selected_file": None,
        "explorer_file_data": None,
        "chat_messages": [],
        "chat_session_id": None,
        "issues_list": None,
        "issues_state_filter": "open",
        "selected_issue_number": None,
        "issue_analysis_result": None,
        "prs_list": None,
        "prs_state_filter": "open",
        "selected_pr_number": None,
        "pr_detail_bundle": None,
        "pr_analysis_result": None,
        "code_target_file": None,
        "code_analysis_result": None,
        "health_report": None,
        "llm_provider": "ollama",
        "llm_model": "qwen2.5:3b",
        "llm_base_url": "http://localhost:11434",
        "llm_temperature": 0.3,
        "llm_max_tokens": 2000,
        "config_loaded_from_backend": False,
        "recent_repository_history": [],
        "recent_repository_history_loaded": False,
    }
    for key, value in defaults.items():
        if key not in st.session_state:
            st.session_state[key] = value

    if not st.session_state.config_loaded_from_backend:
        ok, payload, _ = get_frontend_bootstrap()
        if ok and payload:
            cfg = payload.get("config", {})
            st.session_state.llm_provider = cfg.get("llm_provider", "ollama")
            st.session_state.llm_model = cfg.get("llm_model", "qwen2.5:3b")
            st.session_state.llm_base_url = cfg.get("llm_base_url", "http://localhost:11434")
            st.session_state.llm_temperature = float(cfg.get("temperature", 0.3))
            st.session_state.llm_max_tokens = int(cfg.get("max_tokens", 2000))
            st.session_state.config_loaded_from_backend = True
            st.session_state.recent_repository_history = payload.get("recent_repositories", [])
            st.session_state.recent_repository_history_loaded = True


def reset_repository_caches() -> None:
    """Clear repository-specific cached state when switching or disconnecting."""
    st.session_state.repo_overview = None
    st.session_state.repo_tree = None
    st.session_state.explorer_directory_cache = {}
    st.session_state.explorer_path = ""
    st.session_state.explorer_selected_file = None
    st.session_state.explorer_file_data = None
    st.session_state.issues_list = None
    st.session_state.selected_issue_number = None
    st.session_state.issue_analysis_result = None
    st.session_state.prs_list = None
    st.session_state.selected_pr_number = None
    st.session_state.pr_detail_bundle = None
    st.session_state.pr_analysis_result = None
    st.session_state.code_target_file = None
    st.session_state.code_analysis_result = None
    st.session_state.health_report = None
    st.session_state.chat_messages = []
    st.session_state.chat_session_id = None
    st.session_state.recent_repository_history = []
    st.session_state.recent_repository_history_loaded = False


def set_connected_repository(connect_data: Dict[str, Any]) -> None:
    """Store validated GitHub repository info across all pages."""
    reset_repository_caches()
    st.session_state.connected_repository = {
        **connect_data["repository_info"],
        "languages": connect_data.get("languages", {}),
        "root_files": connect_data.get("root_files", []),
        "authenticated_request": connect_data.get("authenticated_request", False),
    }


def disconnect_repository() -> None:
    """Disconnect the active repository and clear dependent data."""
    st.session_state.connected_repository = None
    reset_repository_caches()


def get_connected_repo() -> Optional[Dict[str, Any]]:
    return st.session_state.get("connected_repository")


def get_recent_repositories() -> list[Dict[str, Any]]:
    """Load recent repository history once per Streamlit session."""
    return st.session_state.get("recent_repository_history", [])


def render_empty_repo_state(feature_name: str, description: str, accent: str = "emerald") -> None:
    """Render a consistent polished empty state when no repository is connected."""
    from frontend.utils.ui import render_empty_hero

    render_empty_hero(
        title=f"Connect a repository to use {feature_name}",
        description=description,
        accent=accent,
    )
