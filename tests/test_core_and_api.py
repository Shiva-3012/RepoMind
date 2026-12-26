"""Unit tests for config, static code analyzer, health scoring, DB, and FastAPI app."""
from datetime import datetime, timedelta, timezone

import pytest
from fastapi.testclient import TestClient

from backend.api.app import create_app
from backend.core.config import Settings
from backend.services.health_service import calculate_repository_health
from mcp_server.tools.analysis_tools import analyze_source_metrics, detect_language


def test_settings_defaults_and_safe_summary():
    s = Settings()
    assert s.llm_provider == "ollama"
    assert s.ollama_model == "qwen2.5:3b"
    assert s.async_database_url.startswith("sqlite+aiosqlite:///")
    summary = s.safe_public_summary()
    assert "github_token" not in summary
    assert "openai_api_key" not in summary
    assert "anthropic_api_key" not in summary


def test_static_code_analyzer_python(sample_file_content):
    assert detect_language("app.py") == "python"
    assert detect_language("index.ts") == "typescript"
    metrics = analyze_source_metrics("sample.py", sample_file_content)
    assert metrics["language"] == "python"
    assert metrics["functions"] == 2
    assert metrics["classes"] == 1
    assert metrics["imports"] == 1
    assert metrics["syntax_error"] is None
    assert metrics["estimated_complexity"] >= 2


def test_static_code_analyzer_detects_syntax_error():
    metrics = analyze_source_metrics("broken.py", "def bad(:\n    pass\n")
    assert metrics["syntax_error"] is not None
    assert any(s["type"] == "Syntax error" for s in metrics["static_signals"])


def test_health_score_calculation_real_data():
    now = datetime.now(timezone.utc)
    repo_info = {
        "license": "MIT",
        "description": "Test project",
        "topics": ["python"],
        "is_archived": False,
        "pushed_at": (now - timedelta(days=2)).isoformat(),
    }
    commits = [{"date": (now - timedelta(days=i)).isoformat()} for i in range(5)]
    counts = {
        "open_issues": 2,
        "closed_issues": 8,
        "open_prs": 1,
        "closed_prs": 4,
        "merged_prs": 4,
    }
    root_files = [
        {"name": "README.md", "type": "file"},
        {"name": "LICENSE", "type": "file"},
        {"name": ".github", "type": "dir"},
        {"name": "docs", "type": "dir"},
    ]
    readme_info = {"exists": True, "size": 1200}

    report = calculate_repository_health(
        repo_info=repo_info,
        commits=commits,
        counts=counts,
        root_files=root_files,
        readme_info=readme_info,
        contributors_count=5,
    )
    assert 0 <= report["overall_score"] <= 100
    assert report["available_weight_percent"] == 100
    assert len(report["metrics"]) == 6
    assert report["raw_facts"]["commits_30d"] == 5


def test_health_score_excludes_unavailable_metrics():
    now = datetime.now(timezone.utc)
    report = calculate_repository_health(
        repo_info={"pushed_at": now.isoformat()},
        commits=[],
        counts={"open_issues": None, "closed_issues": None, "open_prs": None, "closed_prs": None, "merged_prs": None},
        root_files=[],
        readme_info={"exists": False, "size": 0},
        contributors_count=0,
    )
    assert report["available_weight_percent"] == 70
    assert any("README" in r for r in report["recommendations"])


def test_fastapi_root_health_and_validation():
    app = create_app()
    with TestClient(app) as client:
        r_root = client.get("/")
        assert r_root.status_code == 200
        assert r_root.json()["status"] == "operational"

        r_health = client.get("/health")
        assert r_health.status_code == 200
        body = r_health.json()
        assert body["status"] == "healthy"
        assert body["database"] == "connected"
        assert body["llm_provider"] == "ollama"

        r_cfg = client.get("/api/config")
        assert r_cfg.status_code == 200
        cfg_data = r_cfg.json()["data"]
        assert "github_token" not in cfg_data
        assert "openai_api_key" not in cfg_data
        assert "anthropic_api_key" not in cfg_data
        assert isinstance(cfg_data["github_token_configured"], bool)

        # Invalid URL returns clean 400
        r_bad = client.post("/api/connect", json={"repo_url": "not_a_valid_url"})
        assert r_bad.status_code == 400
