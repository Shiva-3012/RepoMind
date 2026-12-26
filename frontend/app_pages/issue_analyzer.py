"""RepoMind Page 4: Issue Analyzer (Amber Accent, Real GitHub Issues + Ollama)."""
import streamlit as st

from frontend.utils.api_client import fetch_issues, run_issue_analysis
from frontend.utils.state import get_connected_repo, render_empty_repo_state
from frontend.utils.ui import (
    pill_html,
    render_hero_banner,
    render_meta_strip,
    render_section_header,
)

repo = get_connected_repo()

render_hero_banner(
    title="Issue Analyzer",
    subtitle="Fetch real GitHub issues (excluding pull requests) and generate root cause, priority, and resolution steps with Ollama.",
    eyebrow="Issue Triage",
    accent="amber",
    repo_name=repo["full_name"] if repo else None,
)

if not repo:
    render_empty_repo_state(
        "Issue Analyzer",
        "Connect a GitHub repository to load real issues and run AI-powered triage with local Ollama.",
        accent="amber",
    )
    st.stop()

repo_url = repo["url"]

# Filter toolbar
with st.container(border=True):
    f1, f2, f3 = st.columns([2, 2, 1], vertical_alignment="bottom")
    with f1:
        state_filter = st.segmented_control(
            "Issue state",
            ["open", "closed", "all"],
            default=st.session_state.get("issues_state_filter", "open"),
            key="issues_state_ctrl",
        ) or "open"
    with f2:
        limit = st.slider("Max issues", 5, 50, 20, key="issues_limit_slider")
    with f3:
        load_clicked = st.button(
            "Load issues",
            type="primary",
            icon=":material/refresh:",
            width="stretch",
            key="issues_load_btn",
        )

filter_changed = state_filter != st.session_state.get("issues_state_filter")
if load_clicked or filter_changed or st.session_state.issues_list is None:
    st.session_state.issues_state_filter = state_filter
    st.session_state.issue_analysis_result = None
    with st.spinner(f"Fetching {state_filter} issues from {repo['full_name']}..."):
        ok, issues, err = fetch_issues(repo_url, state=state_filter, limit=limit)
    if ok and issues is not None:
        st.session_state.issues_list = issues
        st.session_state.pop("issues_error", None)
    else:
        st.session_state.issues_list = []
        st.session_state["issues_error"] = err or "Failed to load issues."

if st.session_state.get("issues_error"):
    st.error(st.session_state["issues_error"])
    st.stop()

issues = st.session_state.issues_list or []
if not issues:
    st.info(f"No {state_filter} issues found in {repo['full_name']}.")
    st.stop()

search = st.text_input(
    "Filter issues by keyword or number",
    placeholder="e.g. crash, 42, auth...",
    key="issues_search",
)
if search.strip():
    q = search.strip().lower()
    filtered = [
        i for i in issues
        if q in str(i["number"]) or q in i["title"].lower() or q in (i.get("body") or "").lower()
    ]
else:
    filtered = issues

left_col, right_col = st.columns([3, 3.2])

with left_col:
    render_section_header("Repository issues", f"{len(filtered)} of {len(issues)} shown", accent="amber")
    for issue in filtered:
        labels_str = ", ".join(issue.get("labels") or [])
        with st.container(border=True):
            header_col, btn_col = st.columns([4, 1.2], vertical_alignment="center")
            with header_col:
                state_accent = "amber" if issue["state"] == "open" else "emerald"
                issue_badge = f"#{issue['number']} · {issue['state']}"
                st.html(pill_html(issue_badge, accent=state_accent, dot=True))
                st.markdown(f"**{issue['title']}**")
                meta = [f"by {issue.get('author', 'unknown')}"]
                if issue.get("created_at"):
                    meta.append(issue["created_at"][:10])
                if labels_str:
                    meta.append(labels_str)
                st.caption(" · ".join(meta))
            with btn_col:
                is_sel = st.session_state.selected_issue_number == issue["number"]
                if st.button(
                    "Selected" if is_sel else "Select",
                    key=f"issue_select_{issue['number']}",
                    type="primary" if is_sel else "secondary",
                    width="stretch",
                ):
                    st.session_state.selected_issue_number = issue["number"]
                    st.session_state.issue_analysis_result = None
                    st.rerun()

with right_col:
    render_section_header("AI issue analysis", f"Powered by {st.session_state.llm_model}", accent="violet")
    sel_num = st.session_state.get("selected_issue_number")
    selected = next((i for i in issues if i["number"] == sel_num), None)

    if not selected:
        with st.container(border=True):
            st.info("Select an issue from the left panel to view details and run AI triage.")
    else:
        with st.container(border=True):
            st.markdown(f"### #{selected['number']}: {selected['title']}")
            render_meta_strip(
                [
                    ("Status", selected["state"].title()),
                    ("Author", selected.get("author", "unknown")),
                    ("Comments", selected.get("comments_count", 0)),
                ]
            )
            if selected.get("labels"):
                st.write(" ".join(f":orange-badge[{lbl}]" for lbl in selected["labels"]))
            st.link_button("View on GitHub", selected["url"], icon=":material/link:")
            with st.expander("Issue description", expanded=True):
                st.markdown(selected.get("body") or "_No description provided._")

            if st.button(
                "Analyze issue with Ollama",
                type="primary",
                icon=":material/play_arrow:",
                width="stretch",
                key="analyze_selected_issue_btn",
            ):
                with st.spinner(f"Analyzing issue #{selected['number']} with {st.session_state.llm_model}..."):
                    ok, data, err = run_issue_analysis(
                        repo_url=repo_url,
                        issue_number=selected["number"],
                        provider=st.session_state.llm_provider,
                        model=st.session_state.llm_model,
                        base_url=st.session_state.llm_base_url,
                        temperature=float(st.session_state.llm_temperature),
                        max_tokens=int(st.session_state.llm_max_tokens),
                    )
                if ok and data:
                    st.session_state.issue_analysis_result = data
                else:
                    st.error(err or "Failed to analyze issue.")

        result = st.session_state.get("issue_analysis_result")
        if result and result.get("issue", {}).get("number") == selected["number"]:
            render_section_header("Structured findings", f"Model · {result.get('model')}", accent="violet")
            with st.container(border=True):
                st.markdown(result.get("analysis") or "_Empty response._")
