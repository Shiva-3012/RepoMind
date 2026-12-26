"""Reusable Plotly charts matching RepoMind's obsidian, emerald & violet design system."""
from typing import Dict, List

import plotly.graph_objects as go

TEXT_PRIMARY = "#F0F5F1"
TEXT_SECONDARY = "#A1ADA4"
TEXT_MUTED = "#96A39A"
GRID_COLOR = "#223128"
BORDER_COLOR = "#293A30"
EMERALD = "#42C982"
EMERALD_SOFT = "#78D9A2"
VIOLET = "#9275F5"
VIOLET_SOFT = "#B6A3FF"
AMBER = "#E9B65C"
ERROR = "#EF7373"
BLUE_VIOLET = "#6FA8DC"

PALETTE = [EMERALD, VIOLET, BLUE_VIOLET, AMBER, EMERALD_SOFT, VIOLET_SOFT, ERROR]


def _base_layout(title: str, height: int = 310) -> Dict:
    return dict(
        title=dict(
            text=title,
            font=dict(color=TEXT_PRIMARY, size=14, family="Inter, sans-serif"),
            x=0.02,
            y=0.95,
        ),
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        font=dict(color=TEXT_SECONDARY, family="Inter, sans-serif", size=12),
        height=height,
        margin=dict(l=20, r=20, t=48, b=26),
        hoverlabel=dict(
            bgcolor="#121A16",
            bordercolor="#293A30",
            font=dict(color=TEXT_PRIMARY, size=12, family="Inter, sans-serif"),
        ),
    )


def make_language_donut(languages: Dict[str, int]) -> go.Figure:
    clean_langs = {
        k: int(v)
        for k, v in (languages or {}).items()
        if isinstance(v, (int, float)) and not isinstance(v, bool) and v > 0
    }
    sorted_items = sorted(clean_langs.items(), key=lambda x: x[1], reverse=True)
    labels = [k for k, _ in sorted_items[:6]]
    values = [v for _, v in sorted_items[:6]]
    if len(sorted_items) > 6:
        other_sum = sum(v for _, v in sorted_items[6:])
        labels.append("Other")
        values.append(other_sum)

    total_langs = len(clean_langs)
    fig = go.Figure(
        go.Pie(
            labels=labels,
            values=values,
            hole=0.64,
            sort=False,
            marker=dict(colors=PALETTE[: len(labels)], line=dict(color="#17221C", width=2)),
            textinfo="label+percent",
            textposition="outside",
            textfont=dict(color=TEXT_SECONDARY, size=11),
            hovertemplate="<b>%{label}</b><br>%{percent} (%{value:,} bytes)<extra></extra>",
        )
    )
    fig.update_layout(
        **_base_layout("Language distribution", height=320),
        showlegend=False,
        annotations=[
            dict(
                text=f"<b>{total_langs}</b><br><span style='font-size:10px;color:{TEXT_MUTED}'>languages</span>",
                x=0.5,
                y=0.5,
                font=dict(size=18, color=TEXT_PRIMARY),
                showarrow=False,
            )
        ],
    )
    return fig


def make_commits_bar_chart(commits_by_date: Dict[str, int]) -> go.Figure:
    dates = list(commits_by_date.keys())
    counts = [commits_by_date[d] for d in dates]
    fig = go.Figure(
        go.Bar(
            x=dates,
            y=counts,
            marker=dict(color=EMERALD, line=dict(color=EMERALD_SOFT, width=0.5)),
            hovertemplate="<b>%{x}</b><br>%{y} commit(s)<extra></extra>",
        )
    )
    fig.update_layout(
        **_base_layout("Commit activity (recent sample)", height=320),
        xaxis=dict(gridcolor="rgba(0,0,0,0)", linecolor=BORDER_COLOR, tickangle=-30, tickfont=dict(size=10)),
        yaxis=dict(gridcolor=GRID_COLOR, linecolor=BORDER_COLOR, dtick=1, zerolinecolor=BORDER_COLOR),
        bargap=0.32,
    )
    return fig


