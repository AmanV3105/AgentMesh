# Run AgentMesh from a ChatGPT topic prompt

The server uses the standalone **FastMCP** package (`from fastmcp import FastMCP`). The standard MCP endpoint is `/mcp` on the AgentMesh MCP server (port 8001 locally). It exposes the complete research lifecycle, not just file operations. ChatGPT selects the MCP tools; the existing Groq agents execute the research workflow. Groq, Tavily, and optional LangSmith keys remain on the server in `.env`.

## Start the application

From the project root, activate `.venv` and install the current dependencies if needed:

```bash
source .venv/bin/activate
pip install -e '.[dev]'
python -m mcp_server.server
```

Provide GROQ_API_KEY, LLM_MODEL, and TAVILY_API_KEY in `.env`. This one server executes the full workflow and local file operations; the separate REST API process on port 8000 is not required for MCP use.

Start the server with `python -m mcp_server.server` and connect to its `/mcp` endpoint. Endpoint access, HTTPS, and authentication are managed by your hosting setup.

## Tools ChatGPT discovers

| Tool | Purpose |
|---|---|
| `start_research(topic, max_iterations=10)` | Start supervisor → researcher → analyst → writer → reviewer; return task_id |
| `get_research_status(task_id, wait_seconds=10)` | Wait up to 20 seconds and check running/completed/failed/awaiting_approval |
| `get_research_result(task_id)` | Return report, reviewer feedback, estimated cost, errors, and iteration count |
| `respond_to_approval(task_id, approved, reason="")` | Apply your explicit approval/denial to the saved file-write request and resume |

A topic runs through the existing full graph, including retries, token truncation, reviewer revisions, cost tracking, and optional LangSmith tracing. MCP is another entry point to the same run handlers; it does not implement a second agent workflow. The tool descriptions and server instructions tell the model which tool to call next and to retain the task ID.

Agents read/write workspace files using local Python functions in src/tools/files.py. WORKSPACE_ROOT configures the directory. File paths are validated and writes still require workflow approval. Only the four workflow tools are exposed through MCP; there are no custom HTTP routes or internal file HTTP client.

## Expected conversation

After adding the server to ChatGPT and selecting it for your conversation, try:

> Use AgentMesh to research Notion's main features, target users, and competitors. Run the complete research workflow and give me its final report. Ask me before saving any file.

The intended tool sequence is:

```text
ChatGPT: start_research(topic="...")
Server: task_id=..., status=started
ChatGPT: get_research_status(task_id=...)
Server: running
ChatGPT: get_research_status(task_id=...)
Server: completed
ChatGPT: get_research_result(task_id=...)
Server: report + feedback + estimated cost + errors
ChatGPT: presents the returned report
```

If a write is requested, status includes pending_tool_calls with the exact path/content. ChatGPT should show that proposed action and ask you. It then sends your choice to respond_to_approval and checks status again. Denial skips the file write but allows the report workflow to continue. No file-write request means no approval turn is necessary.

ChatGPT chooses tool calls, so automatic multi-call continuation depends on the client/model. The server instructions support the sequence but cannot guarantee model behavior. If it stops after starting a task, say: "Check that task and retrieve the final report." A long task may need another turn. Do not start another research task just to check the first one.

## Important execution details

- Run state remains in memory. Restarting the MCP server loses all task IDs/results/pending approvals.
- `.env.example` sets `FASTMCP_STATELESS_HTTP=true` and `FASTMCP_JSON_RESPONSE=true`; native FastMCP reads these settings. Application jobs remain in the one running Python process. Use one server worker for this implementation.
- A separate REST process has its own memory. To query an MCP-started task, use these MCP tools rather than the other process's REST endpoints.
- Status is saved when graph invocation returns, rather than after every node; the detailed progress fields can lag.
- Background runs survive individual tool calls. The bounded status wait does not cancel a running workflow.
- The supervisor can stop at its iteration limit, so completed does not guarantee that review passed. Check feedback, errors, and report contents.
- Tool annotations distinguish read-only checks from starting work and approving writes. Annotations describe behavior; deployment authorization is separate.

## Verification

```bash
python -m pytest tests/test_mcp_workflow.py -v
```

These tests exercise FastMCP Client tool calls and Streamable HTTP initialization/list/call messages. They cover the full graph, Tavily tool use, reviewer revisions, actual workspace writes with approval and denial, bounded polling, invalid input/unknown IDs, and provider failure reporting. Model/search responses are mocked; the tests do not establish live ChatGPT connectivity or live model/search quality.

OpenAI documents [connecting custom MCP servers](https://developers.openai.com/api/docs/guides/custom-mcp-server) and [testing tool discovery and selection](https://developers.openai.com/plugins/deploy/connect-chatgpt). The [FastMCP HTTP deployment guide](https://gofastmcp.com/docs/deployment/http) describes HTTP applications and lifespan management. This repository uses standalone FastMCP 4.x, including compatibility with the tested initialize/tools/list/tools/call messages.
