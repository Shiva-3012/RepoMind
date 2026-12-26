# Repository notes

This file describes the current project layout. The earlier `src/` scaffold contained planning placeholders; the implemented application now lives in `ai_engine/`, `backend/`, `frontend/`, and `mcp_server/`.

## Current implementation

- `frontend/`: Streamlit app and feature pages.
- `backend/`: FastAPI app, API routes, GitHub and health services, settings, database, and models.
- `ai_engine/`: Ollama and optional provider clients plus analysis orchestration.
- `mcp_server/`: MCP server, GitHub client, and tool registration.
- `tests/`: current pytest suite.
- `docs/architecture.md`: application flow and module responsibilities.

See the root [README](../README.md) for setup, configuration, service commands, API overview, and known limitations.
