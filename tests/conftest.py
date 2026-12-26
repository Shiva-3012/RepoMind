"""Pytest configuration and shared fixtures for RepoMind."""
import os
import sys
from unittest.mock import MagicMock, patch

import pytest

PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if PROJECT_ROOT not in sys.path:
    sys.path.insert(0, PROJECT_ROOT)


@pytest.fixture(scope="session")
def settings():
    """Provide application settings for tests."""
    from backend.core.config import get_settings

    return get_settings()


@pytest.fixture(scope="function")
def sample_file_content():
    """Provide sample Python source code for static analysis tests."""
    return (
        "import os\n\n"
        "def calculate_average(values):\n"
        "    if not values:\n"
        "        return 0\n"
        "    return sum(values) / len(values)\n\n"
        "class Processor:\n"
        "    def run(self, items):\n"
        "        return [x * 2 for x in items]\n"
    )


@pytest.fixture(scope="function")
def mock_httpx_ollama():
    """Mock httpx.AsyncClient.post for deterministic LLM unit tests."""
    with patch("ai_engine.llm_client.httpx.AsyncClient") as mock_cls:
        mock_resp = MagicMock()
        mock_resp.status_code = 200
        mock_resp.raise_for_status.return_value = None
        mock_resp.json.return_value = {
            "model": "qwen2.5:3b",
            "message": {"role": "assistant", "content": "Mocked LLM response"},
            "done_reason": "stop",
        }
        client_inst = MagicMock()
        client_inst.__aenter__.return_value = client_inst
        client_inst.__aexit__.return_value = None
        async def _fake_post(*args, **kwargs):
            return mock_resp
        client_inst.post.side_effect = _fake_post
        mock_cls.return_value = client_inst
        yield mock_cls
