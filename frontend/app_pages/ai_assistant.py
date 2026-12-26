"""RepoMind Page 2: AI Assistant (Real Ollama qwen2.5:3b Chat)."""
import streamlit as st

from frontend.utils.api_client import fetch_repository_overview, send_chat
from frontend.utils.state import get_connected_repo
from frontend.utils.ui import render_hero_banner, render_section_header

repo = get_connected_repo()

model_badge = f"Powered by {st.session_state.llm_provider.title()} · {st.session_state.llm_model}"
render_hero_banner(
    title="AI Assistant",
    subtitle=(
        "Ask architecture questions, explore modules, and reason over live GitHub metadata "
        "using your local private language model."
    ),
    eyebrow="AI Intelligence",
    accent="violet",
    right_badge=model_badge,
    right_accent="violet",
)

# Compact control strip
c1, c2, c3 = st.columns([2.5, 2.5, 1.2], vertical_alignment="center")
with c1:
    if repo:
        st.caption(f"Repository context target: **`{repo['full_name']}`**")
    else:
        st.caption("General assistant mode — connect a repository for codebase-aware replies.")
with c2:
    include_context = st.toggle(
        "Attach live repository context",
        value=bool(repo),
        disabled=not bool(repo),
        key="assistant_include_context",
    )
with c3:
    if st.button(
        "New chat",
        icon=":material/delete:",
        width="stretch",
        key="assistant_clear_chat",
    ):
        st.session_state.chat_messages = []
        st.session_state.chat_session_id = None
        st.rerun()

# Build grounded repository context when connected and enabled
repo_context = None
if repo and include_context:
    overview = st.session_state.get("repo_overview")
    if not overview or (overview.get("repository_info", {}).get("full_name") != repo["full_name"]):
        with st.spinner("Preparing repository context..."):
            ok, data, _ = fetch_repository_overview(repo["url"])
            if ok and data:
                st.session_state.repo_overview = data
                overview = data
    if overview:
        repo_context = {
            "repository_info": overview.get("repository_info"),
            "languages": overview.get("languages"),
            "root_files": overview.get("root_files"),
            "recent_commits": (overview.get("recent_commits") or [])[:10],
            "counts": overview.get("counts"),
            "readme_excerpt": (overview.get("readme") or {}).get("excerpt", ""),
        }
    else:
        repo_context = {
            "repository_info": repo,
            "languages": repo.get("languages", {}),
            "root_files": repo.get("root_files", []),
        }
    with st.expander(f"Inspect attached context ({repo['full_name']})", icon=":material/info:"):
        st.caption(
            f"Root entries: **{len(repo_context.get('root_files') or [])}**  ·  "
            f"Languages: **{', '.join((repo_context.get('languages') or {}).keys()) or 'None'}**  ·  "
            f"Recent commits: **{len(repo_context.get('recent_commits') or [])}**"
        )

# Conversation canvas
selected_suggestion = None
if not st.session_state.chat_messages:
    render_section_header("Suggested prompts", "Click any prompt to start", accent="violet")
    suggestions = (
        [
            "What does this repository do?",
            "Explain the project structure and main files.",
            "What languages and recent changes stand out here?",
            "How can I improve documentation or maintenance?",
        ]
        if repo
        else [
            "How should I structure a FastAPI + Streamlit app cleanly?",
            "What should I check first during a pull request review?",
            "How are GitHub repository health metrics calculated?",
        ]
    )
    selected_suggestion = st.pills(
        "Quick prompts",
        suggestions,
        label_visibility="collapsed",
        key="assistant_quick_pills",
    )
else:
    for idx, msg in enumerate(st.session_state.chat_messages):
        is_user = msg["role"] == "user"
        avatar = ":material/person:" if is_user else ":material/auto_awesome:"
        with st.chat_message(msg["role"], avatar=avatar):
            if not is_user:
                label_col, copy_col = st.columns([5, 1], vertical_alignment="center")
                with label_col:
                    model_tag = msg.get("model") or st.session_state.llm_model
                    st.caption(f"RepoMind AI · `{model_tag}`")
                with copy_col:
                    with st.popover("Copy", icon=":material/content_copy:"):
                        st.caption("Click the copy button on the code block below:")
                        st.code(msg["content"], language="markdown")
            st.markdown(msg["content"])

# Chat input bar
prompt = st.chat_input(
    f"Ask about {repo['full_name']}..." if repo else "Ask RepoMind a question..."
)
effective_prompt = prompt or selected_suggestion

if effective_prompt:
    st.session_state.chat_messages.append({"role": "user", "content": effective_prompt})
    with st.chat_message("user", avatar=":material/person:"):
        st.markdown(effective_prompt)

    with st.chat_message("assistant", avatar=":material/auto_awesome:"):
        with st.spinner(f"Thinking with {st.session_state.llm_model}..."):
            ok, data, err = send_chat(
                message=effective_prompt,
                history=st.session_state.chat_messages[:-1],
                repo_url=repo["url"] if repo else None,
                repo_context=repo_context,
                session_id=st.session_state.get("chat_session_id"),
                provider=st.session_state.llm_provider,
                model=st.session_state.llm_model,
                base_url=st.session_state.llm_base_url,
                temperature=float(st.session_state.llm_temperature),
                max_tokens=int(st.session_state.llm_max_tokens),
            )
        if ok and data:
            reply = data.get("response") or "(Model returned an empty response.)"
            st.markdown(reply)
            if data.get("session_id"):
                st.session_state.chat_session_id = data["session_id"]
            st.session_state.chat_messages.append(
                {
                    "role": "assistant",
                    "content": reply,
                    "model": data.get("model"),
                }
            )
            st.rerun()
        else:
            error_msg = err or "Failed to get a response from Ollama."
            st.error(error_msg, icon=":material/error:")
            st.session_state.chat_messages.append(
                {
                    "role": "assistant",
                    "content": f"Error: {error_msg}",
                    "model": None,
                }
            )
