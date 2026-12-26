# RepoMind

**An AI-assisted workspace for exploring and reviewing GitHub repositories.** RepoMind combines a Streamlit interface, a FastAPI service, GitHub data, local SQLite history, and an Ollama model. Its default model is `qwen2.5:3b`, running locally through Ollama.

## Problem

Understanding and managing large GitHub repositories can be challenging, especially for developers working with unfamiliar codebases. Developers often spend significant time exploring file structures, understanding code, tracking issues, reviewing pull requests, and identifying potential problems. Finding relevant information across multiple files and repository sections manually can be time-consuming and inefficient. Existing GitHub tools provide repository information, but developers may still need to switch between different sections to understand the overall project. This creates a need for a centralized, intelligent assistant that simplifies repository exploration and analysis.

## Proposed Solution

RepoMind is an AI-powered GitHub Repository Assistant designed to make repository understanding and management easier. It connects to GitHub repositories and provides a centralized platform to explore project structures, analyze source code, review issues and pull requests, and evaluate repository health. By integrating a locally hosted Ollama language model, RepoMind enables users to ask questions about their repositories and receive AI-generated explanations and insights. It also uses FastAPI, Streamlit, and an MCP server to organize backend services, provide an interactive interface, and support repository-related tools. The system aims to reduce manual effort, improve developer productivity, and make working with unfamiliar repositories more efficient.

## Features

- Repository dashboard with GitHub metrics, languages, recent commits, and issue and pull request counts.
- Browser for repository files with a handoff to code analysis.
- AI chat with optional repository context.
- Issue triage and pull request summary and review workflows.
- Static code metrics, including Python AST-based analysis, alongside AI review.
- Weighted repository health report based on available GitHub data.
- Settings page for backend, database, GitHub, Ollama, and MCP status.
- MCP server exposing repository, issue, pull request, and analysis tools.
- Local SQLite persistence for connected repository and analysis history.

## Technology

| Area | Technologies |
| --- | --- |
| UI | Python, Streamlit, Plotly |
| API | FastAPI, Uvicorn, Pydantic |
| AI | Ollama (`qwen2.5:3b` by default); optional OpenAI-compatible and Anthropic providers |
| GitHub | PyGithub and GitHub REST API |
| MCP | MCP Python SDK, Streamable HTTP or stdio transport |
| Storage | SQLAlchemy, aiosqlite, SQLite |
| Tests | pytest, pytest-asyncio |

## Architecture

```text
Browser
  -> Streamlit UI (frontend/, port 8501)
      -> FastAPI (backend/, port 8000)
          -> GitHub REST API
          -> AI engine -> Ollama at localhost:11434
          -> SQLAlchemy -> local SQLite database

MCP client -> MCP server (mcp_server/, port 8080)
                -> GitHub and static-analysis tools
```

The UI calls FastAPI over HTTP. MCP is a separate service for MCP-compatible clients; the Streamlit UI does not call MCP directly. See [docs/architecture.md](docs/architecture.md) for module details.

## Repository layout

```text
ai_engine/       LLM client and analysis orchestration
backend/         FastAPI routes, services, settings, models, and database access
docs/            Current architecture documentation
frontend/        Streamlit entry point, pages, and UI helpers
mcp_server/      MCP server, GitHub client, and registered tools
tests/           Current automated tests
.streamlit/      Shared Streamlit theme and server configuration
run_dev.ps1      Start MCP, FastAPI, and Streamlit on Windows
stop_dev.ps1     Stop services started by run_dev.ps1
```

## Requirements

- Python 3.11 or newer.
- Windows PowerShell 5.1 or newer for the provided startup scripts. On other platforms, start each service with the equivalent Python commands below.
- Ollama for AI features. Install it, then download the default model:

  ```powershell
  ollama pull qwen2.5:3b
  ```

- A GitHub personal access token is recommended for higher API limits and access to private repositories. Public repository browsing can work without a token within GitHub's unauthenticated rate limits.

## Install and configure

From the project root, create a virtual environment and install dependencies:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
```

Copy `.env.example` to `.env` and set `GITHUB_TOKEN` if you want authenticated GitHub access. The example contains placeholders only; keep `.env` private and do not commit it.

```env
GITHUB_TOKEN=your_github_token_here
GITHUB_API_URL=https://api.github.com

