"""RepoMind Page 1: Dashboard (Real GitHub API Metrics)."""
from collections import Counter

import pandas as pd
import streamlit as st

from frontend.utils.api_client import fetch_repository_overview
from frontend.utils.charts import (
    make_commits_bar_chart,
    make_issue_stats_chart,
    make_language_donut,
    make_pr_activity_chart,
)
from frontend.utils.state import get_connected_repo
from frontend.utils.ui import (
    render_empty_hero,
    render_hero_banner,
    render_kpi_card,
    render_meta_strip,
    render_section_header,
)

repo = get_connected_repo()

if not repo:
    render_hero_banner(
        title="Welcome to RepoMind",
        subtitle="Your intelligent GitHub repository workspace powered by live GitHub analytics and local Ollama AI.",
        eyebrow="Repository Workspace",
        accent="emerald",
        right_badge="No repository connected",
        right_accent="muted",
    )
    render_empty_hero(
        title="Connect a GitHub repository to unlock your dashboard",
        description=(
            "Once connected, RepoMind pulls real-time metrics directly from the GitHub REST API — "
            "health scores, language distribution, commit velocity, issues, and pull requests. "
            "No placeholder or sample numbers are ever displayed."
        ),
        accent="emerald",
    )

    render_section_header("Workspace capabilities", "Available once connected", accent="violet")
    c1, c2, c3 = st.columns(3)
    with c1:
        with st.container(border=True):
            st.markdown("**:material/folder_open: Repository Explorer**")
            st.caption("Navigate live folders, inspect syntax-highlighted source files, and send files straight to review.")
    with c2:
        with st.container(border=True):
            st.markdown("**:material/chat: AI Assistant & Analyzers**")
            st.caption("Ask repository-aware questions, triage issues, review PR diffs, and audit code via local Ollama.")
    with c3:
        with st.container(border=True):
            st.markdown("**:material/health_and_safety: Transparent Health**")
            st.caption("Deterministic 6-dimension scoring backed strictly by verifiable GitHub activity and hygiene facts.")
    st.stop()

repo_url = repo["url"]

# Welcome & active repository header
h_left, h_right = st.columns([5, 1], vertical_alignment="center")
with h_left:
    render_hero_banner(
        title="Welcome to RepoMind",
        subtitle=repo.get("description") or "Your intelligent GitHub repository workspace",
        eyebrow="Active Workspace",
        accent="emerald",
        repo_name=repo["full_name"],
    )
with h_right:
    if st.button(
        "Refresh",
        icon=":material/refresh:",
        width="stretch",
        key="dash_refresh",
    ):
        st.session_state.repo_overview = None
        st.rerun()

# Load real overview lazily and cache in session state until refresh/repo change
overview = st.session_state.get("repo_overview")
if not overview or (overview.get("repository_info", {}).get("full_name") != repo["full_name"]):
    with st.spinner(f"Loading live GitHub metrics for {repo['full_name']}..."):
        ok, data, err = fetch_repository_overview(repo_url)
    if not ok or not data:
        st.error(err or "Failed to load repository overview from GitHub.")
        st.stop()
    st.session_state.repo_overview = data
    overview = data

info = overview.get("repository_info", {})
languages = overview.get("languages", {}) or {}
commits = overview.get("recent_commits", []) or []
counts = overview.get("counts", {}) or {}
health = overview.get("health", {}) or {}

open_issues = counts.get("open_issues")
closed_issues = counts.get("closed_issues")
open_prs = counts.get("open_prs")
closed_prs = counts.get("closed_prs")
merged_prs = counts.get("merged_prs")
health_score = health.get("overall_score")
contributors_count = overview.get("contributors_count", 0)
commits_30d = (health.get("raw_facts") or {}).get("commits_30d", 0)

# Metadata strip
meta_pairs = [
    ("Branch", info.get("default_branch", "main")),
    ("Language", info.get("language") or "Unknown"),
    ("License", info.get("license") or "None"),
    ("Forks", f"{info.get('forks', 0):,}"),
    ("Visibility", "Private" if info.get("is_private") else "Public"),
]
if info.get("pushed_at"):
    meta_pairs.append(("Last push", info["pushed_at"][:10]))
render_meta_strip(meta_pairs)

