"""RepoMind - Streamlit Application Entry Point."""
import sys
from pathlib import Path

# Ensure project root is on sys.path regardless of working directory
PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

import streamlit as st

from frontend.utils.api_client import connect_repository
from frontend.utils.state import (
    disconnect_repository,
    get_connected_repo,
    get_recent_repositories,
    init_session_state,
    set_connected_repository,
)
from frontend.utils.ui import (
    inject_design_system,
    pill_html,
    render_brand_header,
    render_sidebar_repo_card,
)

st.set_page_config(
    page_title="RepoMind",
    page_icon=":material/monitoring:",
    layout="wide",
    initial_sidebar_state="expanded",
)

inject_design_system()
init_session_state()

PAGES_DIR = Path(__file__).resolve().parent / "app_pages"

dashboard_page = st.Page(
    str(PAGES_DIR / "dashboard.py"),
    title="Dashboard",
    icon=":material/dashboard:",
    url_path="dashboard",
    default=True,
    help="Repository overview with real GitHub metrics, languages, commits, and issue stats.",
)
explorer_page = st.Page(
    str(PAGES_DIR / "repository_explorer.py"),
    title="Repository Explorer",
    icon=":material/folder_open:",
    url_path="explorer",
    help="Browse live folders and source files in the connected GitHub repository.",
)
assistant_page = st.Page(
    str(PAGES_DIR / "ai_assistant.py"),
    title="AI Assistant",
    icon=":material/chat:",
    url_path="assistant",
    help="Ask questions about the connected repository using local Ollama (qwen2.5:3b).",
)
issues_page = st.Page(
    str(PAGES_DIR / "issue_analyzer.py"),
    title="Issue Analyzer",
    icon=":material/bug_report:",
    url_path="issues",
    help="Fetch real GitHub issues and generate AI triage, cause, priority, and fixes.",
)
prs_page = st.Page(
    str(PAGES_DIR / "pull_request_analyzer.py"),
    title="Pull Request Analyzer",
    icon=":material/merge:",
    url_path="pull-requests",
    help="Inspect pull request diffs and generate AI summaries, risks, and review notes.",
)
code_page = st.Page(
    str(PAGES_DIR / "code_analyzer.py"),
    title="Code Analyzer",
    icon=":material/code:",
    url_path="code-analyzer",
    help="Analyze actual repository files with static AST metrics and local Ollama review.",
)
health_page = st.Page(
    str(PAGES_DIR / "repository_health.py"),
    title="Repository Health",
    icon=":material/health_and_safety:",
    url_path="health",
    help="Transparent health score calculated strictly from GitHub activity and hygiene data.",
)
settings_page = st.Page(
    str(PAGES_DIR / "settings.py"),
    title="Settings",
    icon=":material/settings:",
    url_path="settings",
    help="Inspect active Ollama model, GitHub auth status, backend health, and MCP server.",
)

# Brand header placed cleanly above navigation sections
with st.sidebar:
    render_brand_header()

nav = st.navigation(
    {
        "Overview": [dashboard_page, explorer_page],
        "AI Analysis": [assistant_page, issues_page, prs_page, code_page],
        "System": [health_page, settings_page],
    },
    position="sidebar",
)

# Connected repository panel anchored below navigation in the sidebar
with st.sidebar:
    st.html("<div style='border-top:1px solid #293A30;margin:10px 0 8px 0;'></div>")

    active_repo = get_connected_repo()
    if active_repo:
        render_sidebar_repo_card(active_repo)
        col_switch, col_disc = st.columns(2)
        with col_switch:
            show_change = st.button(
                "Change",
                key="sidebar_toggle_change_repo",
                width="stretch",
            )
        with col_disc:
            if st.button(
                "Disconnect",
                key="sidebar_disconnect_repo",
                icon=":material/link_off:",
                width="stretch",
            ):
                disconnect_repository()
                st.rerun()
        if show_change:
            st.session_state["sidebar_show_connect_form"] = not st.session_state.get(
                "sidebar_show_connect_form", False
            )
    else:
        st.html(
            f"<div style='display:flex;align-items:center;justify-content:space-between;margin-bottom:6px;'>"
            f"<span style='font-size:0.68rem;font-weight:600;letter-spacing:0.08em;text-transform:uppercase;color:#96A39A;'>Repository</span>"
            f"{pill_html('Disconnected', accent='muted')}"
            f"</div>"
        )

    show_form = (active_repo is None) or st.session_state.get("sidebar_show_connect_form", False)
    if show_form:
        with st.form("sidebar_connect_repo_form", clear_on_submit=False):
            repo_input = st.text_input(
                "GitHub URL or owner/repo",
                placeholder="e.g. pallets/click",
                help="Uses your GITHUB_TOKEN from .env automatically on the backend.",
                key="sidebar_repo_url_input",
            )
            submitted = st.form_submit_button(
                "Connect repository",
                type="primary",
                icon=":material/link:",
                width="stretch",
            )
        if submitted:
            if not repo_input.strip():
                st.error("Enter a GitHub repository URL or owner/repo.")
            else:
                with st.spinner("Verifying repository access..."):
                    ok, data, err = connect_repository(repo_input.strip())
                if ok and data:
                    set_connected_repository(data)
                    st.session_state["sidebar_show_connect_form"] = False
                    st.toast(f"Connected to {data['repository_info']['full_name']}")
                    st.rerun()
                else:
                    st.error(err or "Could not connect to repository.")

        # Offer quick reconnect from SQLite history if available
        if active_repo is None:
            hist_rows = get_recent_repositories()
            if hist_rows:
                st.html(
                    "<div style='font-size:0.68rem;font-weight:600;letter-spacing:0.08em;"
                    "text-transform:uppercase;color:#96A39A;margin:10px 0 4px 0;'>Recent</div>"
                )
                for row in hist_rows:
                    label = row["full_name"]
                    if st.button(
                        label,
                        key=f"recent_repo_{row['id']}",
                        icon=":material/history:",
                        width="stretch",
                    ):
                        with st.spinner(f"Connecting to {label}..."):
                            ok, data, err = connect_repository(row["url"])
                        if ok and data:
                            set_connected_repository(data)
                            st.rerun()
                        else:
                            st.error(err or "Failed to reconnect.")

nav.run()