def make_issue_stats_chart(open_issues: int, closed_issues: int) -> go.Figure:
    fig = go.Figure(
        go.Bar(
            x=["Open", "Closed"],
            y=[open_issues, closed_issues],
            marker=dict(color=[AMBER, EMERALD]),
            text=[f"{open_issues:,}", f"{closed_issues:,}"],
            textposition="outside",
            textfont=dict(color=TEXT_PRIMARY, size=12),
            hovertemplate="<b>%{x} issues</b>: %{y:,}<extra></extra>",
        )
    )
    max_y = max(open_issues, closed_issues, 1) * 1.24
    fig.update_layout(
        **_base_layout("Issue statistics", height=290),
        xaxis=dict(gridcolor="rgba(0,0,0,0)", linecolor=BORDER_COLOR),
        yaxis=dict(range=[0, max_y], gridcolor=GRID_COLOR, linecolor=BORDER_COLOR),
        bargap=0.45,
    )
    return fig


def make_pr_activity_chart(open_prs: int, merged_prs: int, closed_prs: int) -> go.Figure:
    unmerged_closed = max(0, closed_prs - merged_prs) if closed_prs >= merged_prs else 0
    labels = ["Open", "Merged", "Closed"]
    values = [open_prs, merged_prs, unmerged_closed]
    colors = [BLUE_VIOLET, VIOLET, "#96A39A"]
    fig = go.Figure(
        go.Bar(
            x=labels,
            y=values,
            marker=dict(color=colors),
            text=[f"{v:,}" for v in values],
            textposition="outside",
            textfont=dict(color=TEXT_PRIMARY, size=12),
            hovertemplate="<b>%{x} PRs</b>: %{y:,}<extra></extra>",
        )
    )
    max_y = max(values + [1]) * 1.24
    fig.update_layout(
        **_base_layout("Pull request activity", height=290),
        xaxis=dict(gridcolor="rgba(0,0,0,0)", linecolor=BORDER_COLOR),
        yaxis=dict(range=[0, max_y], gridcolor=GRID_COLOR, linecolor=BORDER_COLOR),
        bargap=0.42,
    )
    return fig


def make_health_gauge(score: float, title: str = "Overall repository health") -> go.Figure:
    bar_color = EMERALD if score >= 75 else (AMBER if score >= 50 else ERROR)
    fig = go.Figure(
        go.Indicator(
            mode="gauge+number",
            value=score,
            number=dict(suffix="/100", font=dict(color=TEXT_PRIMARY, size=34, family="JetBrains Mono, monospace")),
            title=dict(text=title, font=dict(color=TEXT_SECONDARY, size=12, family="Inter, sans-serif")),
            gauge=dict(
                axis=dict(range=[0, 100], tickcolor=TEXT_MUTED, tickfont=dict(size=10), dtick=25),
                bar=dict(color=bar_color, thickness=0.34),
                bgcolor="#121A16",
                borderwidth=1,
                bordercolor=BORDER_COLOR,
                steps=[
                    dict(range=[0, 50], color="#26191A"),
                    dict(range=[50, 75], color="#262116"),
                    dict(range=[75, 100], color="#152A20"),
                ],
            ),
        )
    )
    fig.update_layout(**_base_layout("", height=265))
    return fig


def make_health_breakdown_chart(metrics: List[Dict]) -> go.Figure:
    valid = [m for m in metrics if m.get("score") is not None]
    names = [m["name"] for m in valid][::-1]
    scores = [m["score"] for m in valid][::-1]
    colors = [EMERALD if s >= 75 else (AMBER if s >= 50 else ERROR) for s in scores]

    fig = go.Figure(
        go.Bar(
            x=scores,
            y=names,
            orientation="h",
            marker=dict(color=colors),
            text=[f"{s:.0f}/100" for s in scores],
            textposition="outside",
            textfont=dict(color=TEXT_PRIMARY, size=11, family="JetBrains Mono, monospace"),
            hovertemplate="<b>%{y}</b>: %{x:.1f}/100<extra></extra>",
        )
    )
    fig.update_layout(
        **_base_layout("Health score by dimension", height=300),
        xaxis=dict(range=[0, 118], gridcolor=GRID_COLOR, linecolor=BORDER_COLOR),
        yaxis=dict(gridcolor="rgba(0,0,0,0)"),
        bargap=0.34,
    )
    return fig
