"""Reusable premium UI components and design system tokens for RepoMind."""
import html
from typing import Dict, Optional, Tuple

import streamlit as st

# Design System Tokens
BG_MAIN = "#0D1210"
BG_SIDEBAR = "#121A16"
BG_CARD = "#17221C"
BG_ELEVATED = "#1D2C23"
BORDER = "#293A30"
TEXT_PRIMARY = "#F0F5F1"
TEXT_SECONDARY = "#A1ADA4"
TEXT_MUTED = "#96A39A"
EMERALD = "#42C982"
EMERALD_SOFT = "#78D9A2"
VIOLET = "#9275F5"
VIOLET_SOFT = "#B6A3FF"
AMBER = "#E9B65C"
BLUE_VIOLET = "#7E9EF7"
SUCCESS = "#36C982"
WARNING = "#E9B65C"
ERROR = "#EF7373"

ACCENT_MAP: Dict[str, Tuple[str, str, str]] = {
    # key: (accent_hex, soft_text_hex, subtle_bg_rgba)
    "emerald": (EMERALD, EMERALD_SOFT, "rgba(66, 201, 130, 0.10)"),
    "violet": (VIOLET, VIOLET_SOFT, "rgba(146, 117, 245, 0.12)"),
    "amber": (AMBER, "#F2CE8A", "rgba(233, 182, 92, 0.12)"),
    "blue_violet": (BLUE_VIOLET, "#B6C8FF", "rgba(126, 158, 247, 0.12)"),
    "red": (ERROR, "#F5A0A0", "rgba(239, 115, 115, 0.12)"),
    "muted": (TEXT_MUTED, TEXT_SECONDARY, "rgba(113, 128, 119, 0.14)"),
}


