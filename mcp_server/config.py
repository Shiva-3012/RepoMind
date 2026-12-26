"""MCP Server - Configuration."""
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

ENV_FILE = Path(__file__).resolve().parents[1] / ".env"


class MCPSettings(BaseSettings):
    """MCP Server configuration settings."""

    mcp_server_name: str = "repomind-mcp-server"
    mcp_server_version: str = "1.0.0"
    mcp_host: str = "127.0.0.1"
    mcp_port: int = 8080
    mcp_transport: str = "http"  # "http" or "stdio"
    tool_timeout_seconds: int = 30
    max_concurrent_tools: int = 5

    model_config = SettingsConfigDict(
        env_file=str(ENV_FILE),
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )


mcp_settings = MCPSettings()


def get_mcp_settings() -> MCPSettings:
    """Return global MCP server settings."""
    return mcp_settings
