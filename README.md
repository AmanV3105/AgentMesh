# AgentMesh

AgentMesh is a multi-agent competitive research prototype with REST and standard MCP entry points. Give it a company or market question; it gathers findings, analyzes them, drafts a report, and reviews the draft. A supervisor routes between four specialists using LangGraph shared state.

Start with the [beginner walkthrough and interview guide](docs/PROJECT_WALKTHROUGH.md). It explains the final code, limitations, testing exercises, and interview answers. The [code reference](docs/CODE_REFERENCE.md) maps every Python class and function to its source.

```mermaid
flowchart TD
  API[FastAPI: start task] --> S[Supervisor]
  S --> R[Researcher: search and files]
  S --> A[Analyst: structured insights]
  S --> W[Writer: draft or revision]
  S --> V[Reviewer: quality feedback]
  R --> S
  A --> S
  W --> S
  V --> S
  S --> F[Finalize report and estimated cost]
  S --> G[Approval gate]
  G --> H[Return saved state while awaiting human]
  H --> P[POST approve or deny]
  P --> G
  G --> S
```

Agents run sequentially. The standalone `fastmcp` package exposes four workflow tools at `/mcp`. Agents call Tavily for search and local Python functions for workspace file access. File writes require workflow approval; there are no custom MCP HTTP routes or internal file HTTP client.

## Run locally

Python 3.11 or later is required; Python 3.12 was used for verification.

```bash
python3.12 -m venv .venv
source .venv/bin/activate
pip install -e '.[dev]'
cp .env.example .env
```

Edit `.env`: provide `GROQ_API_KEY` and set `LLM_MODEL=qwen/qwen3.8-27b` (or another Groq model supporting tools and `reasoning_format=parsed`). Every agent uses the same Groq configuration. Tracing is disabled by default. To enable it, set `LANGSMITH_TRACING=true`, `LANGSMITH_API_KEY`, and `LANGSMITH_PROJECT`. `LANGSMITH_ENDPOINT` selects your LangSmith API endpoint. Nothing starts LangSmith locally. Set `TAVILY_API_KEY` for web search. The first tiktoken use downloads tokenizer data, so initialize it before an offline demo.

For ChatGPT/MCP:

```bash
source .venv/bin/activate
python -m mcp_server.server
```

For Swagger/REST (an independent entry point; MCP does not need it):

```bash
source .venv/bin/activate
uvicorn src.main:app --host 127.0.0.1 --port 8000
```

Open `http://localhost:8000/docs`, or use the supplied Postman collection.

```bash
curl http://localhost:8000/api/v1/health
curl -X POST http://localhost:8000/api/v1/run \
  -H 'Content-Type: application/json' \
  -d '{"query":"Analyze the competitive position of a company of your choice","max_iterations":10}'
# Substitute the returned ID in these URLs:
curl http://localhost:8000/api/v1/run/TASK_ID
curl http://localhost:8000/api/v1/run/TASK_ID/result
# Only when status says awaiting_approval:
curl -X POST http://localhost:8000/api/v1/run/TASK_ID/approve \
  -H 'Content-Type: application/json' -d '{"approved":true}'
```

No database is used. Runs, results, errors, and pending approvals stay in process memory and are lost when the server restarts. There are no embeddings or vector database in this project; an OpenRouter key is therefore unnecessary. If an embedding feature is added later, use OpenRouter credentials/base URL for it.

Real runs use the Groq API. Automated tests mock LLMs and do not require API keys.

```bash
python -m pytest -q
ruff check src tests mcp_server --select E9,F
```

Alternatively, after configuring `.env`, `docker compose up --build` starts the independent REST and MCP services. Both mount the same workspace volume. Docker stores agent files in a named volume mounted at `/workspace`; local files default to `/tmp/mcp_workspace`. File arguments should be workspace-relative, such as `reports/report.md`.

## Boundaries

Run state and background tasks live in one process and are lost on restart. Use a single API worker; multi-worker execution coordination is not implemented. Status fields update when graph execution returns, rather than after each node. The approval gate re-invokes the saved in-memory state; it does not use a persistent LangGraph checkpointer. Input truncation is not a strict total-token or spending cap. Model confidence is self-reported, and review is not independent fact verification. A run can finalize at its iteration limit with a partial/unreviewed draft. No measured latency, cost improvement, or completion-rate benchmark is supplied.

See [architecture choices](DECISIONS.md) for trade-offs and next improvements.

## Provider settings

```dotenv
GROQ_API_KEY=your-groq-key
LLM_MODEL=qwen/qwen3.8-27b
```

The model identifier and its tool support are listed in [Groq's model documentation](https://console.groq.com/docs/model/qwen/qwen3.8-27b). Integration uses [LangChain ChatGroq](https://docs.langchain.com/oss/python/integrations/chat/groq). Price estimates in `.env.example` match that model's documented rates when configured; update them when changing the model. Token counting uses a generic tiktoken fallback for Qwen and is only an approximation.

## Optional LangSmith tracing

```dotenv
LANGSMITH_TRACING=true
LANGSMITH_API_KEY=your-langsmith-api-key
LANGSMITH_PROJECT=agentmesh
LANGSMITH_ENDPOINT=https://api.smith.langchain.com
```

Restart the API after editing `.env`. Start a run and open your LangSmith project to inspect the graph execution and its nested node, model, and tool runs. Runs carry `task_id` metadata; approval resumes create another graph execution with the same task ID. Model and tool inputs/outputs are sent to LangSmith when tracing is enabled. The local cost ledger remains available through the API independently of tracing. LangSmith does not provide application-state persistence here: restarting the API still loses all in-memory runs.

The implementation follows [LangSmith's programmatic tracing configuration](https://docs.langchain.com/langsmith/trace-without-env-vars). Missing credentials or a false tracing flag disable the application tracing context. Automated tests mock trace submission; live delivery requires your account/key.

## Run the whole workflow from ChatGPT

Connect ChatGPT to the MCP server's **`/mcp`** endpoint (port 8001 locally). It discovers `start_research`, `get_research_status`, `get_research_result`, and `respond_to_approval`. A topic prompt can start the full Groq-agent graph; ChatGPT then checks status and fetches the report through MCP. No separate REST API process is needed for this path. See the [MCP workflow guide](docs/MCP_CHATGPT.md) for the exact tool sequence, example prompt, and tests.