def inject_design_system() -> None:
    """Inject restrained CSS for premium SaaS layout, typography, cards, and subtle transitions."""
    st.html(
        """
        <style>
        /* ---- Subtle App Canvas ---- */
        [data-testid="stAppViewContainer"] {
            background:
                radial-gradient(900px 420px at 88% -8%, rgba(146, 117, 245, 0.055), transparent 60%),
                radial-gradient(800px 400px at 12% -10%, rgba(66, 201, 130, 0.05), transparent 58%),
                #0D1210;
        }
        [data-testid="stSidebar"] {
            background-color: #121A16;
            border-right: 1px solid #293A30;
        }
        /* Keep Streamlit's native main and sidebar scroll containers intact. */
        [data-testid="stAppViewContainer"], [data-testid="stSidebar"] {
            color: #F0F5F1;
        }
        [data-testid="stWidgetLabel"] *,
        .stButton > button, .stDownloadButton > button,
        .stFormSubmitButton > button, .stLinkButton > a {
            color: #F0F5F1;
        }
        [data-testid="stCaptionContainer"] p {
            color: #A1ADA4 !important;
        }
        input::placeholder, textarea::placeholder {
            color: #A1ADA4 !important;
            opacity: 1;
        }
        [data-testid="stAlert"] {
            color: #F0F5F1;
        }

        /* ---- Typography & Hierarchy ---- */
        h1, h2, h3, h4 {
            letter-spacing: -0.02em;
            color: #F0F5F1;
        }
        [data-testid="stSidebarNav"] span {
            font-size: 0.88rem;
            font-weight: 500;
        }
        [data-testid="stSidebarNavSeparator"] {
            border-color: #293A30 !important;
        }
        [data-testid="stSidebarNav"] [data-testid="stSidebarNavSectionHeader"] {
            font-size: 0.68rem !important;
            font-weight: 600 !important;
            letter-spacing: 0.09em !important;
            text-transform: uppercase !important;
            color: #96A39A !important;
            padding-top: 0.85rem !important;
        }
        [data-testid="stSidebarNavLink"] {
            border-radius: 8px !important;
            margin: 2px 0 !important;
            transition: background-color 0.16s ease, border-color 0.16s ease !important;
            border: 1px solid transparent !important;
        }
        [data-testid="stSidebarNavLink"]:hover {
            background-color: #17221C !important;
            border-color: #293A30 !important;
        }
        [data-testid="stSidebarNavLink"][aria-current="page"] {
            background: linear-gradient(90deg, rgba(66, 201, 130, 0.16), rgba(66, 201, 130, 0.04)) !important;
            border-color: rgba(66, 201, 130, 0.30) !important;
            color: #F0F5F1 !important;
        }

        /* ---- Buttons & Inputs ---- */
        .stButton > button, .stDownloadButton > button, .stFormSubmitButton > button, .stLinkButton > a {
            border-radius: 8px !important;
            font-weight: 500 !important;
            transition: background-color 0.15s ease, border-color 0.15s ease, transform 0.12s ease !important;
        }
        .stButton > button:hover, .stDownloadButton > button:hover, .stFormSubmitButton > button:hover {
            border-color: #42C982 !important;
        }
        .stButton > button[kind="secondary"] {
            background-color: #17221C !important;
            border: 1px solid #293A30 !important;
            color: #F0F5F1 !important;
        }
        .stButton > button[kind="secondary"]:hover {
            background-color: #1D2C23 !important;
            border-color: #3A5444 !important;
        }

        /* ---- Bordered Containers & Expanders ---- */
        [data-testid="stVerticalBlockBorderWrapper"] {
            background-color: #17221C;
            border: 1px solid #293A30 !important;
            border-radius: 12px !important;
            box-shadow: 0 2px 10px rgba(0, 0, 0, 0.22);
        }
        [data-testid="stExpander"] {
            background-color: #17221C;
            border: 1px solid #293A30 !important;
            border-radius: 10px !important;
        }

        /* ---- Chat Messages ---- */
        [data-testid="stChatMessage"] {
            background-color: #17221C;
            border: 1px solid #293A30;
            border-radius: 12px;
            padding: 1rem 1.15rem;
            margin-bottom: 0.65rem;
        }

        /* ---- Custom RepoMind Components ---- */
        .rm-brand {
            display: flex;
            align-items: center;
            gap: 11px;
            padding: 4px 2px 12px 2px;
            margin-bottom: 6px;
            border-bottom: 1px solid #293A30;
        }
        .rm-brand-name {
            font-size: 1.12rem;
            font-weight: 700;
            color: #F0F5F1;
            letter-spacing: -0.025em;
            line-height: 1.15;
        }
        .rm-brand-tag {
            font-size: 0.72rem;
            color: #96A39A;
            margin-top: 2px;
            line-height: 1.25;
        }
        .rm-hero {
            background: linear-gradient(135deg, #17221C 0%, #141E19 60%, #191B26 100%);
            border: 1px solid #293A30;
            border-radius: 14px;
            padding: 18px 22px;
            margin-bottom: 14px;
            box-shadow: 0 4px 18px rgba(0, 0, 0, 0.25);
            position: relative;
            min-width: 0;
            overflow-wrap: anywhere;
        }
        .rm-hero-top {
            display: flex;
            align-items: center;
            justify-content: space-between;
            gap: 12px;
            flex-wrap: wrap;
        }
        .rm-hero-top > div {
            min-width: 0;
            max-width: 100%;
            overflow-wrap: anywhere;
        }
        .rm-hero-title {
            font-size: clamp(1.2rem, 2vw, 1.42rem);
            font-weight: 700;
            color: #F0F5F1;
            letter-spacing: -0.025em;
            margin: 4px 0 4px 0;
            overflow-wrap: anywhere;
        }
        .rm-hero-sub {
            font-size: 0.90rem;
            color: #A1ADA4;
            margin: 0;
            line-height: 1.45;
            overflow-wrap: anywhere;
        }
        .rm-pill {
            display: inline-flex;
            align-items: center;
            gap: 6px;
            font-size: 0.72rem;
            font-weight: 600;
            letter-spacing: 0.04em;
            text-transform: uppercase;
            padding: 4px 10px;
            border-radius: 999px;
            border: 1px solid transparent;
            white-space: normal;
            overflow-wrap: anywhere;
        }
        .rm-dot {
            width: 7px;
            height: 7px;
            border-radius: 50%;
            display: inline-block;
            flex-shrink: 0;
        }
        .rm-kpi {
            background-color: #17221C;
            border: 1px solid #293A30;
            border-radius: 12px;
            padding: 14px 16px;
            box-shadow: 0 2px 10px rgba(0, 0, 0, 0.20);
            transition: border-color 0.16s ease, background-color 0.16s ease;
            height: 100%;
        }
        .rm-kpi:hover {
            background-color: #1D2C23;
            border-color: #365040;
        }
        .rm-kpi-head {
            display: flex;
            align-items: center;
            justify-content: space-between;
            gap: 6px;
            margin-bottom: 8px;
        }
        .rm-kpi-label {
            font-size: 0.76rem;
            font-weight: 500;
            color: #A1ADA4;
            letter-spacing: 0.01em;
        }
        .rm-kpi-val {
            font-family: 'JetBrains Mono', monospace;
            font-size: 1.55rem;
            font-weight: 600;
            color: #F0F5F1;
            letter-spacing: -0.02em;
            line-height: 1.15;
        }
        .rm-kpi-sub {
            font-size: 0.72rem;
            color: #96A39A;
            margin-top: 6px;
        }
        .rm-section-hdr {
            display: flex;
            align-items: center;
            gap: 9px;
            margin: 14px 0 8px 0;
        }
        .rm-section-bar {
            width: 3px;
            height: 16px;
            border-radius: 3px;
            flex-shrink: 0;
        }
        .rm-section-title {
            font-size: 1rem;
            font-weight: 600;
            color: #F0F5F1;
            letter-spacing: -0.015em;
        }
        .rm-section-sub {
            font-size: 0.78rem;
            color: #96A39A;
            margin-left: auto;
        }
        .rm-empty {
            background: linear-gradient(180deg, #17221C 0%, #131C17 100%);
            border: 1px dashed #32473B;
            border-radius: 14px;
            padding: 36px 28px;
            text-align: center;
            max-width: 680px;
            margin: 18px auto 12px auto;
        }
        .rm-empty-icon {
            width: 48px;
            height: 48px;
            border-radius: 12px;
            display: inline-flex;
            align-items: center;
            justify-content: center;
            margin-bottom: 14px;
        }
        .rm-empty-title {
            font-size: 1.18rem;
            font-weight: 600;
            color: #F0F5F1;
            margin-bottom: 6px;
        }
        .rm-empty-desc {
            font-size: 0.90rem;
            color: #A1ADA4;
            margin: 0 auto 14px auto;
            max-width: 500px;
            line-height: 1.5;
        }
        .rm-empty-hint {
            font-size: 0.80rem;
            color: #96A39A;
            margin: 0;
        }
        .rm-repo-chip {
            display: inline-flex;
            align-items: center;
            gap: 6px;
            background-color: #1D2C23;
            border: 1px solid #293A30;
            border-radius: 8px;
            padding: 4px 10px;
            font-family: 'JetBrains Mono', monospace;
            font-size: 0.78rem;
            color: #78D9A2;
        }
        .rm-sidebar-repo {
            background-color: #17221C;
            border: 1px solid #293A30;
            border-radius: 10px;
            padding: 11px 12px;
            margin-top: 8px;
            margin-bottom: 8px;
        }
        .rm-sidebar-repo-name {
            font-family: 'JetBrains Mono', monospace;
            font-size: 0.82rem;
            font-weight: 600;
            color: #F0F5F1;
            word-break: break-word;
            margin-bottom: 3px;
        }
        .rm-sidebar-repo-meta {
            font-size: 0.73rem;
            color: #A1ADA4;
            margin-bottom: 7px;
        }
        .rm-progress-track {
            width: 100%;
            height: 6px;
            border-radius: 999px;
            background-color: #0D1210;
            border: 1px solid #293A30;
            overflow: hidden;
            margin: 8px 0 6px 0;
        }
        .rm-progress-fill {
            height: 100%;
            border-radius: 999px;
        }
        .rm-signal-row {
            display: flex;
            align-items: flex-start;
            gap: 10px;
            padding: 9px 11px;
            background-color: #121A16;
            border: 1px solid #293A30;
            border-radius: 8px;
            margin-bottom: 7px;
            font-size: 0.85rem;
        }
        .rm-status-card {
            background-color: #17221C;
            border: 1px solid #293A30;
            border-radius: 11px;
            padding: 13px 14px;
            height: 100%;
        }
        .rm-status-title {
            font-size: 0.76rem;
            font-weight: 500;
            color: #A1ADA4;
            margin-bottom: 8px;
        }
        .rm-status-row {
            display: flex;
            align-items: center;
            gap: 7px;
            font-size: 0.88rem;
            font-weight: 600;
            color: #F0F5F1;
            margin-bottom: 4px;
        }
        .rm-status-meta {
            font-family: 'JetBrains Mono', monospace;
            font-size: 0.72rem;
            color: #96A39A;
            overflow-wrap: anywhere;
            word-break: break-word;
        }
        .rm-meta-strip {
            display: flex;
            flex-wrap: wrap;
            gap: 8px;
            margin: 6px 0 14px 0;
        }
        .rm-meta-tag {
            background-color: #121A16;
            border: 1px solid #293A30;
            border-radius: 7px;
            padding: 3px 9px;
            font-size: 0.75rem;
            color: #A1ADA4;
        }
        .rm-meta-tag strong {
            color: #F0F5F1;
            font-family: 'JetBrains Mono', monospace;
            font-weight: 500;
        }
        @media (max-width: 768px) {
            .rm-hero {
                padding: 16px;
            }
            .rm-hero-top {
                align-items: flex-start;
            }
            .rm-section-hdr {
                align-items: flex-start;
                flex-wrap: wrap;
            }
            .rm-section-sub {
                width: 100%;
                margin-left: 12px;
            }
            .rm-empty {
                padding: 26px 18px;
            }
        }
        </style>
        """
    )


