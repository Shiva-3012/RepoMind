"""Backend Core - Configuration Management."""
import logging
from pathlib import Path
from typing import Any, Dict, Optional

from pydantic_settings import BaseSettings, SettingsConfigDict

PROJECT_ROOT = Path(__file__).resolve().parents[2]
ENV_FILE = PROJECT_ROOT / ".env"


class Settings(BaseSettings):
    """Application configuration settings loaded from environment variables."""

    # GitHub Configuration
    github_token: Optional[str] = None
    github_api_url: str = "https://api.github.com"

    # LLM API Configuration
    openai_api_key: Optional[str] = None
    openai_model: str = "gpt-4o-mini"
    openai_base_url: str = "https://api.openai.com/v1"

    anthropic_api_key: Optional[str] = None
    anthropic_model: str = "claude-3-5-sonnet-20241022"
    anthropic_base_url: str = "https://api.anthropic.com"

    # Ollama Local LLM (default, no API key required)
    ollama_base_url: str = "http://localhost:11434"
    ollama_model: str = "qwen2.5:3b"
    ollama_api_key: Optional[str] = None

    # Optional custom LLM endpoint
    llm_api_key: Optional[str] = None
    llm_base_url: Optional[str] = None
    llm_model: Optional[str] = None
    llm_provider_override: Optional[str] = None

    # MCP Server Configuration
    mcp_host: str = "127.0.0.1"
    mcp_port: int = 8080

    # Backend API Configuration (used by Streamlit frontend)
    api_host: str = "127.0.0.1"
    api_port: int = 8000
    api_base_url: str = "http://127.0.0.1:8000"

    # Database Configuration
    database_url: str = "sqlite:///./repomind.db"

    # Application Settings
    debug: bool = False
    log_level: str = "INFO"
    max_tokens: int = 2000
    temperature: float = 0.3

    # File size limits
    max_file_size: int = 512 * 1024  # 512 KB for viewing/analysis
    max_repo_size: int = 100 * 1024 * 1024

    model_config = SettingsConfigDict(
        env_file=str(ENV_FILE),
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    @property
    def async_database_url(self) -> str:
        """Return an async SQLAlchemy database URL without modifying .env."""
        url = self.database_url.strip()
        if url.startswith("sqlite:///"):
            # Resolve relative sqlite path against project root
            rel_path = url[len("sqlite:///"):]
            if rel_path.startswith("./"):
                abs_path = (PROJECT_ROOT / rel_path[2:]).resolve()
                return f"sqlite+aiosqlite:///{abs_path.as_posix()}"
            return url.replace("sqlite:///", "sqlite+aiosqlite:///", 1)
        if url.startswith("sqlite+aiosqlite:///"):
            return url
        return url

    @property
    def llm_provider(self) -> str:
        """Determine the active LLM provider. Defaults to local Ollama."""
        if self.llm_provider_override:
            return self.llm_provider_override.strip().lower()
        if self.ollama_base_url and self.ollama_model:
            return "ollama"
        if self.anthropic_api_key and not self.anthropic_api_key.startswith("your_"):
            return "anthropic"
        if self.openai_api_key and not self.openai_api_key.startswith("your_"):
            return "openai"
        if self.llm_api_key and not self.llm_api_key.startswith("your_"):
            return "custom"
        return "ollama"

    @property
    def has_github_token(self) -> bool:
        """Return True if a non-placeholder GitHub token is configured."""
        return bool(
            self.github_token
            and self.github_token.strip()
            and not self.github_token.strip().startswith("your_")
        )

    def get_llm_config(self, provider: Optional[str] = None) -> Dict[str, Any]:
        """Get LLM configuration for the requested (or active) provider."""
        target = (provider or self.llm_provider).strip().lower()
        if target == "anthropic":
            return {
                "provider": "anthropic",
                "api_key": self.anthropic_api_key or "",
                "model": self.anthropic_model,
                "base_url": self.anthropic_base_url.rstrip("/"),
            }
        if target == "openai":
            return {
                "provider": "openai",
                "api_key": self.openai_api_key or "",
                "model": self.openai_model,
                "base_url": self.openai_base_url.rstrip("/"),
            }
        if target == "custom":
            return {
                "provider": "custom",
                "api_key": self.llm_api_key or "",
                "model": self.llm_model or self.ollama_model,
                "base_url": (self.llm_base_url or "http://localhost:11434/v1").rstrip("/"),
            }
        return {
            "provider": "ollama",
            "api_key": "",
            "model": self.ollama_model,
            "base_url": self.ollama_base_url.rstrip("/"),
        }

    def safe_public_summary(self) -> Dict[str, Any]:
        """Return non-secret configuration details safe for UI/API display."""
        llm_cfg = self.get_llm_config()
        return {
            "llm_provider": llm_cfg["provider"],
            "llm_model": llm_cfg["model"],
            "llm_base_url": llm_cfg["base_url"],
            "llm_api_key_configured": bool(llm_cfg["api_key"] and not llm_cfg["api_key"].startswith("your_")),
            "github_token_configured": self.has_github_token,
            "github_api_url": self.github_api_url,
            "mcp_host": self.mcp_host,
            "mcp_port": self.mcp_port,
            "api_base_url": self.api_base_url,
            "max_tokens": self.max_tokens,
            "temperature": self.temperature,
            "debug": self.debug,
            "env_file_exists": ENV_FILE.exists(),
        }

    @classmethod
    def load_from_env(cls) -> "Settings":
        """Reload settings from environment variables and .env file."""
        return cls()


# Global settings instance
settings = Settings()


def get_settings() -> Settings:
    """Get the global settings instance."""
    return settings


def setup_logging(level: str = "INFO") -> logging.Logger:
    """Configure logging for the application."""
    logging.basicConfig(
        level=getattr(logging, level.upper(), logging.INFO),
        format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )
    return logging.getLogger("repomind")
