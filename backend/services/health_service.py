"""Backend Service - Transparent, Data-Driven Repository Health Scoring."""
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List, Optional


def _parse_iso(dt_str: Optional[str]) -> Optional[datetime]:
    if not dt_str:
        return None
    try:
        dt = datetime.fromisoformat(dt_str.replace("Z", "+00:00"))
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return dt
    except Exception:
        return None


def calculate_repository_health(
    repo_info: Dict[str, Any],
    commits: List[Dict[str, Any]],
    counts: Dict[str, Optional[int]],
    root_files: List[Dict[str, Any]],
    readme_info: Dict[str, Any],
    contributors_count: int,
) -> Dict[str, Any]:
    """Calculate a deterministic repository health score strictly from real GitHub data.

    Weights (total = 100):
    - Commit Activity (20%)
    - Issue Management (15%)
    - Pull Request Activity (15%)
    - Documentation Availability (20%)
    - Repository Maintenance (15%)
    - Contribution Activity (15%)
    """
    now = datetime.now(timezone.utc)
    cutoff_30 = now - timedelta(days=30)
    cutoff_90 = now - timedelta(days=90)

    # 1. Commit activity (20%)
    commits_30d = 0
    commits_90d = 0
    for c in commits:
        dt = _parse_iso(c.get("date"))
        if dt:
            if dt >= cutoff_30:
                commits_30d += 1
            if dt >= cutoff_90:
                commits_90d += 1

    if commits_30d >= 20:
        commit_score = 100.0
    elif commits_30d >= 10:
        commit_score = 85.0
    elif commits_30d >= 4:
        commit_score = 70.0
    elif commits_30d >= 1:
        commit_score = 50.0
    elif commits_90d >= 1:
        commit_score = 30.0
    else:
        commit_score = 10.0 if commits else 0.0

    # 2. Issue management (15%)
    open_issues = counts.get("open_issues")
    closed_issues = counts.get("closed_issues")
    if open_issues is not None and closed_issues is not None:
        total_issues = open_issues + closed_issues
        if total_issues > 0:
            close_rate = closed_issues / total_issues
            issue_score = round(close_rate * 100.0, 1)
            issue_detail = f"{closed_issues} closed / {total_issues} total issues ({close_rate * 100:.1f}% resolved)."
        else:
            issue_score = 75.0
            issue_detail = "No issues recorded in this repository."
    else:
        issue_score = None
        issue_detail = "Issue counts unavailable (GitHub search API limit or error)."

    # 3. Pull request activity (15%)
    open_prs = counts.get("open_prs")
    closed_prs = counts.get("closed_prs")
    merged_prs = counts.get("merged_prs")
    if open_prs is not None and closed_prs is not None:
        total_prs = open_prs + closed_prs
        if total_prs > 0:
            merged = merged_prs if merged_prs is not None else closed_prs
            merge_rate = merged / total_prs
            pr_score = round(min(100.0, merge_rate * 100.0), 1)
            pr_detail = f"{merged} merged, {open_prs} open, {total_prs} total pull requests."
        else:
            pr_score = 60.0
            pr_detail = "No pull requests recorded yet."
    else:
        pr_score = None
        pr_detail = "Pull request counts unavailable (GitHub search API limit or error)."

    # 4. Documentation availability (20%)
    root_names = {f["name"].lower() for f in root_files}
    has_readme = bool(readme_info.get("exists"))
    readme_len = int(readme_info.get("size") or 0)
    has_license = bool(repo_info.get("license")) or any(n.startswith("license") for n in root_names)
    has_contributing = any("contributing" in n for n in root_names)
    has_docs_dir = any(f["type"] == "dir" and f["name"].lower() in {"docs", "doc", "documentation"} for f in root_files)
    has_ci = any(f["name"].lower() == ".github" for f in root_files)

    doc_points = 0.0
    if has_readme:
        doc_points += 40.0
        if readme_len >= 500:
            doc_points += 15.0
    if has_license:
        doc_points += 20.0
    if has_contributing:
        doc_points += 10.0
    if has_docs_dir:
        doc_points += 15.0
    doc_score = min(100.0, doc_points)
    doc_items = []
    doc_items.append("README" if has_readme else "missing README")
    doc_items.append(f"License ({repo_info.get('license')})" if repo_info.get("license") else ("License" if has_license else "missing License"))
    if has_docs_dir:
        doc_items.append("docs/ folder")
    if has_contributing:
        doc_items.append("CONTRIBUTING")
    doc_detail = ", ".join(doc_items)

    # 5. Repository maintenance (15%)
    pushed_dt = _parse_iso(repo_info.get("pushed_at") or repo_info.get("updated_at"))
    days_since_push = (now - pushed_dt).days if pushed_dt else None
    is_archived = bool(repo_info.get("is_archived"))
    maint_points = 0.0
    if not is_archived:
        maint_points += 30.0
    if days_since_push is not None:
        if days_since_push <= 14:
            maint_points += 40.0
        elif days_since_push <= 60:
            maint_points += 30.0
        elif days_since_push <= 180:
            maint_points += 15.0
    if repo_info.get("description"):
        maint_points += 15.0
    if repo_info.get("topics") or has_ci:
        maint_points += 15.0
    maint_score = min(100.0, maint_points)
    maint_detail = (
        f"Last push {days_since_push}d ago; "
        f"{'archived' if is_archived else 'active'}; "
        f"{'has CI/.github' if has_ci else 'no .github folder'}."
        if days_since_push is not None
        else "Push timestamp unavailable."
    )

    # 6. Contribution activity (15%)
    if contributors_count >= 20:
        contrib_score = 100.0
    elif contributors_count >= 10:
        contrib_score = 85.0
    elif contributors_count >= 5:
        contrib_score = 70.0
    elif contributors_count >= 2:
        contrib_score = 55.0
    elif contributors_count == 1:
        contrib_score = 35.0
    else:
        contrib_score = 0.0
    contrib_detail = f"{contributors_count}{' +' if contributors_count >= 100 else ''} contributors detected."

    metrics = [
        {
            "key": "commit_activity",
            "name": "Commit activity",
            "score": round(commit_score, 1),
            "weight": 20,
            "detail": f"{commits_30d} commits in last 30 days ({commits_90d} in last 90 days, sampled up to {len(commits)} recent commits).",
        },
        {
            "key": "issue_management",
            "name": "Issue management",
            "score": issue_score,
            "weight": 15,
            "detail": issue_detail,
        },
        {
            "key": "pr_activity",
            "name": "Pull request activity",
            "score": pr_score,
            "weight": 15,
            "detail": pr_detail,
        },
        {
            "key": "documentation",
            "name": "Documentation",
            "score": round(doc_score, 1),
            "weight": 20,
            "detail": doc_detail,
        },
        {
            "key": "maintenance",
            "name": "Maintenance",
            "score": round(maint_score, 1),
            "weight": 15,
            "detail": maint_detail,
        },
        {
            "key": "contributors",
            "name": "Contribution activity",
            "score": round(contrib_score, 1),
            "weight": 15,
            "detail": contrib_detail,
        },
    ]

    # Weighted average across available metrics only (never fabricate missing scores!)
    total_weight = sum(m["weight"] for m in metrics if m["score"] is not None)
    weighted_sum = sum(m["score"] * m["weight"] for m in metrics if m["score"] is not None)
    overall_score = round(weighted_sum / total_weight, 1) if total_weight > 0 else 0.0

    # Derive grounded recommendations strictly from observed gaps
    recommendations: List[str] = []
    if not has_readme:
        recommendations.append("Add a README.md explaining the repository purpose, setup, and usage.")
    elif readme_len < 500:
        recommendations.append("Expand the README.md with installation, architecture, and example commands.")
    if not has_license:
        recommendations.append("Add a LICENSE file to clarify permitted reuse and contribution terms.")
    if not has_ci:
        recommendations.append("Add CI workflows under .github/workflows to automate testing and linting.")
    if not repo_info.get("description"):
        recommendations.append("Add a concise repository description on GitHub.")
    if commits_30d == 0 and not is_archived:
        recommendations.append("No commits were recorded in the past 30 days; review open work or maintenance cadence.")
    if open_issues and closed_issues is not None and (open_issues + closed_issues) > 0:
        if closed_issues / (open_issues + closed_issues) < 0.5:
            recommendations.append("Over half of tracked issues remain open; triage stale or duplicate issues.")
    if not recommendations:
        recommendations.append("Repository hygiene looks solid across the measured GitHub metrics.")

    return {
        "overall_score": overall_score,
        "available_weight_percent": total_weight,
        "metrics": metrics,
        "recommendations": recommendations,
        "raw_facts": {
            "commits_30d": commits_30d,
            "commits_90d": commits_90d,
            "contributors_count": contributors_count,
            "open_issues": open_issues,
            "closed_issues": closed_issues,
            "open_prs": open_prs,
            "closed_prs": closed_prs,
            "merged_prs": merged_prs,
            "has_readme": has_readme,
            "has_license": has_license,
            "has_docs_dir": has_docs_dir,
            "has_contributing": has_contributing,
            "has_ci": has_ci,
            "is_archived": is_archived,
            "days_since_push": days_since_push,
        },
        "formula_explanation": (
            "Overall score is the weighted average of available metrics: "
            "Commit activity (20%), Documentation (20%), Issue management (15%), "
            "Pull request activity (15%), Maintenance (15%), and Contribution activity (15%). "
            "Metrics that GitHub does not return are excluded from the denominator instead of estimated."
        ),
        "generated_at": now.isoformat(),
    }
