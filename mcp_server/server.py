"""MCP Server - RepoMind Tool Server (MCP SDK v2)."""
import argparse
import asyncio
import logging
from typing import Dict

import uvicorn
from mcp.server import MCPServer
from starlette.requests import Request
from starlette.responses import JSONResponse

from .config import get_mcp_settings
from .tools import (
    register_analysis_tools,
    register_issue_pr_tools,
    register_repository_tools,
)

logger = logging.getLogger("repomind.mcp")


class RepoMindMCPServer:
    """MCP server exposing real GitHub repository and analysis tools."""

    def __init__(self) -> None:
        self.settings = get_mcp_settings()
        self.mcp = MCPServer(
            name=self.settings.mcp_server_name,
            version=self.settings.mcp_server_version,
            instructions=(
                "RepoMind MCP Server provides real GitHub repository inspection, "
                "file browsing, issue/PR retrieval, and static code analysis tools."
            ),
        )
        self.tools: Dict[str, object] = {}
        self._register_tools()
        self._register_health_route()

    def _register_tools(self) -> None:
        self.tools.update(register_repository_tools(self.mcp))
        self.tools.update(register_issue_pr_tools(self.mcp))
        self.tools.update(register_analysis_tools(self.mcp))
        logger.info("Registered %d MCP tools", len(self.tools))

    def _register_health_route(self) -> None:
        @self.mcp.custom_route("/health", methods=["GET"])
        async def health(_: Request) -> JSONResponse:
            return JSONResponse(
                {
                    "status": "healthy",
                    "server": self.settings.mcp_server_name,
                    "version": self.settings.mcp_server_version,
                    "tools_count": len(self.tools),
                    "tools": sorted(self.tools.keys()),
                }
            )

    def create_http_app(self):
        """Return the Streamable HTTP ASGI app including /health."""
        return self.mcp.streamable_http_app()

    async def run_stdio(self) -> None:
        """Run over stdio transport (for external MCP clients)."""
        logger.info("Starting %s over stdio", self.settings.mcp_server_name)
        await self.mcp.run_stdio_async()


def create_mcp_app():
    """Factory for uvicorn."""
    return RepoMindMCPServer().create_http_app()


def main() -> None:
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    )
    settings = get_mcp_settings()

    parser = argparse.ArgumentParser(description="RepoMind MCP Server")
    parser.add_argument(
        "--transport",
        choices=["http", "stdio"],
        default="http",
        help="Transport protocol (default: http on configured host/port)",
    )
    parser.add_argument("--host", default=settings.mcp_host)
    parser.add_argument("--port", type=int, default=settings.mcp_port)
    args = parser.parse_args()

    server = RepoMindMCPServer()
    if args.transport == "stdio":
        asyncio.run(server.run_stdio())
    else:
        host = "127.0.0.1" if args.host == "localhost" else args.host
        logger.info(
            "Starting %s HTTP server on http://%s:%d (health: /health, mcp: /mcp)",
            settings.mcp_server_name,
            host,
            args.port,
        )
        uvicorn.run(server.create_http_app(), host=host, port=args.port, log_level="info")


if __name__ == "__main__":
    main()
