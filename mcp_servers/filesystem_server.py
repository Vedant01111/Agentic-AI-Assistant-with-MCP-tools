"""
Filesystem MCP server.

Exposes a small, sandboxed set of file operations as MCP tools so an agent
can list, read, and write files without getting raw filesystem access.
Every path is resolved against SANDBOX_DIR and anything that tries to
escape it (e.g. via "..") is rejected.

Run directly for local testing:
    python mcp_servers/filesystem_server.py
It communicates over stdio, so in normal use it is launched as a subprocess
by the agent (see agent/orchestrator.py), not run standalone.
"""

import os
from pathlib import Path

from mcp.server.fastmcp import FastMCP

# All file operations are confined to this directory.
SANDBOX_DIR = Path(__file__).resolve().parent.parent / "sandbox_files"
SANDBOX_DIR.mkdir(parents=True, exist_ok=True)

mcp = FastMCP("filesystem")


def _resolve_safe_path(relative_path: str) -> Path:
    """Resolve a user-supplied relative path against the sandbox and make
    sure it can't escape it."""
    candidate = (SANDBOX_DIR / relative_path).resolve()
    if SANDBOX_DIR not in candidate.parents and candidate != SANDBOX_DIR:
        raise ValueError(
            f"Path '{relative_path}' resolves outside the sandbox directory "
            "and was rejected."
        )
    return candidate


@mcp.tool()
def list_files(subdirectory: str = "") -> str:
    """List files and folders inside the sandbox (optionally inside a
    subdirectory of it). Returns a newline-separated list of relative paths."""
    target = _resolve_safe_path(subdirectory)
    if not target.exists():
        return f"No such directory: {subdirectory or '.'}"
    entries = sorted(p.relative_to(SANDBOX_DIR).as_posix() for p in target.iterdir())
    return "\n".join(entries) if entries else "(empty directory)"


@mcp.tool()
def read_file(relative_path: str) -> str:
    """Read and return the text content of a file inside the sandbox."""
    target = _resolve_safe_path(relative_path)
    if not target.exists() or not target.is_file():
        return f"No such file: {relative_path}"
    try:
        return target.read_text(encoding="utf-8")
    except UnicodeDecodeError:
        return f"File '{relative_path}' is not readable as text (binary file)."


@mcp.tool()
def write_file(relative_path: str, content: str) -> str:
    """Write text content to a file inside the sandbox, creating parent
    directories as needed. Overwrites the file if it already exists."""
    target = _resolve_safe_path(relative_path)
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(content, encoding="utf-8")
    return f"Wrote {len(content)} characters to {relative_path}"


if __name__ == "__main__":
    mcp.run(transport="stdio")
