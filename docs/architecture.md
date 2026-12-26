# RepoMind architecture

RepoMind is a local-first application with three separately launched services. The Streamlit UI calls FastAPI over HTTP. FastAPI calls GitHub and Ollama, and stores local history in SQLite. The MCP service exposes a separate set of repository tools to MCP clients; the Streamlit UI does not call MCP directly.

## Runtime flow

```text
Browser
  -> Streamlit (frontend/app.py, port 8501)
      -> frontend/utils/api_client.py (HTTP/JSON)
          -> FastAPI (backend/api/app.py, port 8000)
              -> GitHubService -> GitHubClient -> GitHub REST API
              -> AIOrchestrator -> LLMClient -> Ollama /api/chat
              -> SQLAlchemy async -> SQLite (repomind.db)

MCP client -> MCP Server (mcp_server/server.py, port 8080)
               -> repository, issue/PR, and static-analysis tools
               -> GitHubClient / analysis utilities
```

## Main modules

### Frontend

- `frontend/app.py` is the Streamlit entry point. It initializes shared session state, registers the eight pages with `st.navigation`, and renders the shared repository connection panel.
- `frontend/app_pages/` contains Dashboard, Repository Explorer, AI Assistant, Issue Analyzer, Pull Request Analyzer, Code Analyzer, Repository Health, and Settings.
- `frontend/utils/api_client.py` centralizes HTTP requests and their error handling. `state.py` keeps the selected repository, page state, and session-level model settings. `charts.py` and `ui.py` provide visual helpers.

### FastAPI backend

- `backend/api/app.py` configures FastAPI, CORS, startup database initialization, and `/health`.
- `backend/api/router.py` defines `/api/status`, repository endpoints, LLM endpoints, analysis endpoints, and repository/analysis history endpoints.
- `backend/services/github_service.py` wraps synchronous PyGithub calls with `asyncio.to_thread` and maps GitHub errors into service responses.
- `backend/services/health_service.py` calculates the weighted repository-health report from available GitHub facts.
- `backend/core/` configures the application and async SQLite access. `backend/models/` defines SQLAlchemy records and schemas.

### AI engine

- `ai_engine/llm_client.py` implements Ollama chat calls and optional OpenAI-compatible and Anthropic clients.
- `ai_engine/orchestrator.py` prepares prompts for repository chat, issue triage, pull-request review, and code review.
- Code review includes deterministic AST metrics for Python and regex-based estimates for other supported extensions. The model output is a separate review layer.

### GitHub and MCP

- `mcp_server/github_client.py` parses GitHub repository identifiers and retrieves repository, file, commit, issue, and pull-request data through PyGithub.
- `mcp_server/tools/` registers 13 MCP tools for repository browsing, issues, pull requests, static analysis, and a compact health snapshot.
- `mcp_server/server.py` serves Streamable HTTP at `/mcp` and a tool inventory at `/health`; it also supports stdio transport.

## Persistence

SQLite stores connected repository metadata, health reports, analysis records, chat sessions, and chat messages. Repository and analysis history endpoints exist. Chat messages are currently saved under session IDs, but the Streamlit UI does not provide a saved-session browser or reload flow. Analysis history stores summary metadata rather than full model output.

## Configuration and processes

`backend/core/config.py` reads application settings from environment variables and the root `.env`. The default LLM is Ollama at `http://localhost:11434` with `qwen2.5:3b`. `mcp_server/config.py` reads MCP-specific settings from the same `.env` file. `run_dev.ps1` starts the MCP server, FastAPI, and Streamlit with the repository virtual environment; `stop_dev.ps1` shuts down processes recorded by the startup script and checks for matching service listeners.

See the root [README](../README.md) for installation, API routes, startup, and the interview demonstration workflow.
