"""RepoMind Page 2: Repository Explorer (IDE-Inspired GitHub Browser)."""
import streamlit as st

from frontend.utils.api_client import fetch_repository_file, fetch_repository_files
from frontend.utils.state import get_connected_repo, render_empty_repo_state
from frontend.utils.ui import (
    file_type_tag,
    render_hero_banner,
    render_meta_strip,
    render_section_header,
)
from mcp_server.tools.analysis_tools import detect_language

repo = get_connected_repo()

render_hero_banner(
    title="Repository Explorer",
    subtitle="Browse live directory hierarchies and inspect syntax-highlighted source files directly from GitHub.",
    eyebrow="IDE Browser",
    accent="emerald",
    repo_name=repo["full_name"] if repo else None,
)

if not repo:
    render_empty_repo_state(
        "Repository Explorer",
        "Connect a GitHub repository to navigate folders, inspect live source files, "
        "and open any file directly in the Code Analyzer.",
        accent="emerald",
    )
    st.stop()

repo_url = repo["url"]
branch = repo.get("default_branch")
current_path = st.session_state.get("explorer_path", "")
directory_cache = st.session_state.explorer_directory_cache
directory_cache_key = f"{repo['full_name']}|{branch or ''}|{current_path}"

# Breadcrumb & toolbar
nav_cols = st.columns([1, 5, 1], vertical_alignment="center")
with nav_cols[0]:
    if st.button(
        "Up",
        icon=":material/arrow_back:",
        disabled=(current_path == ""),
        width="stretch",
        key="explorer_up_btn",
    ):
        parts = current_path.split("/") if current_path else []
        st.session_state.explorer_path = "/".join(parts[:-1])
        st.rerun()
with nav_cols[1]:
    crumbs = [repo["full_name"]] + ([p for p in current_path.split("/") if p] if current_path else [])
    crumb_pairs = [("Path", " / ".join(crumbs)), ("Branch", branch or "main")]
    render_meta_strip(crumb_pairs)
with nav_cols[2]:
    if st.button("Refresh", icon=":material/refresh:", width="stretch", key="explorer_refresh_btn"):
        directory_cache.pop(directory_cache_key, None)
        st.session_state.explorer_file_data = None
        st.rerun()

items = directory_cache.get(directory_cache_key)
if items is None:
    with st.spinner(f"Loading directory '{current_path or '/'}'..."):
        ok, items, err = fetch_repository_files(repo_url, path=current_path, branch=branch)

    if not ok or items is None:
        st.error(err or "Failed to load directory contents.")
        st.stop()
    directory_cache[directory_cache_key] = items

left_col, right_col = st.columns([2, 3.2])

with left_col:
    render_section_header("Explorer tree", f"{len(items)} item(s)", accent="emerald")
    with st.container(border=True):
        if not items:
            st.caption("This directory is empty.")
        else:
            for item in items:
                is_dir = item["type"] == "dir"
                icon = ":material/folder:" if is_dir else ":material/description:"
                is_selected = (not is_dir) and (st.session_state.get("explorer_selected_file") == item["path"])
                if is_dir:
                    label = f"{item['name']}/"
                else:
                    tag = file_type_tag(item["name"])
                    label = f"{item['name']}  ·  {tag}  ({item['size']:,} B)"
                if st.button(
                    label,
                    key=f"exp_item_{item['path']}",
                    icon=icon,
                    type="primary" if is_selected else "secondary",
                    width="stretch",
                ):
                    if is_dir:
                        st.session_state.explorer_path = item["path"]
                        st.rerun()
                    else:
                        st.session_state.explorer_selected_file = item["path"]
                        with st.spinner(f"Reading {item['name']}..."):
                            f_ok, f_data, f_err = fetch_repository_file(
                                repo_url, file_path=item["path"], branch=branch
                            )
                        if f_ok and f_data:
                            st.session_state.explorer_file_data = f_data
                            st.session_state.pop("explorer_file_error", None)
                        else:
                            st.session_state.explorer_file_data = None
                            st.session_state["explorer_file_error"] = f_err or "Could not load file."
                        st.rerun()

with right_col:
    render_section_header("Source viewer", "Syntax-highlighted preview", accent="emerald")
    with st.container(border=True):
        file_err = st.session_state.get("explorer_file_error")
        file_data = st.session_state.get("explorer_file_data")

        if file_err:
            st.error(file_err)
        elif file_data:
            lang = detect_language(file_data["path"])
            meta_col, btn_col = st.columns([3, 2], vertical_alignment="center")
            with meta_col:
                st.markdown(f"**`{file_data['path']}`**")
                render_meta_strip(
                    [
                        ("Lines", f"{file_data.get('line_count', 0):,}"),
                        ("Size", f"{file_data.get('size', 0):,} B"),
                        ("Language", lang),
                    ]
                )
            with btn_col:
                b1, b2 = st.columns(2)
                with b1:
                    if st.button(
                        "Analyze",
                        icon=":material/code:",
                        type="primary",
                        width="stretch",
                        key="explorer_send_to_analyzer",
                    ):
                        st.session_state.code_target_file = file_data["path"]
                        st.session_state.code_analysis_result = None
                        st.switch_page("app_pages/code_analyzer.py")
                with b2:
                    st.download_button(
                        "Download",
                        data=file_data["content"],
                        file_name=file_data["name"],
                        mime="text/plain",
                        width="stretch",
                        key="explorer_download_btn",
                    )

            st.code(file_data["content"], language=lang if lang != "text" else None, line_numbers=True)
        else:
            st.info("Select any file from the explorer panel to inspect its live source code.")
