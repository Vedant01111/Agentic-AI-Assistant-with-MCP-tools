"""
Agent orchestrator.

Connects to the local MCP servers (filesystem, search), loads their tools,
and wires them into a LangGraph ReAct agent with per-conversation memory.

This module exposes a single async entry point, `run_turn`, that the
Streamlit UI (or a CLI) can call for each user message.
"""

import os
import sys
from pathlib import Path

from dotenv import load_dotenv
from langchain_groq import ChatGroq
from langchain_mcp_adapters.client import MultiServerMCPClient
from langgraph.checkpoint.memory import MemorySaver
from langgraph.prebuilt import create_react_agent

PROJECT_ROOT = Path(__file__).resolve().parent.parent

# Load .env explicitly from the project root rather than relying on the
# current working directory — Streamlit on Windows doesn't always launch
# from the folder you expect.
load_dotenv(PROJECT_ROOT / ".env")

if not os.environ.get("GROQ_API_KEY"):
    raise RuntimeError(
        "GROQ_API_KEY is not set. Make sure a file named exactly '.env' "
        f"(not '.env.txt' or '.env.example') exists at {PROJECT_ROOT} "
        "and contains a line like: GROQ_API_KEY=gsk_..."
    )
FILESYSTEM_SERVER = PROJECT_ROOT / "mcp_servers" / "filesystem_server.py"
SEARCH_SERVER = PROJECT_ROOT / "mcp_servers" / "search_server.py"

SYSTEM_PROMPT = (
    "You are a helpful assistant with access to two tools: a sandboxed "
    "filesystem (list_files, read_file, write_file) and a web search tool "
    "(web_search). Use tools when they would make your answer more "
    "accurate or when the user explicitly asks you to search or work with "
    "files. Think step by step, and when a task needs more than one tool "
    "call, chain them together rather than stopping after the first result. "
    "Be concise in your final answer."
)

MCP_SERVERS_CONFIG = {
    "filesystem": {
        "command": sys.executable,
        "args": [str(FILESYSTEM_SERVER)],
        "transport": "stdio",
    },
    "search": {
        "command": sys.executable,
        "args": [str(SEARCH_SERVER)],
        "transport": "stdio",
    },
}

# Module-level singletons so we don't reconnect to the MCP servers on every
# single message — built lazily on first use.
_agent = None
_checkpointer = MemorySaver()


async def get_agent():
    """Build (once) and return the LangGraph ReAct agent with MCP tools
    attached."""
    global _agent
    if _agent is not None:
        return _agent

    client = MultiServerMCPClient(MCP_SERVERS_CONFIG)
    tools = await client.get_tools()

    # openai/gpt-oss-20b is Groq's current recommended general-purpose model
    # with tool-calling support and a generous free tier. Swap in
    # "openai/gpt-oss-120b" via GROQ_MODEL if you want stronger reasoning
    # at the cost of a bit more latency.
    model = ChatGroq(
        model=os.environ.get("GROQ_MODEL", "openai/gpt-oss-20b"),
        temperature=0,
    )

    _agent = create_react_agent(
        model,
        tools,
        prompt=SYSTEM_PROMPT,
        checkpointer=_checkpointer,
    )
    return _agent


async def run_turn(user_message: str, thread_id: str = "default") -> str:
    """Run one conversational turn and return the assistant's final text
    response. `thread_id` scopes memory to a single conversation, so
    different Streamlit sessions can keep separate histories."""
    agent = await get_agent()
    config = {"configurable": {"thread_id": thread_id}}

    result = await agent.ainvoke(
        {"messages": [{"role": "user", "content": user_message}]},
        config=config,
    )

    final_message = result["messages"][-1]
    return final_message.content
