"""RepoMind Page 8: Settings & System Configuration Centre."""
import streamlit as st

from frontend.utils.api_client import get_system_status, test_ollama
from frontend.utils.ui import (
    pill_html,
    render_hero_banner,
    render_section_header,
    render_service_card,
)

render_hero_banner(
    title="Settings",
    subtitle="Monitor live service health, manage your local Ollama model configuration, and validate your environment safely.",
    eyebrow="Configuration Centre",
    accent="emerald",
    right_badge=f"{st.session_state.llm_provider.upper()} · {st.session_state.llm_model}",
    right_accent="violet",
)

# Service Health Grid
col_h1, col_h2 = st.columns([5, 1], vertical_alignment="center")
with col_h1:
    render_section_header("Service health", "Live connectivity checks", accent="emerald")
with col_h2:
    refresh_status = st.button(
        "Refresh",
        icon=":material/refresh:",
        width="stretch",
        key="settings_refresh_status",
    )

if refresh_status or "settings_last_status" not in st.session_state:
    with st.spinner("Checking backend, database, GitHub auth, Ollama, and MCP server..."):
        ok, status_data, err = get_system_status()
    st.session_state["settings_last_status"] = status_data if ok else None
    st.session_state["settings_status_error"] = None if ok else (err or "Could not reach backend.")

status_data = st.session_state.get("settings_last_status")
status_err = st.session_state.get("settings_status_error")

if status_err:
    st.error(status_err, icon=":material/error:")
elif status_data:
    b_ok = status_data.get("backend", {}).get("reachable", False)
    db_ok = status_data.get("database", {}).get("connected", False)
    gh_info = status_data.get("github", {})
    ol_info = status_data.get("ollama", {})
    mcp_info = status_data.get("mcp_server", {})

    s1, s2, s3, s4, s5 = st.columns(5)
    with s1:
        render_service_card("FastAPI Backend", "Online" if b_ok else "Offline", "Port 8000", "emerald" if b_ok else "red")
    with s2:
        render_service_card("SQLite Database", "Connected" if db_ok else "Unavailable", "aiosqlite", "emerald" if db_ok else "red")
    with s3:
        if gh_info.get("authenticated"):
            render_service_card("GitHub Auth", "Authenticated", f"@{gh_info.get('username')}", "emerald")
        elif gh_info.get("token_configured"):
            gh_error = str(gh_info.get("error") or "GitHub authentication check did not complete.")
            gh_error_lower = gh_error.lower()
            if "invalid" in gh_error_lower or "401" in gh_error_lower:
                render_service_card("GitHub Auth", "Invalid token", "Check token in .env", "red")
            elif "rate limit" in gh_error_lower:
                render_service_card("GitHub Auth", "Rate limited", "Try again later", "amber")
            elif "proxyerror" in gh_error_lower or "proxy" in gh_error_lower:
                render_service_card("GitHub Auth", "Proxy unavailable", "Check process proxy settings", "amber")
            else:
                render_service_card("GitHub Auth", "Check unavailable", "GitHub request failed", "amber")
        else:
            render_service_card("GitHub Auth", "Public only", "No token set", "amber")
    with s4:
        if ol_info.get("reachable") and ol_info.get("model_available"):
            render_service_card("Ollama LLM", "Ready", str(ol_info.get("expected_model")), "violet")
        elif ol_info.get("reachable"):
            render_service_card("Ollama LLM", "Model missing", f"Pull {ol_info.get('expected_model')}", "amber")
        else:
            render_service_card("Ollama LLM", "Offline", "Port 11434", "red")
    with s5:
        if mcp_info.get("reachable"):
            details = mcp_info.get("details") or {}
            render_service_card("MCP Server", "Online", f"{details.get('tools_count', 0)} tools · 8080", "emerald")
        else:
            render_service_card("MCP Server", "Offline", "Port 8080", "amber")

    if gh_info.get("token_configured") and gh_info.get("error"):
        with st.expander("GitHub connectivity details"):
            st.code(str(gh_info["error"]), language="text")

    if gh_info.get("rate_limit_remaining") is not None:
        st.caption(
            f"GitHub core API quota remaining: **{gh_info['rate_limit_remaining']:,}** / {gh_info.get('rate_limit_total'):,}"
        )

