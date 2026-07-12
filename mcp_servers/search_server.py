"""
Web search MCP server.

Wraps the Tavily search API as a single MCP tool. Requires TAVILY_API_KEY
to be set in the environment (see .env.example).

Run directly for local testing:
    python mcp_servers/search_server.py
In normal use it is launched as a subprocess by the agent (see
agent/orchestrator.py), not run standalone.
"""

import os
from pathlib import Path

from dotenv import load_dotenv
from mcp.server.fastmcp import FastMCP
from tavily import TavilyClient

PROJECT_ROOT = Path(__file__).resolve().parent.parent
load_dotenv(PROJECT_ROOT / ".env")

TAVILY_API_KEY = os.environ.get("TAVILY_API_KEY")

mcp = FastMCP("search")
_client: TavilyClient | None = TavilyClient(api_key=TAVILY_API_KEY) if TAVILY_API_KEY else None


@mcp.tool()
def web_search(query: str, max_results: int = 5) -> str:
    """Search the live web for a query and return a short list of results
    (title, url, and a snippet) formatted as text."""
    if _client is None:
        return (
            "Search is not configured: TAVILY_API_KEY is missing. "
            "Add it to your .env file to enable web search."
        )

    response = _client.search(query=query, max_results=max_results)
    results = response.get("results", [])
    if not results:
        return f"No results found for: {query}"

    lines = []
    for i, r in enumerate(results, start=1):
        lines.append(f"{i}. {r.get('title', 'Untitled')}\n   {r.get('url', '')}\n   {r.get('content', '')[:250]}")
    return "\n\n".join(lines)


if __name__ == "__main__":
    mcp.run(transport="stdio")
