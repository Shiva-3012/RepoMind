# Backend Models Package
from . import database_models, schemas

# Re-export database models for convenience
ConnectedRepository = database_models.ConnectedRepository
AnalysisHistory = database_models.AnalysisHistory
ChatSession = database_models.ChatSession
ChatMessage = database_models.ChatMessage
RepositoryReport = database_models.RepositoryReport
UserSettings = database_models.UserSettings
GitHubRateLimit = database_models.GitHubRateLimit

# Re-export schemas for convenience
AnalysisType = schemas.AnalysisType
IssueCategory = schemas.IssueCategory
SeverityLevel = schemas.SeverityLevel
RepositoryConnection = schemas.RepositoryConnection
RepositoryInfo = schemas.RepositoryInfo
FileContent = schemas.FileContent
CommitInfo = schemas.CommitInfo
IssueInfo = schemas.IssueInfo
PullRequestInfo = schemas.PullRequestInfo
PullRequestFile = schemas.PullRequestFile
AnalysisRequest = schemas.AnalysisRequest
AnalysisResult = schemas.AnalysisResult
CodeFinding = schemas.CodeFinding
HealthMetric = schemas.HealthMetric
Recommendation = schemas.Recommendation
ChatRequest = schemas.ChatRequest
ChatResponse = schemas.ChatResponse
HealthReport = schemas.HealthReport
MCPToolCall = schemas.MCPToolCall
RepositorySummary = schemas.RepositorySummary

__all__ = [
    # Database models
    "ConnectedRepository",
    "AnalysisHistory",
    "ChatSession",
    "ChatMessage",
    "RepositoryReport",
    "UserSettings",
    "GitHubRateLimit",
    # Schemas
    "AnalysisType",
    "IssueCategory",
    "SeverityLevel",
    "RepositoryConnection",
    "RepositoryInfo",
    "FileContent",
    "CommitInfo",
    "IssueInfo",
    "PullRequestInfo",
    "PullRequestFile",
    "AnalysisRequest",
    "AnalysisResult",
    "CodeFinding",
    "HealthMetric",
    "Recommendation",
    "ChatRequest",
    "ChatResponse",
    "HealthReport",
    "MCPToolCall",
    "RepositorySummary"
]
