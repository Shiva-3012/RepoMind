"""RepoMind Page 6: Code Analyzer (Real Repository Files + Static AST + Ollama)."""
import streamlit as st

from frontend.utils.api_client import fetch_repository_tree, run_code_analysis
from frontend.utils.state import get_connected_repo, render_empty_repo_state
from frontend.utils.ui import (
    pill_html,
    render_hero_banner,
    render_kpi_card,
    render_section_header,
    render_signal_card,
)
from mcp_server.tools.analysis_tools import detect_language

repo = get_connected_repo()

render_hero_banner(
    title="Code Analyzer",
    subtitle=(
        "Combine deterministic static AST metrics with deep local Ollama code review "
        "on real repository source files or explicit custom snippets."
    ),
    eyebrow="Static + AI Review",
    accent="emerald",
    repo_name=repo["full_name"] if repo else None,
    right_badge=(None if repo else f"{st.session_state.llm_model}"),
    right_accent="violet",
)

mode = st.segmented_control(
    "Analysis source",
    ["Repository file", "Custom snippet"],
    default="Repository file" if repo else "Custom snippet",
    key="code_analyzer_mode",
) or ("Repository file" if repo else "Custom snippet")

selected_file_path = None
custom_code_input = None

with st.container(border=True):
    if mode == "Repository file":
        if not repo:
            render_empty_repo_state(
                "Code Analyzer (repository files)",
                "Connect a GitHub repository in the sidebar to analyze real source files, "
                "or switch to Custom snippet above to paste your own code.",
                accent="emerald",
            )
            st.stop()

        repo_url = repo["url"]
        branch = repo.get("default_branch")

        t_col1, t_col2 = st.columns([4, 1], vertical_alignment="bottom")
        with t_col2:
            refresh_tree = st.button(
                "Refresh files",
                icon=":material/refresh:",
                width="stretch",
                key="code_refresh_tree",
            )

        tree = st.session_state.get("repo_tree")
        if refresh_tree or tree is None:
            with st.spinner(f"Indexing files for {repo['full_name']}..."):
                ok, files, err = fetch_repository_tree(repo_url, branch=branch, max_files=400)
            if ok and files is not None:
                st.session_state.repo_tree = files
                tree = files
                st.session_state.pop("repo_tree_error", None)
            else:
                st.session_state["repo_tree_error"] = err or "Failed to load repository file list."
                tree = []

        if st.session_state.get("repo_tree_error"):
            st.error(st.session_state["repo_tree_error"])
            st.stop()

        paths = [f["path"] for f in tree]
        if not paths:
            st.info("No files found in this repository.")
            st.stop()

        default_path = st.session_state.get("code_target_file")
        default_idx = paths.index(default_path) if (default_path in paths) else 0

        with t_col1:
            selected_file_path = st.selectbox(
                "Target repository file",
                options=paths,
                index=default_idx,
                key="code_file_selectbox",
            )
        st.session_state.code_target_file = selected_file_path
    else:
        custom_filename = st.text_input(
            "Filename (for language detection)",
            value="snippet.py",
            key="code_custom_filename",
        )
        custom_code_input = st.text_area(
            "Paste code to analyze",
            height=220,
            placeholder="Paste actual source code here...",
            key="code_custom_textarea",
        )
        selected_file_path = custom_filename.strip() or "snippet.py"

    run_btn = st.button(
        "Run static + AI analysis",
        type="primary",
        icon=":material/play_arrow:",
        key="run_code_analysis_btn",
    )

if run_btn:
    if mode == "Custom snippet" and (not custom_code_input or not custom_code_input.strip()):
        st.error("Paste code into the text area before running analysis.")
    else:
        with st.spinner(f"Analyzing {selected_file_path} with AST & {st.session_state.llm_model}..."):
            ok, data, err = run_code_analysis(
                repo_url=repo["url"] if (mode == "Repository file" and repo) else None,
                file_path=selected_file_path,
                branch=repo.get("default_branch") if (mode == "Repository file" and repo) else None,
                custom_code=custom_code_input if mode == "Custom snippet" else None,
                provider=st.session_state.llm_provider,
                model=st.session_state.llm_model,
                base_url=st.session_state.llm_base_url,
                temperature=float(st.session_state.llm_temperature),
                max_tokens=int(st.session_state.llm_max_tokens),
            )
        if ok and data:
            st.session_state.code_analysis_result = data
        else:
            st.error(err or "Code analysis failed.")

result = st.session_state.get("code_analysis_result")
if result:
    metrics = result.get("static_metrics", {}) or {}
    lang = metrics.get("language") or detect_language(result.get("file_path", ""))
    source_label = "GitHub repository" if result.get("source") == "github" else "Custom snippet"

    render_section_header(
        f"Telemetry · {result.get('file_path')}",
        f"{source_label} · {lang}",
        accent="emerald",
    )

    m1, m2, m3, m4, m5 = st.columns(5)
    with m1:
        render_kpi_card("Total lines", f"{metrics.get('total_lines', 0):,}", f"{metrics.get('non_empty_lines', 0):,} non-empty", "emerald")
    with m2:
        render_kpi_card("Functions", f"{metrics.get('functions', 0):,}", f"max {metrics.get('max_function_lines', 0)} lines", "emerald")
    with m3:
        render_kpi_card("Classes", f"{metrics.get('classes', 0):,}", "top-level & nested", "emerald")
    with m4:
        render_kpi_card("Imports", f"{metrics.get('imports', 0):,}", "module dependencies", "blue_violet")
    with m5:
        cx = metrics.get("estimated_complexity", 1)
        cx_accent = "emerald" if cx <= 10 else ("amber" if cx <= 20 else "red")
        render_kpi_card("Complexity", f"{cx:,}", "estimated cyclomatic", cx_accent)

    # Static AST / regex signals
    signals = metrics.get("static_signals") or []
    render_section_header("Static analysis signals", f"{len(signals)} finding(s)", accent="amber" if signals else "emerald")
    with st.container(border=True):
        if metrics.get("syntax_error"):
            st.error(f"Syntax error detected: {metrics['syntax_error']}")
        if signals:
            for sig in signals:
                render_signal_card(
                    severity=sig.get("severity", "low"),
                    sig_type=sig.get("type", "Notice"),
                    line=sig.get("line", "?"),
                    detail=sig.get("detail", ""),
                )
        else:
            st.html(
                f"{pill_html('Clean', accent='emerald')} "
                f"<span style='color:#A1ADA4;font-size:0.86rem;margin-left:6px;'>"
                f"No static AST or pattern warnings triggered for this file.</span>"
            )

    # AI Review Card (violet accent for AI-generated output)
    render_section_header(
        "AI code review",
        f"Powered by {result.get('provider', 'ollama').title()} · {result.get('model')}",
        accent="violet",
    )
    with st.container(border=True):
        st.markdown(result.get("analysis") or "_Empty response._")

    with st.expander("View analyzed source code", icon=":material/code:", expanded=False):
        st.code(
            result.get("content", ""),
            language=lang if lang != "text" else None,
            line_numbers=True,
        )