OLLAMA_BASE_URL=http://localhost:11434
OLLAMA_MODEL=qwen2.5:3b

MCP_HOST=127.0.0.1
MCP_PORT=8080
DATABASE_URL=sqlite:///./repomind.db
```

Ollama runs on your machine at `http://localhost:11434` by default. RepoMind uses `qwen2.5:3b`; ensure Ollama is running and that the model has been pulled before using AI features. Optional provider settings for OpenAI-compatible or Anthropic APIs are documented in `.env.example`; they require the corresponding credentials.

SQLite is initialized by the backend at startup. The default database is `repomind.db` in the project working directory. Database files are local runtime data and are ignored by Git.

## Run the application

On Windows, start all three services from the project root:

```powershell
.\run_dev.ps1
```

The script starts MCP, FastAPI, and Streamlit using `.venv` and writes runtime logs under the ignored `logs/` directory. Open the UI at `http://localhost:8501`.

To launch services individually (from the project root, with the environment active):

```powershell
python -m mcp_server.server --transport http --host 127.0.0.1 --port 8080
python -m uvicorn backend.api.app:create_app --factory --host 127.0.0.1 --port 8000
python -m streamlit run frontend/app.py --server.address 127.0.0.1 --server.port 8501
```

Stop services launched by the PowerShell script with:

```powershell
.\stop_dev.ps1
```

## API overview

FastAPI interactive documentation is available at `http://localhost:8000/docs`. Main route groups include:

- `GET /health`, `GET /api/status`, and `GET /api/config` for service and configuration status.
- `POST /api/connect` for validating and saving a repository connection.
- `/api/repository/*` for overview, files, tree, issues, pull requests, and health data.
- `POST /api/llm/chat` and `POST /api/llm/test` for chat and model checks.
- `POST /api/analyze/issue`, `/api/analyze/pr`, and `/api/analyze/code` for analysis workflows.
- `/api/repositories/history` and `/api/analysis/history` for local history.

See `backend/api/router.py` and the interactive API docs for request and response details.

## MCP

The MCP server provides repository browsing, issue and pull request retrieval, and code-analysis tools to MCP clients. The development script serves Streamable HTTP at `http://localhost:8080/mcp`; `http://localhost:8080/health` reports server status and available tools. The server also supports stdio transport with `python -m mcp_server.server --transport stdio`.

## Tests and checks

Run the test suite with:

```powershell
python -m pytest tests -q
```

Compile the application and tests with:

```powershell
python -m compileall -q ai_engine backend frontend mcp_server tests
```

Check installed dependency consistency with:

```powershell
python -m pip check
```
## Application Screenshots

### Dashboard

The dashboard brings repository health, activity, languages, and issue and pull request counts together.

![Dashboard](docs/screenshots/Dashboard.png)

### AI Assistant

Ask questions about a repository with optional live repository context and the configured language model.

![AI Assistant](docs/screenshots/AI%20Assistant.png)

### Code Analyzer

Review source files with static code metrics and AI-generated feedback.

![Code Analyzer](docs/screenshots/Code%20Analyzer.png)

### Issue Analyzer

Inspect GitHub issues and get AI-assisted summaries, triage, and suggested next steps.

![Issue Analyzer](docs/screenshots/Issue%20Analyzer.png)

### Repository Explorer

Browse repository folders and files, then open selected code for analysis.

![Repository Explorer](docs/screenshots/Repository%20Explorer.png)

### Repository Health

See the weighted repository health score and the GitHub data behind its dimensions.

![Repository Health](docs/screenshots/Repository%20Health.png)

## Known limitations

- AI features depend on the configured model provider. The default Ollama model runs locally, but larger files and pull request diffs may be truncated to fit the prompt.
- Live repository features need access to GitHub's API. Search-based counts have separate rate limits; unavailable values are shown as unavailable and excluded from the health score.
- SQLite history is local and intended for a single-user development setup. The UI does not currently provide saved chat-session reload or full analysis-output history.
- MCP's health snapshot is compact; the full weighted health report is available through FastAPI and the UI.
