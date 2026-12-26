# Backend Models - API Schemas
from datetime import datetime
from typing import Optional, List, Dict, Any
from pydantic import BaseModel, Field, validator
from enum import Enum


class AnalysisType(str, Enum):
    """Types of analysis supported."""
    REPOSITORY = "repository"
    CODE = "code"
    SECURITY = "security"
    PERFORMANCE = "performance"
    DOCUMENTATION = "documentation"


class IssueCategory(str, Enum):
    """Categories for GitHub issues."""
    BUG = "bug"
    FEATURE = "feature"
    DOCUMENTATION = "documentation"
    QUESTION = "question"
    IMPROVEMENT = "improvement"
    OTHER = "other"


class SeverityLevel(str, Enum):
    """Severity levels for findings."""
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"
    CRITICAL = "critical"


class RepositoryConnection(BaseModel):
    """Schema for connecting to a repository."""
    repository_url: str = Field(..., description="GitHub repository URL")
    github_token: Optional[str] = Field(None, description="GitHub Personal Access Token")


class RepositoryInfo(BaseModel):
    """Schema for repository information."""
    id: int
    repository_url: str
    owner: str
    repo_name: str
    description: Optional[str] = None
    default_branch: str
    is_private: bool
    stars: int
    forks: int
    language: Optional[str] = None
    created_at: datetime
    updated_at: datetime


class FileContent(BaseModel):
    """Schema for file content."""
    path: str
    content: str
    size: int
    language: Optional[str] = None
    sha: Optional[str] = None


class CommitInfo(BaseModel):
    """Schema for commit information."""
    sha: str
    message: str
    author: str
    date: datetime
    url: str


class IssueInfo(BaseModel):
    """Schema for GitHub issue information."""
    id: int
    number: int
    title: str
    body: Optional[str] = None
    state: str
    category: IssueCategory
    priority: str
    assignee: Optional[str] = None
    labels: List[str]
    created_at: datetime
    updated_at: datetime
    url: str


class PullRequestInfo(BaseModel):
    """Schema for pull request information."""
    id: int
    number: int
    title: str
    body: Optional[str] = None
    state: str
    author: str
    created_at: datetime
    updated_at: datetime
    url: str
    merged_at: Optional[datetime] = None


class PullRequestFile(BaseModel):
    """Schema for pull request file changes."""
    filename: str
    status: str
    additions: int
    deletions: int
    changes: int
    patch: Optional[str] = None


class AnalysisRequest(BaseModel):
    """Schema for analysis requests."""
    repository_id: int
    analysis_type: AnalysisType
    file_path: Optional[str] = None
    parameters: Optional[Dict[str, Any]] = None


class AnalysisResult(BaseModel):
    """Schema for analysis results."""
    id: int
    repository_id: int
    analysis_type: AnalysisType
    timestamp: datetime
    results: Dict[str, Any]
    status: str
    error_message: Optional[str] = None


class CodeFinding(BaseModel):
    """Schema for code analysis findings."""
    title: str
    description: str
    severity: SeverityLevel
    file_path: str
    line_number: Optional[int] = None
    column_number: Optional[int] = None
    code_snippet: Optional[str] = None
    suggestion: Optional[str] = None
    rule_id: Optional[str] = None


class HealthMetric(BaseModel):
    """Schema for repository health metrics."""
    metric_name: str
    value: float
    max_value: float
    status: str
    description: str


class Recommendation(BaseModel):
    """Schema for AI recommendations."""
    id: int
    title: str
    description: str
    priority: str
    category: str
    estimated_impact: str
    suggested_action: str
    affected_files: List[str]
    estimated_effort: str


class ChatRequest(BaseModel):
    """Schema for chat requests."""
    message: str
    session_id: Optional[int] = None
    repository_id: Optional[int] = None
    context: Optional[Dict[str, Any]] = None


class ChatResponse(BaseModel):
    """Schema for chat responses."""
    id: int
    session_id: int
    role: str
    content: str
    timestamp: datetime
    tool_calls: Optional[List[Dict[str, Any]]] = None


class HealthReport(BaseModel):
    """Schema for repository health reports."""
    repository_id: int
    overall_score: float
    metrics: List[HealthMetric]
    findings: List[CodeFinding]
    recommendations: List[Recommendation]
    generated_at: datetime


class MCPToolCall(BaseModel):
    """Schema for MCP tool calls."""
    tool_name: str
    arguments: Dict[str, Any]
    result: Optional[Dict[str, Any]] = None
    error: Optional[str] = None


class RepositorySummary(BaseModel):
    """Schema for repository summaries."""
    repository_id: int
    summary: str
    key_features: List[str]
    architecture_overview: Optional[str] = None
    main_dependencies: List[str]
    programming_languages: Dict[str, int]
    total_files: int
    total_commits: int