def render_brand_header() -> None:
    """Render RepoMind SVG mark, product name, and tagline in sidebar."""
    st.html(
        """
        <div class="rm-brand">
            <svg width="34" height="34" viewBox="0 0 36 36" fill="none" xmlns="http://www.w3.org/2000/svg" aria-hidden="true">
                <rect x="1" y="1" width="34" height="34" rx="9" fill="#17221C" stroke="#293A30" stroke-width="1.5"/>
                <path d="M11 11.5L18 7.5L25 11.5V20.5L18 24.5L11 20.5V11.5Z" stroke="#42C982" stroke-width="1.8" stroke-linejoin="round"/>
                <circle cx="18" cy="16" r="2.6" fill="#9275F5"/>
                <path d="M18 18.6V24.5M18 13.4L24.5 11.6M18 13.4L11.5 11.6" stroke="#78D9A2" stroke-width="1.2" stroke-linecap="round" opacity="0.8"/>
                <circle cx="11" cy="27.5" r="2" fill="#42C982"/>
                <circle cx="25" cy="27.5" r="2" fill="#9275F5"/>
                <path d="M13 27.5H23" stroke="#293A30" stroke-width="1.4"/>
            </svg>
            <div>
                <div class="rm-brand-name">RepoMind</div>
                <div class="rm-brand-tag">Intelligence for Every Repository</div>
            </div>
        </div>
        """
    )


