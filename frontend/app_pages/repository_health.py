"""RepoMind Page 7: Repository Health (Transparent Real GitHub Scoring)."""
import streamlit as st

from frontend.utils.api_client import fetch_health_report
from frontend.utils.charts import make_health_breakdown_chart, make_health_gauge
from frontend.utils.state import get_connected_repo, render_empty_repo_state
from frontend.utils.ui import (
    pill_html,
    render_hero_banner,
    render_progress_bar,
    render_section_header,
)

repo = get_connected_repo()

render_hero_banner(
    title="Repository Health",
    subtitle="Transparent, deterministic health scoring calculated strictly from live GitHub activity, collaboration, and documentation data.",
    eyebrow="Health Telemetry",
    accent="emerald",
    repo_name=repo["full_name"] if repo else None,
)

if not repo:
    render_empty_repo_state(
        "Repository Health",
        "Connect a GitHub repository to evaluate commit activity, issue resolution, PR flow, "
        "documentation availability, maintenance cadence, and contributors.",
        accent="emerald",
    )
    st.stop()

repo_url = repo["url"]

top_l, top_r = st.columns([5, 1], vertical_alignment="center")
with top_l:
    st.caption(f"Live assessment for **`{repo['full_name']}`** — unavailable metrics are excluded rather than estimated.")
with top_r:
    refresh = st.button(
        "Recalculate",
        type="primary",
        icon=":material/refresh:",
        width="stretch",
        key="health_recalc_btn",
    )

report = st.session_state.get("health_report")
if refresh or not report or (report.get("repository_info", {}).get("full_name") != repo["full_name"]):
    with st.spinner(f"Calculating health metrics for {repo['full_name']}..."):
        ok, data, err = fetch_health_report(repo_url)
    if not ok or not data:
        st.error(err or "Failed to calculate repository health report.")
        st.stop()
    st.session_state.health_report = data
    report = data

health = report.get("health", {})
metrics = health.get("metrics", [])
overall = health.get("overall_score", 0.0)
recommendations = health.get("recommendations", [])
facts = health.get("raw_facts", {})

# Summary visual row
c1, c2 = st.columns([1.1, 2])
with c1:
    with st.container(border=True):
        st.plotly_chart(
            make_health_gauge(float(overall)),
            width="stretch",
            alt=f"Overall repository health score gauge showing {overall:.1f} out of 100",
            key="health_page_gauge",
        )
        cov_accent = "emerald" if health.get("available_weight_percent", 0) == 100 else "amber"
        cov_pct = health.get("available_weight_percent", 0)
        st.html(
            f"<div style='text-align:center;'>"
            f"{pill_html(f'Coverage: {cov_pct}%', accent=cov_accent)}"
            f"</div>"
        )
with c2:
    with st.container(border=True):
        st.plotly_chart(
            make_health_breakdown_chart(metrics),
            width="stretch",
            alt="Horizontal bar chart of repository health scores by dimension",
            key="health_page_breakdown",
        )

# 6 Dimension cards
render_section_header("Metric breakdown", "Weighted dimensions", accent="emerald")
row1 = st.columns(3)
row2 = st.columns(3)
for col, m in zip(row1 + row2, metrics):
    with col:
        score_val = m.get("score")
        accent = "muted" if score_val is None else ("emerald" if score_val >= 75 else ("amber" if score_val >= 50 else "red"))
        with st.container(border=True):
            weight_badge = pill_html(f"{m['weight']}% weight", accent=accent, dot=False)
            st.html(
                f"<div style='display:flex;justify-content:space-between;align-items:center;'>"
                f"<span style='font-size:0.86rem;font-weight:600;color:#F0F5F1;'>{m['name']}</span>"
                f"{weight_badge}"
                f"</div>"
            )
            st.metric(
                label=m["name"],
                value=f"{score_val:.1f}/100" if score_val is not None else "N/A",
                label_visibility="collapsed",
            )
            render_progress_bar(score_val, accent=accent)
            st.caption(m.get("detail", ""))

# Actionable recommendations
render_section_header("Recommendations", "Derived strictly from observed gaps", accent="violet")
with st.container(border=True):
    for rec in recommendations:
        st.markdown(f"- {rec}")

with st.expander("How this health score is calculated", icon=":material/info:"):
    st.write(health.get("formula_explanation", ""))
    st.markdown("**Observed facts from GitHub API:**")
    st.json(facts)
    if health.get("generated_at"):
        st.caption(f"Calculated at: {health['generated_at']}")