# 6-card KPI grid (strictly backed by live GitHub responses)
render_section_header("Repository metrics", "Live GitHub API snapshot", accent="emerald")
k1, k2, k3 = st.columns(3)
with k1:
    h_accent = "emerald" if (health_score or 0) >= 75 else ("amber" if (health_score or 0) >= 50 else "red")
    render_kpi_card(
        label="Repository health",
        value=f"{health_score:.0f}/100" if health_score is not None else "N/A",
        sub=f"{health.get('available_weight_percent', 0)}% metric coverage",
        accent=h_accent if health_score is not None else "muted",
    )
with k2:
    render_kpi_card(
        label="Recent commits sampled",
        value=f"{len(commits):,}",
        sub=f"{commits_30d} in the last 30 days (cap 50)",
        accent="emerald",
    )
with k3:
    render_kpi_card(
        label="Open issues",
        value=f"{open_issues:,}" if open_issues is not None else "N/A",
        sub=(f"{closed_issues:,} closed total" if closed_issues is not None else "Search API unavailable"),
        accent="amber" if open_issues is not None else "muted",
    )

k4, k5, k6 = st.columns(3)
with k4:
    render_kpi_card(
        label="Open pull requests",
        value=f"{open_prs:,}" if open_prs is not None else "N/A",
        sub=(f"{merged_prs:,} merged" if merged_prs is not None else "Search API unavailable"),
        accent="blue_violet" if open_prs is not None else "muted",
    )
with k5:
    contrib_label = f"{contributors_count}+" if contributors_count >= 100 else f"{contributors_count:,}"
    render_kpi_card(
        label="Contributors",
        value=contrib_label,
        sub="Detected on GitHub (sample cap 100)",
        accent="violet",
    )
with k6:
    render_kpi_card(
        label="Repository stars",
        value=f"{info.get('stars', 0):,}",
        sub=f"{info.get('watchers', 0):,} watchers · {info.get('forks', 0):,} forks",
        accent="emerald",
    )

# Analytics 2x2 Grid
render_section_header("Analytics", "Distribution, velocity & collaboration", accent="violet")

a1, a2 = st.columns(2)
with a1:
    with st.container(border=True):
        if languages:
            st.plotly_chart(
                make_language_donut(languages),
                width="stretch",
                alt="Programming language distribution by byte count from GitHub",
                key="dash_lang_chart",
            )
        else:
            st.info("No programming language statistics reported by GitHub.")
with a2:
    with st.container(border=True):
        if commits:
            date_counts = Counter()
            for c in commits:
                if c.get("date"):
                    date_counts[c["date"][:10]] += 1
            sorted_counts = dict(sorted(date_counts.items())[-14:])
            st.plotly_chart(
                make_commits_bar_chart(sorted_counts),
                width="stretch",
                alt="Bar chart of recent commits grouped by date",
                key="dash_commits_chart",
            )
        else:
            st.info("No commits found on the default branch.")

a3, a4 = st.columns(2)
with a3:
    with st.container(border=True):
        if open_issues is not None and closed_issues is not None:
            st.plotly_chart(
                make_issue_stats_chart(open_issues=open_issues, closed_issues=closed_issues),
                width="stretch",
                alt="Bar chart comparing open and closed GitHub issues",
                key="dash_issue_stats_chart",
            )
        else:
            st.info("Issue counts are temporarily unavailable from the GitHub Search API.")
with a4:
    with st.container(border=True):
        if open_prs is not None and closed_prs is not None:
            st.plotly_chart(
                make_pr_activity_chart(
                    open_prs=open_prs,
                    merged_prs=merged_prs if merged_prs is not None else 0,
                    closed_prs=closed_prs,
                ),
                width="stretch",
                alt="Bar chart showing open, merged, and closed pull requests",
                key="dash_pr_activity_chart",
            )
        else:
            st.info("Pull request counts are temporarily unavailable from the GitHub Search API.")

# Recent Activity Table
render_section_header("Recent activity", f"Latest commits on {info.get('default_branch', 'main')}", accent="emerald")
with st.container(border=True):
    if commits:
        commit_rows = []
        for c in commits[:15]:
            dt_raw = c.get("date") or ""
            dt_fmt = dt_raw[:16].replace("T", " ") if dt_raw else "—"
            commit_rows.append(
                {
                    "SHA": c.get("sha", ""),
                    "Message": c.get("message", ""),
                    "Author": c.get("author", "unknown"),
                    "Date (UTC)": dt_fmt,
                }
            )
        st.dataframe(
            pd.DataFrame(commit_rows),
            hide_index=True,
            width="stretch",
            alt="Recent commits from the repository default branch",
        )
    else:
        st.caption("No commit history returned for this repository.")
