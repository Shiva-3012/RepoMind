"""RepoMind Page 5: Pull Request Analyzer (Blue/Violet Accent, Real PR Diffs + Ollama)."""
import streamlit as st

from frontend.utils.api_client import (
    fetch_pull_request_detail,
    fetch_pull_requests,
    run_pr_analysis,
)
from frontend.utils.state import get_connected_repo, render_empty_repo_state
from frontend.utils.ui import (
    pill_html,
    render_hero_banner,
    render_kpi_card,
    render_meta_strip,
    render_section_header,
)

repo = get_connected_repo()

render_hero_banner(
    title="Pull Request Analyzer",
    subtitle="Inspect real pull request diffs and generate AI summaries, risk assessments, and actionable review guidance.",
    eyebrow="PR Intelligence",
    accent="blue_violet",
    repo_name=repo["full_name"] if repo else None,
)

if not repo:
    render_empty_repo_state(
        "Pull Request Analyzer",
        "Connect a GitHub repository to load real pull requests, inspect diffs, "
        "and generate AI-powered review recommendations with Ollama.",
        accent="blue_violet",
    )
    st.stop()

repo_url = repo["url"]

with st.container(border=True):
    f1, f2, f3 = st.columns([2.5, 1.5, 1], vertical_alignment="bottom")
    with f1:
        state_filter = st.segmented_control(
            "PR state",
            ["open", "merged", "closed", "all"],
            default=st.session_state.get("prs_state_filter", "open"),
            key="prs_state_ctrl",
        ) or "open"
    with f2:
        limit = st.slider("Max PRs", 5, 40, 15, key="prs_limit_slider")
    with f3:
        load_clicked = st.button(
            "Load PRs",
            type="primary",
            icon=":material/refresh:",
            width="stretch",
            key="prs_load_btn",
        )

filter_changed = state_filter != st.session_state.get("prs_state_filter")
if load_clicked or filter_changed or st.session_state.prs_list is None:
    st.session_state.prs_state_filter = state_filter
    st.session_state.pr_detail_bundle = None
    st.session_state.pr_analysis_result = None
    with st.spinner(f"Fetching {state_filter} pull requests from {repo['full_name']}..."):
        ok, prs, err = fetch_pull_requests(repo_url, state=state_filter, limit=limit)
    if ok and prs is not None:
        st.session_state.prs_list = prs
        st.session_state.pop("prs_error", None)
    else:
        st.session_state.prs_list = []
        st.session_state["prs_error"] = err or "Failed to load pull requests."

if st.session_state.get("prs_error"):
    st.error(st.session_state["prs_error"])
    st.stop()

prs = st.session_state.prs_list or []
if not prs:
    st.info(f"No {state_filter} pull requests found in {repo['full_name']}.")
    st.stop()

left_col, right_col = st.columns([3, 3.2])

with left_col:
    render_section_header("Pull requests", f"{len(prs)} loaded", accent="blue_violet")
    for pr in prs:
        with st.container(border=True):
            header_col, btn_col = st.columns([4, 1.2], vertical_alignment="center")
            with header_col:
                pr_accent = "violet" if pr["state"] == "merged" else ("blue_violet" if pr["state"] == "open" else "muted")
                draft_suffix = " · draft" if pr.get("draft") else ""
                st.html(pill_html(f"#{pr['number']} · {pr['state']}{draft_suffix}", accent=pr_accent))
                st.markdown(f"**{pr['title']}**")
                meta = [f"by {pr.get('author', 'unknown')}"]
                if pr.get("head_ref") and pr.get("base_ref"):
                    meta.append(f"{pr['head_ref']} -> {pr['base_ref']}")
                if pr.get("created_at"):
                    meta.append(pr["created_at"][:10])
                st.caption(" · ".join(meta))
            with btn_col:
                is_sel = st.session_state.selected_pr_number == pr["number"]
                if st.button(
                    "Selected" if is_sel else "Select",
                    key=f"pr_select_{pr['number']}",
                    type="primary" if is_sel else "secondary",
                    width="stretch",
                ):
                    st.session_state.selected_pr_number = pr["number"]
                    st.session_state.pr_analysis_result = None
                    with st.spinner(f"Loading diff details for PR #{pr['number']}..."):
                        d_ok, d_data, d_err = fetch_pull_request_detail(repo_url, pr["number"])
                    if d_ok and d_data:
                        st.session_state.pr_detail_bundle = d_data
                        st.session_state.pop("pr_detail_error", None)
                    else:
                        st.session_state.pr_detail_bundle = None
                        st.session_state["pr_detail_error"] = d_err or "Could not load PR details."
                    st.rerun()

with right_col:
    render_section_header("Pull request review", f"Powered by {st.session_state.llm_model}", accent="violet")
    sel_num = st.session_state.get("selected_pr_number")
    bundle = st.session_state.get("pr_detail_bundle")

    if st.session_state.get("pr_detail_error"):
        st.error(st.session_state["pr_detail_error"])
    elif not sel_num or not bundle:
        with st.container(border=True):
            st.info("Select a pull request on the left to inspect its diff and run AI review.")
    else:
        details = bundle.get("details", {})
        files = bundle.get("files", []) or []

        m1, m2, m3 = st.columns(3)
        with m1:
            render_kpi_card("Files changed", f"{details.get('changed_files', len(files)):,}", "", "blue_violet")
        with m2:
            render_kpi_card("Additions", f"+{details.get('additions', 0):,}", "", "emerald")
        with m3:
            render_kpi_card("Deletions", f"-{details.get('deletions', 0):,}", "", "red")

        with st.container(border=True):
            st.markdown(f"### #{details.get('number')}: {details.get('title')}")
            render_meta_strip(
                [
                    ("Status", details.get("state", "").title()),
                    ("Branches", f"{details.get('head_ref')} -> {details.get('base_ref')}"),
                    ("Author", details.get("author", "unknown")),
                ]
            )
            if details.get("url"):
                st.link_button("View on GitHub", details["url"], icon=":material/link:")

            with st.expander("PR description", expanded=True):
                st.markdown(details.get("body") or "_No description provided._")

            with st.expander(f"Changed files ({len(files)})", icon=":material/code:", expanded=False):
                for f in files:
                    st.markdown(
                        f"**`{f['filename']}`** ({f['status']}, `+{f['additions']}` / `-{f['deletions']}`)"
                    )
                    if f.get("patch"):
                        st.code(f["patch"][:2500], language="diff")

            if st.button(
                "Analyze PR with Ollama",
                type="primary",
                icon=":material/play_arrow:",
                width="stretch",
                key="analyze_selected_pr_btn",
            ):
                with st.spinner(f"Reviewing PR #{details['number']} with {st.session_state.llm_model}..."):
                    ok, data, err = run_pr_analysis(
                        repo_url=repo_url,
                        pr_number=details["number"],
                        provider=st.session_state.llm_provider,
                        model=st.session_state.llm_model,
                        base_url=st.session_state.llm_base_url,
                        temperature=float(st.session_state.llm_temperature),
                        max_tokens=int(st.session_state.llm_max_tokens),
                    )
                if ok and data:
                    st.session_state.pr_analysis_result = data
                else:
                    st.error(err or "Failed to analyze pull request.")

        analysis_res = st.session_state.get("pr_analysis_result")
        if analysis_res and analysis_res.get("pr", {}).get("number") == details.get("number"):
            render_section_header("AI review findings", f"Model · {analysis_res.get('model')}", accent="violet")
            with st.container(border=True):
                st.markdown(analysis_res.get("analysis") or "_Empty response._")
