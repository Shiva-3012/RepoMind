# Backend Models - Database Models
import datetime
from typing import Optional, List
from sqlalchemy import Column, Integer, String, DateTime, Text, Float, Boolean, ForeignKey, JSON
from sqlalchemy.orm import relationship
from sqlalchemy.ext.asyncio import AsyncAttrs
from sqlalchemy.sql import func

from ..core.database import Base


class ConnectedRepository(Base, AsyncAttrs):
    """Model for connected GitHub repositories."""
    __tablename__ = "connected_repositories"

    id = Column(Integer, primary_key=True, index=True)
    repository_url = Column(String(255), unique=True, index=True, nullable=False)
    owner = Column(String(100), nullable=False)
    repo_name = Column(String(100), nullable=False)
    description = Column(Text)
    default_branch = Column(String(100), nullable=False)
    is_private = Column(Boolean, default=False)
    stars = Column(Integer, default=0)
    forks = Column(Integer, default=0)
    language = Column(String(50))
    created_at = Column(DateTime, default=func.now())
    updated_at = Column(DateTime, default=func.now(), onupdate=func.now())
    last_analyzed = Column(DateTime)

    # Relationships
    analysis_history = relationship("AnalysisHistory", back_populates="repository")
    chat_sessions = relationship("ChatSession", back_populates="repository")
    reports = relationship("RepositoryReport", back_populates="repository")


class AnalysisHistory(Base, AsyncAttrs):
    """Model for repository analysis history."""
    __tablename__ = "analysis_history"

    id = Column(Integer, primary_key=True, index=True)
    repository_id = Column(Integer, ForeignKey("connected_repositories.id"), nullable=False)
    analysis_type = Column(String(50), nullable=False)
    timestamp = Column(DateTime, default=func.now())
    results = Column(JSON)
    status = Column(String(20), default="pending")
    error_message = Column(Text)

    # Relationships
    repository = relationship("ConnectedRepository", back_populates="analysis_history")


class ChatSession(Base, AsyncAttrs):
    """Model for chat sessions."""
    __tablename__ = "chat_sessions"

    id = Column(Integer, primary_key=True, index=True)
    repository_id = Column(Integer, ForeignKey("connected_repositories.id"), nullable=True)
    session_title = Column(String(255))
    created_at = Column(DateTime, default=func.now())
    last_activity = Column(DateTime, default=func.now(), onupdate=func.now())
    context = Column(JSON)

    # Relationships
    repository = relationship("ConnectedRepository", back_populates="chat_sessions")
    messages = relationship("ChatMessage", back_populates="session")


class ChatMessage(Base, AsyncAttrs):
    """Model for chat messages."""
    __tablename__ = "chat_messages"

    id = Column(Integer, primary_key=True, index=True)
    session_id = Column(Integer, ForeignKey("chat_sessions.id"), nullable=False)
    role = Column(String(10), nullable=False)  # "user" or "assistant"
    content = Column(Text, nullable=False)
    timestamp = Column(DateTime, default=func.now())
    tool_calls = Column(JSON)

    # Relationships
    session = relationship("ChatSession", back_populates="messages")


class RepositoryReport(Base, AsyncAttrs):
    """Model for repository reports."""
    __tablename__ = "repository_reports"

    id = Column(Integer, primary_key=True, index=True)
    repository_id = Column(Integer, ForeignKey("connected_repositories.id"), nullable=False)
    report_type = Column(String(50), nullable=False)
    generated_at = Column(DateTime, default=func.now())
    data = Column(JSON)
    is_latest = Column(Boolean, default=True)

    # Relationships
    repository = relationship("ConnectedRepository", back_populates="reports")


class UserSettings(Base, AsyncAttrs):
    """Model for user settings."""
    __tablename__ = "user_settings"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(String(100), unique=True, index=True)
    github_token_encrypted = Column(Text)
    llm_provider = Column(String(50), default="ollama")
    llm_model = Column(String(100), default="qwen2.5:3b")
    max_tokens = Column(Integer, default=4000)
    temperature = Column(Float, default=0.7)
    created_at = Column(DateTime, default=func.now())
    updated_at = Column(DateTime, default=func.now(), onupdate=func.now())


class GitHubRateLimit(Base, AsyncAttrs):
    """Model for tracking GitHub API rate limits."""
    __tablename__ = "github_rate_limits"

    id = Column(Integer, primary_key=True, index=True)
    repository_id = Column(Integer, ForeignKey("connected_repositories.id"), nullable=True)
    timestamp = Column(DateTime, default=func.now())
    remaining_requests = Column(Integer)
    limit = Column(Integer)
    reset_time = Column(DateTime)
    is_exceeded = Column(Boolean, default=False)