def render_sidebar_repo_card(repo: Dict) -> None:
    """Render a compact connected repository card in the sidebar."""
    name = html.escape(str(repo.get("full_name", "")))
    lang = html.escape(str(repo.get("language") or "Multi-language"))
    branch = html.escape(str(repo.get("default_branch") or "main"))
    vis = "Private" if repo.get("is_private") else "Public"
    st.html(
        f"""
        <div class="rm-sidebar-repo">
            <div style="display:flex;align-items:center;gap:6px;margin-bottom:5px;">
                <span class="rm-dot" style="background:{EMERALD};"></span>
                <span style="font-size:0.68rem;font-weight:600;letter-spacing:0.06em;text-transform:uppercase;color:{EMERALD_SOFT};">Connected</span>
            </div>
            <div class="rm-sidebar-repo-name">{name}</div>
            <div class="rm-sidebar-repo-meta">{lang} · {branch} · {vis}</div>
        </div>
        """
    )


def pill_html(label: str, accent: str = "emerald", dot: bool = True) -> str:
    """Return safe inline HTML for a subtle accent pill."""
    color, text_col, bg = ACCENT_MAP.get(accent, ACCENT_MAP["emerald"])
    dot_markup = f'<span class="rm-dot" style="background:{color};"></span>' if dot else ""
    return (
        f'<span class="rm-pill" style="color:{text_col};background:{bg};border-color:{color}44;">'
        f'{dot_markup}{html.escape(label)}</span>'
    )