# LLM Configuration Form
render_section_header("LLM configuration", "Local Ollama default — no paid API keys needed", accent="violet")
with st.container(border=True):
    with st.form("settings_llm_form"):
        c1, c2 = st.columns(2)
        with c1:
            provider = st.selectbox(
                "Active provider",
                options=["ollama", "openai", "anthropic", "custom"],
                index=["ollama", "openai", "anthropic", "custom"].index(
                    st.session_state.llm_provider
                    if st.session_state.llm_provider in ("ollama", "openai", "anthropic", "custom")
                    else "ollama"
                ),
                format_func=lambda x: {
                    "ollama": "Ollama (local, recommended)",
                    "openai": "OpenAI (requires API key in .env)",
                    "anthropic": "Anthropic (requires API key in .env)",
                    "custom": "Custom OpenAI-compatible endpoint",
                }[x],
            )
            model = st.text_input("Model name", value=st.session_state.llm_model)
            base_url = st.text_input("Base URL", value=st.session_state.llm_base_url)
        with c2:
            st.text_input(
                "API key",
                value="",
                disabled=True,
                placeholder="Not required for local Ollama (managed via .env)",
                help="Secrets are never displayed or edited in the browser.",
            )
            temperature = st.slider(
                "Temperature",
                min_value=0.0,
                max_value=1.0,
                value=float(st.session_state.llm_temperature),
                step=0.05,
            )
            max_tokens = st.number_input(
                "Max response tokens",
                min_value=128,
                max_value=8192,
                value=int(st.session_state.llm_max_tokens),
                step=128,
            )

        save_llm = st.form_submit_button("Apply session settings", type="primary")
        if save_llm:
            st.session_state.llm_provider = provider
            st.session_state.llm_model = model.strip() or "qwen2.5:3b"
            st.session_state.llm_base_url = base_url.strip().rstrip("/") or "http://localhost:11434"
            st.session_state.llm_temperature = float(temperature)
            st.session_state.llm_max_tokens = int(max_tokens)
            st.success("Session LLM settings updated.")

# Ollama Connection Tester
render_section_header("Ollama diagnostics", "Verify local model availability", accent="violet")
with st.container(border=True):
    tc1, tc2 = st.columns(2)
    with tc1:
        check_models = st.button(
            "Check server & installed models",
            icon=":material/bolt:",
            width="stretch",
            key="settings_ollama_check",
        )
    with tc2:
        send_probe = st.button(
            "Send live test prompt to model",
            type="primary",
            icon=":material/play_arrow:",
            width="stretch",
            key="settings_ollama_probe",
        )

    if check_models or send_probe:
        with st.spinner("Testing Ollama connection..."):
            ok, data, err = test_ollama(
                base_url=st.session_state.llm_base_url,
                model=st.session_state.llm_model,
                send_probe=send_probe,
            )
        if not ok or not data:
            st.error(err or "Failed to test Ollama via backend.")
        else:
            st.session_state["settings_ollama_result"] = data

    ol_res = st.session_state.get("settings_ollama_result")
    if ol_res:
        if ol_res.get("reachable") and ol_res.get("model_available"):
            st.success(
                f"Ollama reachable at `{ol_res.get('base_url')}` and model `{ol_res.get('expected_model')}` is ready."
            )
        elif ol_res.get("reachable"):
            st.warning(ol_res.get("error") or "Server reachable, but selected model is missing.")
        else:
            st.error(ol_res.get("error") or "Ollama server is not reachable.")

        if ol_res.get("installed_models"):
            st.caption("Installed models: " + ", ".join(f"`{m}`" for m in ol_res["installed_models"]))
        if ol_res.get("probe_response"):
            st.info(f"Live model response: **{ol_res['probe_response']}**")
        if ol_res.get("probe_error"):
            st.error(f"Probe failed: {ol_res['probe_error']}")

# Validation checklist
if status_data and status_data.get("config"):
    cfg = status_data["config"]
    render_section_header("Configuration validation", "Secrets remain hidden", accent="emerald")
    checks = [
        ("`.env` file detected", bool(cfg.get("env_file_exists"))),
        ("GitHub token configured in `.env`", bool(cfg.get("github_token_configured"))),
        ("Active provider is local Ollama", cfg.get("llm_provider") == "ollama"),
        ("Configured model is `qwen2.5:3b`", cfg.get("llm_model") == "qwen2.5:3b"),
        ("Ollama server reachable", bool(status_data.get("ollama", {}).get("reachable"))),
        ("FastAPI backend healthy", bool(status_data.get("backend", {}).get("reachable"))),
        ("SQLite database connected", bool(status_data.get("database", {}).get("connected"))),
        ("MCP server running", bool(status_data.get("mcp_server", {}).get("reachable"))),
    ]
    with st.container(border=True):
        cols = st.columns(2)
        for idx, (label, passed) in enumerate(checks):
            with cols[idx % 2]:
                badge = pill_html("OK", accent="emerald", dot=True) if passed else pill_html("CHECK", accent="amber", dot=True)
                st.html(
                    f"<div style='display:flex;align-items:center;gap:10px;padding:6px 0;font-size:0.86rem;color:#F0F5F1;'>"
                    f"{badge}<span>{label.replace('`', '')}</span></div>"
                )
