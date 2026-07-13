# Agentic AI assistant with MCP tools

A LangGraph-based agent that reasons over multiple turns and dynamically calls
external tools — a sandboxed filesystem and live web search — through the
[Model Context Protocol](https://modelcontextprotocol.io) (MCP). Served via a
Streamlit chat UI.

## Architecture

```
User (chat UI)
      |
      v
Streamlit app (app.py)
      |
      v
LangGraph ReAct agent  <---->  Groq API (reasoning, free tier)
      |  (MCP client, stdio)
      |------------------------------|
      v                              v
Filesystem MCP server        Search MCP server
(list/read/write files,      (Tavily web search,
 sandboxed to one folder)     mcp_servers/search_server.py)
```

Each MCP server is a standalone script launched as a subprocess by the agent
via `langchain-mcp-adapters`' `MultiServerMCPClient`. The agent discovers
their tools automatically at startup — you can add a third server without
touching the agent code, just by adding an entry to `MCP_SERVERS_CONFIG` in
`agent/orchestrator.py`.

## Project structure

```
agentic-mcp-assistant/
├── app.py                        # Streamlit chat UI
├── agent/
│   └── orchestrator.py           # LangGraph agent + MCP wiring + memory
├── mcp_servers/
│   ├── filesystem_server.py      # Sandboxed file read/write/list
│   └── search_server.py          # Tavily web search
├── sandbox_files/                # Files the filesystem tool can touch
├── requirements.txt
├── Dockerfile
├── .env.example
└── .gitignore
```

## Setup

1. **Clone and enter the repo**
   ```bash
   git clone <your-repo-url>
   cd agentic-mcp-assistant
   ```

2. **Create a virtual environment and install dependencies**
   ```bash
   python -m venv .venv
   venv\Scripts\activate
   pip install -r requirements.txt
   ```

3. **Set up your API keys**
   ```bash
   cp .env.example .env
   ```
   Then edit `.env` and add:
   - `GROQ_API_KEY` — required, powers the agent's reasoning. Free tier — sign up at [console.groq.com](https://console.groq.com)
   - `TAVILY_API_KEY` — required for web search (free tier at [tavily.com](https://tavily.com))

   Both providers have genuinely free tiers, so this project costs nothing to run and demo.

4. **(Optional) Sanity-check the filesystem MCP server on its own**
   ```bash
   python mcp_servers/filesystem_server.py
   ```
   It will sit waiting for stdio input — that's expected, it's designed to be
   launched by the agent, not run interactively. Ctrl+C to exit.

5. **Run the app**
   ```bash
   streamlit run app.py
   ```
   Open the local URL Streamlit prints (usually `http://localhost:8501`).

## Example things to ask it

- "Search the web for the latest LangGraph release notes"
- "Write a file called notes.txt with a 3-line summary of what MCP is"
- "List the files in the sandbox, then read notes.txt back to me"
- "Search for today's top AI news and save a one-paragraph summary to news.txt"
  (this one chains both tools in a single turn)

## Running with Docker

```bash
docker build -t agentic-mcp-assistant .
docker run -p 8501:8501 --env-file .env agentic-mcp-assistant
```

## Deploying

- **Streamlit Community Cloud**: push this repo to GitHub, connect it at
  [share.streamlit.io](https://share.streamlit.io), and add `GROQ_API_KEY`
  and `TAVILY_API_KEY` as secrets in the app settings.
- **Render / Railway / Fly.io**: use the included `Dockerfile` directly and
  set the same two environment variables.

## How it works (implementation notes)

- **Tool discovery**: `MultiServerMCPClient` in `agent/orchestrator.py` spins
  up both MCP servers as subprocesses over stdio and calls `get_tools()`,
  which converts each MCP tool into a LangChain-compatible tool automatically.
- **Reasoning loop**: `create_react_agent` from `langgraph.prebuilt` implements
  the think → call a tool → observe → repeat loop, so the agent can chain
  multiple tool calls in one turn (e.g. search, then write the result to a file).
- **Memory**: `MemorySaver` gives each browser session (keyed by a random
  `thread_id` in `app.py`) its own conversation history, so follow-up
  questions have context without you managing it manually.
- **Safety**: the filesystem tool resolves every path against a sandbox
  directory and rejects anything that tries to escape it (e.g. `../../etc`).

## Extending this project

- Add another MCP server (e.g. a calendar or email tool) — just add it to
  `MCP_SERVERS_CONFIG`, no other code changes needed.
- Swap `ChatGroq` for `ChatOpenAI` or `ChatAnthropic` in `agent/orchestrator.py`
  if you later want a paid, higher-quality model instead of the free tier.
- Add request/tool-call logging for observability before deploying anywhere
  public.