def render_hero_banner(
    title: str,
    subtitle: str,
    *,
    eyebrow: str = "",
    accent: str = "emerald",
    repo_name: Optional[str] = None,
    right_badge: Optional[str] = None,
    right_accent: Optional[str] = None,
) -> None:
    """Render a cohesive top-of-page hero banner."""
    color, _, _ = ACCENT_MAP.get(accent, ACCENT_MAP["emerald"])
    eyebrow_html = pill_html(eyebrow, accent=accent) if eyebrow else ""
    right_html = ""
    if right_badge:
        right_html = pill_html(right_badge, accent=right_accent or accent)
    elif repo_name:
        right_html = (
            f'<span class="rm-repo-chip">'
            f'<span class="rm-dot" style="background:{EMERALD};"></span>'
            f'{html.escape(repo_name)}</span>'
        )
    st.html(
        f"""
        <div class="rm-hero" style="border-left:3px solid {color};">
            <div class="rm-hero-top">
                <div>{eyebrow_html}</div>
                <div>{right_html}</div>
            </div>
            <div class="rm-hero-title">{html.escape(title)}</div>
            <p class="rm-hero-sub">{html.escape(subtitle)}</p>
        </div>
        """
    )


def render_kpi_card(
    label: str,
    value: str,
    sub: str = "",
    accent: str = "emerald",
) -> None:
    """Render a single elevated KPI metric card."""
    color, _, _ = ACCENT_MAP.get(accent, ACCENT_MAP["emerald"])
    sub_html = f'<div class="rm-kpi-sub">{html.escape(sub)}</div>' if sub else ""
    st.html(
        f"""
        <div class="rm-kpi" style="border-top:2px solid {color}99;">
            <div class="rm-kpi-head">
                <span class="rm-kpi-label">{html.escape(label)}</span>
                <span class="rm-dot" style="background:{color};"></span>
            </div>
            <div class="rm-kpi-val">{html.escape(value)}</div>
            {sub_html}
        </div>
        """
    )


def render_section_header(title: str, subtitle: str = "", accent: str = "emerald") -> None:
    """Render a crisp section header with subtle accent bar."""
    color, _, _ = ACCENT_MAP.get(accent, ACCENT_MAP["emerald"])
    sub_html = f'<span class="rm-section-sub">{html.escape(subtitle)}</span>' if subtitle else ""
    st.html(
        f"""
        <div class="rm-section-hdr">
            <span class="rm-section-bar" style="background:{color};"></span>
            <span class="rm-section-title">{html.escape(title)}</span>
            {sub_html}
        </div>
        """
    )


def render_empty_hero(
    title: str,
    description: str,
    *,
    accent: str = "emerald",
    hint: str = "Enter a GitHub URL (e.g. pallets/click) in the sidebar Repository panel and click Connect repository.",
) -> None:
    """Render an inviting, honest empty state without fabricated metrics."""
    color, text_col, bg = ACCENT_MAP.get(accent, ACCENT_MAP["emerald"])
    st.html(
        f"""
        <div class="rm-empty">
            <div class="rm-empty-icon" style="background:{bg};border:1px solid {color}55;">
                <svg width="24" height="24" viewBox="0 0 24 24" fill="none" xmlns="http://www.w3.org/2000/svg" aria-hidden="true">
                    <path d="M9 19c-5 1.5-5-2.5-7-3m14 6v-3.87a3.37 3.37 0 0 0-.94-2.61c3.14-.35 6.44-1.54 6.44-7A5.44 5.44 0 0 0 20 4.77 5.07 5.07 0 0 0 19.91 1S18.73.65 16 2.48a13.38 13.38 0 0 0-7 0C6.27.65 5.09 1 5.09 1A5.07 5.07 0 0 0 5 4.77a5.44 5.44 0 0 0-1.5 3.78c0 5.42 3.3 6.61 6.44 7A3.37 3.37 0 0 0 9 18.13V22" stroke="{text_col}" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round"/>
                </svg>
            </div>
            <div class="rm-empty-title">{html.escape(title)}</div>
            <p class="rm-empty-desc">{html.escape(description)}</p>
            <p class="rm-empty-hint">{html.escape(hint)}</p>
        </div>
        """
    )


def render_service_card(label: str, state_label: str, meta: str, accent: str = "emerald") -> None:
    """Render a compact service health card for Settings."""
    color, text_col, _ = ACCENT_MAP.get(accent, ACCENT_MAP["emerald"])
    st.html(
        f"""
        <div class="rm-status-card" style="border-top:2px solid {color}88;">
            <div class="rm-status-title">{html.escape(label)}</div>
            <div class="rm-status-row" style="color:{text_col};">
                <span class="rm-dot" style="background:{color};"></span>
                <span>{html.escape(state_label)}</span>
            </div>
            <div class="rm-status-meta">{html.escape(meta)}</div>
        </div>
        """
    )


def render_progress_bar(score: Optional[float], accent: str = "emerald") -> None:
    """Render a restrained horizontal progress bar for dimension scores."""
    val = 0.0 if score is None else max(0.0, min(100.0, float(score)))
    color, _, _ = ACCENT_MAP.get(accent, ACCENT_MAP["emerald"])
    st.html(
        f"""
        <div class="rm-progress-track">
            <div class="rm-progress-fill" style="width:{val:.1f}%;background:{color};"></div>
        </div>
        """
    )


def render_signal_card(severity: str, sig_type: str, line: object, detail: str) -> None:
    """Render a technical static analysis finding row."""
    sev = (severity or "low").lower()
    accent = "red" if sev == "high" else ("amber" if sev == "medium" else "muted")
    st.html(
        f"""
        <div class="rm-signal-row">
            {pill_html(sev.upper(), accent=accent, dot=False)}
            <div style="flex:1;min-width:0;">
                <span style="font-weight:600;color:{TEXT_PRIMARY};">{html.escape(sig_type)}</span>
                <span style="font-family:'JetBrains Mono',monospace;font-size:0.74rem;color:{TEXT_MUTED};margin-left:6px;">line {html.escape(str(line))}</span>
                <div style="color:{TEXT_SECONDARY};margin-top:2px;font-size:0.82rem;">{html.escape(detail)}</div>
            </div>
        </div>
        """
    )


def render_meta_strip(pairs: list) -> None:
    """Render a horizontal strip of compact metadata tags: [(label, value), ...]."""
    tags = "".join(
        f'<span class="rm-meta-tag">{html.escape(k)}: <strong>{html.escape(str(v))}</strong></span>'
        for k, v in pairs
    )
    st.html(f'<div class="rm-meta-strip">{tags}</div>')


def file_type_tag(filename: str) -> str:
    """Return a short uppercase IDE-style file type label."""
    if "." not in filename:
        return "FILE"
    ext = filename.rsplit(".", 1)[-1].lower()
    return ext[:4].upper()
