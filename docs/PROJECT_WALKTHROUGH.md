# AgentMesh: learn the final project

## 1. Motive and your interview introduction

Researching a company manually involves searching sources, extracting facts, drawing conclusions, writing a report, and checking it. AgentMesh separates these steps into specialist AI roles and coordinates them through a shared state object.

A suitable 45-second explanation:

> AgentMesh is a Python research-report prototype exposed through FastAPI. A LangGraph supervisor coordinates a researcher, analyst, writer, and reviewer. Each role has a separate prompt and reads or updates typed shared state. The researcher can search the web, and file operations use local Python functions limited to a configured workspace. A standard MCP endpoint also exposes the complete workflow to ChatGPT. The writer can revise its report based on reviewer feedback. File writes require human approval. The system also estimates LLM cost, truncates long inputs, retries specialist failures, and optionally sends native graph/model/tool traces to LangSmith. All roles use Groq with an environment-selected Qwen model. Runs stay in memory with no database. Its current limits include in-memory state, sequential execution, and no automatic recovery after restart.

Describe features you can demonstrate. Do not claim performance gains, full production readiness, parallel agents, durable checkpoints, or fact-checking guarantees.

## 2. Vocabulary before reading code

| Term | Plain meaning in this project |
|---|---|
| LLM | The external language model generating text or tool requests |
| Agent | A role-specific prompt plus code that prepares inputs and interprets outputs |
| Node | One function executed by the graph |
| Edge | A connection deciding what function runs next |
| State | The shared notebook containing the task, intermediate work, and costs |
| Reducer | A rule for merging a node's update into existing state |
| Tool | An ordinary Python function described to the model using a schema |
| Tool calling | Model returns a function name and arguments; application code executes it |
| System prompt | Instructions defining the role and output format |
| Human message | The task/context sent to the model, even when constructed by the server |
| Token | A model text unit; not necessarily a whole word |
| Trace/span | A recorded operation with timing and metadata |
| JSON-RPC | JSON messages containing method, id, params, and result/error |
| Async | Execution can yield while waiting for an awaitable operation |
| Pydantic | Models that validate and parse structured data |
| Mock | A controlled replacement for an external dependency during a test |

The five roles are not five independently trained models. They usually call the same configured model with different instructions. They communicate through state rather than directly chatting with each other.

## 3. Follow one request end to end

Suppose the input is `Analyze Acme Corp competitive position`.

1. FastAPI validates the JSON using `RunRequest`.
2. `start_run` generates a UUID and creates `PipelineState` with the query and topic.
3. It stores the state in `_active_runs` and schedules `_execute` with `asyncio.create_task`. The response immediately returns a task ID.
4. The graph enters the supervisor. Its prompt includes a summary of what work already exists.
5. The supervisor requests `researcher`. Its conditional edge selects that node.
6. The researcher prepares a question and invokes the common LLM helper with tools enabled.
7. If the model asks for `web_search_tool`, application code executes the search and sends its result back as a `ToolMessage`. The model can then return findings JSON.
8. Researcher code converts findings into `ResearchFinding` objects and returns a partial state update. LangGraph appends these to state.
9. Supervisor runs again and normally selects analyst. Analyst converts findings into categorized insights.
10. Supervisor selects writer. Writer uses analysis to produce report text.
11. If writer requests a file write, its exact arguments are saved and the graph returns while awaiting approval. No write happens until approved.
12. Otherwise, supervisor selects reviewer. Reviewer produces feedback and a pass/revise decision.
13. If revision is needed, supervisor should select writer again. Writer includes feedback and previous draft in its next prompt.
14. After successful review, supervisor selects complete. Finalize copies the report and totals costs.
15. `_execute` stores the returned final state in memory. Status and result endpoints read it.

A normal run has **nine LLM calls**: five supervisor decisions and one call per specialist. Tool use and revisions add calls. With the default `max_iterations=5`, the fifth supervisor visit hits the limit before another LLM call, so the default straight path uses eight calls and finalizes. Use 10 in the demo to allow a revision cycle.

`iteration` counts supervisor decisions/visits, not LLM calls and not completed revision rounds. A max of 3 can stop before review. The limit is a safety stop, not proof of success.

## 4. Python patterns you will see repeatedly

- `from __future__ import annotations` postpones evaluation of type hints, helping forward references.
- `async def` defines an awaitable function. Calling it creates a coroutine; `await` runs/waits for it.
- `asyncio.create_task` schedules a coroutine while the request handler returns. It is not a durable worker queue.
- `str | None` means a string or no value. `dict[str, Any]` means string keys with flexible values.
- `Field(default_factory=list)` creates a new list per model instance. It avoids accidental shared mutable defaults.
- `@tool` converts a typed function and docstring into a model-callable LangChain tool.
- `@router.post(...)` registers an HTTP handler. `response_model` validates/serializes its response.
- `@asynccontextmanager` lets setup/cleanup surround `async with`. Code before `yield` enters; code after it cleans up.
- `try/except` handles failure; `finally` runs cleanup regardless of success.
- A list comprehension builds a new list; `join` combines strings; `[:3000]` limits characters, not tokens.
- `logging.getLogger(__name__)` labels messages with the module name.
- Leading `_` signals an internal implementation detail by convention, not enforced privacy.
- `__all__` lists intended exports. `__init__.py` files mark/initialize packages and may re-export names; they are not extra agents.

## 5. Configuration and startup

Read `src/config.py`, then `src/main.py`.

`Settings` extends `BaseSettings`. Defaults can be overridden with environment variables or `.env`; names such as `llm_model` correspond to `LLM_MODEL`. `extra=ignore` allows unrelated entries in `.env`. A module-level `settings` object is created on import, so changing environment variables later requires restarting or explicitly changing the object in a test.

Settings groups:

- `GROQ_API_KEY` authenticates all model calls; `LLM_MODEL` chooses the Groq model (default `qwen/qwen3.8-27b`).
- `TAVILY_API_KEY` enables Tavily, the only web-search provider.
- `LANGSMITH_TRACING=true` and `LANGSMITH_API_KEY` enable tracing. `LANGSMITH_PROJECT` groups runs; `LANGSMITH_ENDPOINT` selects the tracing API.
- WORKSPACE_ROOT configures the directory available to local file tools.
- Each role has an input-text token budget.
- Retry count/delay configure attempts and exponential waiting.
- Input/output prices estimate USD cost per million tokens. Configure these for your chosen model; the code does not fetch prices.

`main.py` configures logs, creates the FastAPI app, and attaches the router. `lifespan` initializes the optional LangSmith client at startup, yields while the server runs, and flushes queued traces in a worker thread on shutdown. `if __name__ == '__main__'` only runs when started as a module/script; it starts Uvicorn, the HTTP server. Using the documented `uvicorn src.main:app` command imports the same app without entering that block.

## 6. Models: the notebook and API contracts

Read `src/models/state.py` and `src/models/api.py`.

`AgentRole` is a string enum: five named values prevent spelling different role names throughout code.

`CostEntry` stores role, input/output tokens, and estimated cost. `ResearchFinding` stores source, content, and relevance constrained to 0–1. `AnalysisResult` stores category, summary, insight list, and confidence constrained to 0–1. `ReviewFeedback` stores section, 1–5 rating, feedback, and a revision flag. These score ranges validate shape, not correctness.

`PipelineState` fields:

| Group | Fields and why they exist |
|---|---|
| Identity | `task_id`, `query`, `company_or_topic`: which job and what to research |
| History | `messages`: accumulated summaries/messages; not automatically passed to every LLM call |
| Routing | `next_agent`, `iteration`, `max_iterations`: next destination and loop bound |
| Research | `research_findings`: accumulated source/content records |
| Analysis | `analysis_results`: accumulated structured insights |
| Draft | `draft_report`: latest writer output, replaced on revision |
| Review | `review_feedback`, `review_passed`: latest quality assessment |
| Final | `final_report`: accepted or last available report |
| Approval | `pending_approval`, `approval_context`, `approved`, `pending_tool_calls`: wait flag, reason, human choice, exact saved requests |
| Cost | `cost_ledger`, `total_cost_usd`: individual call costs and final sum |
| Errors | `errors`: accumulated recorded problems |
| Lifecycle | `completed`, `status`: terminal flag and display status |

`Annotated[list[ResearchFinding], operator.add]` means append updates to the previous list. For example, old findings `[A]` plus update `[B]` becomes `[A,B]`. Nodes must return only new entries for append fields; returning the full old list would duplicate it. The same applies to analysis, costs, and errors.

`messages` uses LangGraph's `add_messages`, which merges message IDs and appends new messages. Ordinary fields such as `draft_report` and `review_feedback` replace their prior values. `ConfigDict(arbitrary_types_allowed=True)` permits nonstandard Python objects in state.

API schemas:

- `RunRequest`: query, optional topic, and max iterations constrained to 1–20. Query is currently allowed to be empty; stronger input validation is a future improvement.
- `RunResponse`: start acknowledgment or result containing report, cost ledger, feedback, iteration count, and errors.
- `RunStatus`: compact progress/approval response.
- `ApprovalRequest`: approved boolean and optional reason. Task ID comes from the URL.
- `ApprovalResponse`: task ID, acknowledgment status, and message.

## 7. HTTP layer: src/api/routes.py

`router` prefixes all endpoints with `/api/v1`. `_active_runs` maps task IDs to in-memory state and background asyncio task handles. No database is used, and restarting the API clears all runs.

`_load_run`: look up a task in the dictionary and return its state. Unknown IDs return HTTP 404.

`start_run`: generate ID → create initial state with running status → add it to the dictionary → schedule `_execute` → return started acknowledgment.

`_execute`: enter trace_pipeline with the task ID, await the graph, convert dictionary results into PipelineState, and replace the saved in-memory state. On exceptions, record failed status and errors and clear the pending approval flag. This common helper serves initial runs and approval resumes.

`get_run_status`: read saved state and return status, routing/iteration, pending approval, estimated saved cost, and errors.

State is updated when graph execution returns, not after each node. During execution, current_agent, iteration, and cost can still show initial/previous values. There is no streaming progress API.

`get_run_result`: return the saved report, costs, feedback, errors, and status. It can return unfinished state, so poll status before expecting a final report.

`approve_action`: load the in-memory run; reject concurrent execution with HTTP 409 and runs without pending approval with HTTP 400. Save the human choice, optional feedback, and running status. Keep pending_approval true until the gate processes the choice. Schedule `_execute` to start at the gate. The response acknowledges scheduling, not write completion.

`health_check`: fixed healthy response. It proves HTTP routing responds; it does not test Groq credentials or search.

## 8. Graph wiring: src/graph/builder.py

`StateGraph(PipelineState)` creates a graph with the shared model. `add_node` associates a name with a callable. Conditional entry starts at the approval gate when saved state has pending approval; otherwise it starts at supervisor.

`_route_after_supervisor`: pending approval wins; otherwise convert enum to text and map the requested role to a node. `complete` maps to finalize. Currently an unexpected destination also maps to finalize; stricter routing validation would improve correctness.

`_route_after_approval`: when still waiting, return LangGraph `END` to stop this invocation. After approval/denial, return supervisor.

`_wrap_with_retry`: call the retry helper around a specialist. If all attempts fail, append the error and let supervisor decide again. Four small wrapper functions provide distinct graph-node entry points for researcher, analyst, writer, and reviewer.

Every specialist has an unconditional edge back to supervisor. Finalize has an edge to `END`. These are sequential edges; there is no parallel fan-out.

`finalize_node`: sum ledger costs, select `final_report` or last `draft_report`, set completed/status, and return updates. It currently marks a run completed even when the iteration limit forced an incomplete result. In interview terms, completed means graph execution finished; it is not guaranteed quality acceptance. Inspect review_passed/errors/report as well.

`get_compiled_graph`: lazily compile once and cache the graph. A compiled graph is a reusable execution plan; individual state is supplied per invocation. There is no persistent checkpointer attached.

## 9. Shared LLM helper: src/agents/base.py

This is the most useful function to understand for a practical round.

`get_llm` always returns `ChatGroq` with `settings.llm_model`, `settings.groq_api_key`, and the supplied temperature. The default model is `qwen/qwen3.8-27b`; changing LLM_MODEL in .env and restarting changes it for every role. Temperature 0 reduces sampling variability without guaranteeing identical results. `reasoning_format="parsed"` keeps any provider reasoning separate from final content so JSON parsing reads the answer. Select a Groq model supporting tools and this format. There is no OpenAI/Anthropic fallback.

There are no embedding calls in this application, so no OpenRouter key is needed now. If a future feature needs OpenAI embeddings, use OpenRouter's API key and `https://openrouter.ai/api/v1` base URL, as requested; do not introduce direct OpenAI credentials.

`get_token_budget` maps each role to its configured budget.

Module-level guard, cost tracker, and registry objects are reused. `run_agent_llm` does the following:

1. Look up the role's budget and truncate the initial user text.
2. Construct the provider client and retrieve role-allowed tools.
3. If `bind_tools=True`, attach tool schemas to the model. Researcher and writer enable this; analyst/reviewer currently do not, even though their registry scopes include file reading.
4. Build two messages: role instructions as system message and context as human message. This helper does not include `state.messages` automatically.
5. Start token counters. Native tracing inherits the pipeline context set by the API.
6. Up to five times, call `llm.ainvoke(messages)` and add the response's usage metadata.
7. If there are no tool calls, exit the loop: the response is the answer.
8. If any call needs approval, save requested names/arguments and stop before executing the batch. Currently only writer has a write tool, and its node persists those requests in state.
9. For ordinary tool calls, find the allowed function and await it. Convert success or failure to a `ToolMessage` linked to the model's tool-call ID.
10. Append the assistant tool-request response and tool results to the local conversation, then ask the model again.
11. Record one cost entry for all turns in this role invocation and return content, cost, and tool results. Each model invocation receives task_id/agent metadata for native tracing.

The model proposes actions; Python owns permission checking and execution. A `ToolMessage` tells the model what actually happened. Without it, a tool call is just a request, not evidence that a tool ran.

Limits: unknown tool requests lack an explicit error reply; hitting the five-turn limit may return a tool-request response rather than a final answer; retries after a partially successful invocation can repeat work and leave unrecorded failed-attempt costs. These are useful next improvements.

## 10. The five agent modules

### Supervisor

`SUPERVISOR_SYSTEM_PROMPT` describes the desired sequence and JSON routing format. `supervisor_node` first bypasses LLM work if waiting for approval. It computes flags for existing findings, analysis, draft, and review; formats a concise state summary; and stops at the configured iteration limit.

Otherwise it asks the LLM for `next_agent`. `json.loads` turns JSON text into a Python dictionary. If parsing fails, a deterministic fallback chooses complete after passed review, writer after failed review, reviewer after draft, analyst after research, or researcher first. Successful JSON is currently trusted without validating the full workflow order. It returns the decision, one cost entry, a summary message, and incremented iteration.

### Researcher

The prompt requests source/content/relevance findings JSON and describes available search/read tools. `researcher_node` sends query/topic/existing-finding count, enables tools, parses returned JSON into `ResearchFinding` objects, and clamps scores to 0–1. On invalid JSON it stores the direct response as a finding, explicitly labeled as an LLM response. Successful raw tool results are also stored, limited to 2,000 characters each. It returns new findings and usage cost.

The summary field requested in the prompt is not consumed. A finding sourced from model text is not necessarily verified web evidence. A model may choose not to search. Relevance defaults are software heuristics, not measured retrieval quality.

### Analyst

The prompt asks for Market Position, Competitive Landscape, Strategic Direction, Financial Health, and Risks & Opportunities. `analyst_node` formats all findings and their sources, asks for structured analysis, parses category/summary/insights/confidence, and clamps confidence. On parse failure, it retains the first 500 characters as a general analysis. It returns new analysis records, cost, and a summary message. It does not perform numerical financial calculations itself.

### Writer

The prompt requests seven report sections and 800–1500 words; these are instructions, not programmatically enforced constraints. `writer_node` formats categorized analysis. If the latest review failed, it adds each section's feedback to the system prompt. It appends up to 3,000 characters of the previous draft to user context for revision.

It invokes the helper with tools. Normally content becomes draft text. If content is empty because the model requested a file write, it extracts draft text from the saved write arguments. It returns the new draft and cost. If a write needs approval it saves the exact pending tool requests and an explanation for the user. File persistence is optional; a report can finish entirely through API output.

### Reviewer

The prompt requests section ratings, feedback, revision flags, and overall pass. `reviewer_node` sends the draft and counts of findings/analysis. It parses feedback into validated models and clamps ratings to 1–5.

Passing requires `overall_pass` to be exactly true, nonempty feedback, and every section to have rating at least 3 with no revision flag. Invalid JSON or invalid values produce revision-needed feedback. On passing, it copies the draft to `final_report`; otherwise the final report is empty and the supervisor should request revision.

The reviewer sees counts rather than full source documents. It evaluates the report's apparent quality; it cannot independently prove claims are true. Research/analysis also have permissive parsing fallbacks, worth replacing with validated structured outputs later.

## 11. Human checkpoint: src/graph/checkpoints.py

`approval_gate_node` has three branches:

- `approved is None`: set waiting status and return. Routing ends this graph invocation; it does not block a server thread waiting for a person.
- True: execute saved file-write arguments, record execution errors, clear saved calls/approval flags, set running, and return to supervisor.
- False: execute no file write, record human rejection, clear flags, and continue.

The original implementation tried to recover tool calls from message history, but writer stored only a summary there. Saving exact arguments fixes this mismatch. Re-entering at the gate also avoids the supervisor consuming a new decision before approval is applied.

Pending approvals and exact write arguments stay in process memory. They are lost when the API restarts. Duplicate approval/concurrent request handling and durable exactly-once execution are further work.

## 12. Tools and the separate server

`src/tools/registry.py` contains static role scopes, all known tools, and the approval-required set. `ToolRegistry.__init__` copies the maps; `get_tools_for_agent` returns only allowed tool objects; `requires_approval` checks whether a name is in the write-approval set. There is no dynamic supervisor permission assignment.

`src/tools/web_search.py`:

- `web_search_tool`: require TAVILY_API_KEY, call Tavily, and convert results into title/url/snippet/relevance JSON. Missing credentials, search failures, and empty results raise errors. The common LLM helper converts that exception into a tool-error message, so the model may still generate an answer; evidence enforcement is not automatic.
- Tavily uses a synchronous SDK call inside an async function. It can block the event loop; an async client or thread offloading is a future improvement.

`src/tools/files.py` contains the local file tools:

- `resolve_workspace_path`: resolve the configured WORKSPACE_ROOT and requested path, then require the result to stay inside that directory. This rejects parent-directory and symlink escapes.
- `file_read_tool`: read the validated path as UTF-8 text.
- `file_write_tool`: validate the path, create missing parent directories, write UTF-8 text, and return a confirmation. The orchestration layer requires human approval before invoking it.

These are ordinary local functions exposed to the Groq agents through LangChain's @tool decorator. They are not separately exposed to ChatGPT. There is no network round trip for file access and no internal MCP client module.

`mcp_server/server.py` defines the FastMCP server and its four workflow tools, then starts it using mcp.run(transport="http", host="0.0.0.0", port=8001). Run `python -m mcp_server.server`. FastMCP provides the standard /mcp endpoint and manages HTTP startup. There are no custom HTTP routes or separate MCP health endpoint.

This is a learning/local service. Directory validation is useful, but not a substitute for authentication, quotas, atomic filesystem operations, symlink race defenses, or complete sandbox isolation.

## 13. Middleware: tokens and retries

`TokenBudgetGuard.__init__` selects the tiktoken encoding for a model, with o200k_base fallback for an unknown model. It selects settings.llm_model by default. Qwen is not natively tokenized by tiktoken here, so these counts are generic estimates rather than exact Groq billing counts.

`count_tokens` encodes text into integer token IDs and counts them. `truncate_to_budget(text,budget,reserve=500)` allows `budget-reserve` tokens; if nonpositive it returns an empty string. Short text passes unchanged; long text is encoded, sliced, decoded, and logged. Example: budget 1,000 and reserve 100 allow 900 tokens.

`check_budget` counts and raises `TokenBudgetExceeded` if too large. The exception stores agent, used, and budget. This helper is covered by tests but the runtime path uses truncation rather than calling check_budget. Keeping a tested validation utility is deliberate; it is not a second enforcement layer in production.

The reserved 500 does not guarantee enough space for system prompts/output. System prompt, later tool responses, and generated output are not controlled by initial-user-text truncation. Do not describe this as a hard spend limit.

`with_retry` is a generic async retry helper. `T` is a type variable preserving the called function's result type. It chooses configured or supplied attempts and base delay. It invokes `fn(*args, **kwargs)`, returns on success, and catches exceptions on failure. Delay is `base_delay * 2**(attempt-1)`: with base 1, waits are 1 then 2 seconds for 3 attempts. It uses `asyncio.sleep` so other work can proceed. After exhaustion it raises `RetryExhausted` containing agent, attempt count, and last error.

Despite the parameter name max_retries, 3 means **three total attempts**, not one initial attempt plus three retries. Current code retries all exceptions and has no jitter. Supervisor is not wrapped by this helper; specialist nodes are. Model SDKs may also have their own retries.

## 14. Observability and cost

`CostTracker` chooses configured prices unless explicit overrides are supplied; zero overrides are valid. `compute_cost` applies:

```text
USD = input_tokens / 1,000,000 × input_price
    + output_tokens / 1,000,000 × output_price
```

For input 1,000, output 500, and prices 2.50/10.00, cost is 0.0025 + 0.005 = **$0.0075**. This is an example using configured rates, not a claim about current provider pricing.

`record` returns a `CostEntry`; it does not maintain its own ledger. The graph stores entries via the append reducer. `aggregate` sums entries and rounds to six decimals. Costs exclude search fees, hosting, and usage lost on failed attempts. Missing usage metadata gives zero rather than an independent measured count.

In `src/observability/langsmith_client.py`, `get_langsmith` creates and caches one LangSmith Client. It returns None if LANGSMITH_TRACING is false, if the key is missing, or if initialization fails. `lru_cache(maxsize=1)` avoids constructing a client for each request. Restart after changing configuration.

`trace_pipeline(task_id)` is a context manager around graph invocation. It uses LangSmith's tracing_context with the configured client, enabled flag, project name, and task_id metadata. Native LangGraph and LangChain instrumentation records the graph and its nested node/model/tool operations. The context is restored when execution exits, including on errors. There are no custom no-op span classes or per-agent tracing wrappers to maintain.

`main.py` initializes the client and flushes its queued traces on shutdown using asyncio.to_thread. Model calls pass task_id and agent metadata. Usage is reported by the provider adapter; the custom CostTracker ledger remains separate and visible in API results whether tracing is enabled or disabled.

Each approval resume is a new graph invocation with the same task_id metadata, rather than a continuation of one persistent trace. LangSmith receives trace inputs/outputs when enabled; it is observability, not an application-state database. Runs still disappear from this API on restart.

Tracing settings and behavior follow [LangSmith's programmatic configuration guide](https://docs.langchain.com/langsmith/trace-without-env-vars). Automated tests validate client configuration and generated records using mocked submission, not live remote delivery.

## 15. Deployment/support files and package initializers

`pyproject.toml` contains name/version, Python requirement, runtime dependencies, dev tools, setuptools package discovery for src and mcp_server, pytest settings, and Ruff settings. LangChain core supplies messages/tools; langchain-groq supplies the Groq LLM adapter; LangGraph supplies orchestration. Setuptools builds/installs the package. Editable install points imports at your working tree.

`Dockerfile` builds a shared Python base, installs dependencies, copies source, and has two target images with different Uvicorn commands. Compose builds each target, maps ports, mounts the workspace volume at /workspace for both services, and runs the MCP server with python -m mcp_server.server. The services do not depend on each other.

`.env.example` documents configuration without real secrets. `.gitignore` excludes actual .env, environments, caches, and generated files. `.dockerignore` reduces build context. `postman_collection/AgentMesh.postman_collection.json` is a manual API client collection, not runtime Python. Use its run/status/result/approve requests; the older approval task_id body field is harmless but unnecessary because the URL selects the task.

Package `__init__.py` files re-export selected functions/classes through `__all__` or are empty markers. They contain no extra pipeline logic. Empty package markers and public server endpoints are retained even if no Python caller refers to them directly.

## 16. Tests: how to understand and run them

`tests/conftest.py` supplies fixtures. The autouse fixtures disable external LangSmith tracing, clear the cached tracing client, cancel remaining background tasks, and clear in-memory runs after each test. `async_client` uses httpx's ASGITransport to call the FastAPI app directly without opening a network port.

`tests/test_integration.py` builds a scripted sequence of model replies using MagicMock responses with content/usage/tool_calls. AsyncMock replaces real asynchronous model calls. Patching get_llm keeps all tests independent of external LLM keys.

- Full pipeline: feed researcher→analyst→writer→reviewer→complete responses and assert final state, review, nonempty report/findings/analysis, and costs across all roles.
- Iteration cap: repeatedly choose researcher and verify termination at the configured bound.
- Retry success: fail twice, succeed on the third attempt.
- Retry exhaustion: always fail and inspect the raised exception.
- Token truncation: long text must fit the available token count.
- Token validation: oversized input raises the exception.
- Cost: verify the formula and aggregation.
- Health API: exercise HTTP routing with the in-process client.
- Start API: confirm a task ID and started acknowledgment. This alone does not validate a live completed run.

`tests/test_regressions.py` checks exact saved write arguments through approve/deny API resumes, neighboring-directory path traversal, local file reads/writes within the configured workspace, rejection of malformed/empty/contradictory reviews, and zero model prices. Parametrization runs the same logic with multiple inputs.

Run:

```bash
source .venv/bin/activate
python -m pytest -q
python -m pytest tests/test_integration.py::test_full_pipeline_end_to_end -v
python -m pytest tests/test_regressions.py -v
ruff check src tests mcp_server --select E9,F
```

First-use tokenizer download needs Internet. Passing mocked tests proves local application behavior under scripted model outputs. It does not prove live model quality, search-provider availability, enabled remote LangSmith tracing, container startup, or live ChatGPT interoperability.

## 17. Practice before tomorrow

1. Read sections 1–4 and say the introduction aloud without looking.
2. Run the tests before entering real API keys. Open a full-pipeline test and trace each scripted response to its node.
3. Read state.py, builder.py, base.py, and routes.py in that order. These connect the project.
4. Choose the REST API for Swagger testing or the MCP server for ChatGPT. REST health is `/api/v1/health`; MCP is verified through initialization and tool discovery at `/mcp`.
5. Use `/docs` to start one small real research request with max_iterations 10. Poll status and inspect result/errors. This consumes paid model usage.
6. If no write is requested, that is normal; the writer can return text directly. The approval regression test provides a deterministic demonstration without relying on the model's choice.
7. Change the mocked reviewer to require revision; add writer/reviewer response pairs before complete; observe the revised draft. Extra responses must match the supervisor/worker call order.
8. Lower max_iterations and compare the final report/review. Explain why termination does not guarantee acceptance.
9. Read the output of the cost test and calculate $0.0075 yourself.
10. Explain one improvement you would implement next and why: persistent checkpoints/jobs or stronger structured output validation are good choices.

A practical exercise: add a deterministic validation step that rejects unsupported supervisor routes. Test malformed JSON, an unknown route, and complete before a reviewed draft. Another exercise: stream graph node updates into the API's saved state so status becomes accurate during execution. These are suggested exercises, not features already implemented.

## 18. Likely interview questions

**Why multiple agents?** Separate responsibilities, prompts, and typed outputs; inspect/retry stages and revise writing. Costs more calls. Quality improvement must be evaluated.

**Why LangGraph?** Explicit shared state and branching/revision edges fit this workflow. A plain sequence of functions could implement the straight path; graph structure helps when loops and approvals are included.

**Is this RAG?** It retrieves web/file context and generates from it, but has no embedding pipeline, vector database, chunk index, or similarity-search retriever. Describe it as tool-assisted retrieval and report generation rather than claiming a vector RAG stack.

**What makes a function an agent?** Here, a role prompt, prepared context, model invocation, and state update. Agent is an application abstraction, not a separate neural network trained in this repository.

**How do tools work?** bind_tools supplies schemas; the model returns a name/arguments; the application checks allowed tools, executes Python, and sends a ToolMessage back.

**How does human approval work?** Save exact proposed write arguments, end execution while waiting, then re-invoke at approval gate. Process memory holds the state; no database or persistent LangGraph checkpointer is configured.

**How do you prevent hallucination?** Retrieval and review reduce some risk, but do not eliminate it. Current code permits model-only findings. Next steps are verified source requirements, structured outputs, source-aware review, and factuality evaluations.

**Are agents parallel?** No. Each specialist returns to supervisor. Async HTTP permits yielding on network I/O; it does not turn this graph into parallel agent execution.

**How are errors handled?** Specialist retries, error entries, tool error messages, and API failed status for uncaught graph exceptions. Current broad retries and finalization semantics have limits.

**What is the token budget?** Initial user-context truncation. It is not a hard cap across system prompts, tool turns, output, or the entire task.

**What would you change for production?** Durable jobs/checkpoints, authenticated task ownership, live progress, validated routing/structured outputs, evidence checks, strict usage limits, nonblocking tools, and evaluated dependencies.

**What did cleanup remove?** Unused alternate agent DTOs, an uncalled pipeline helper, unused registry extension/name helpers, an unused client discovery helper, unused tracing helper, unused test fixture factories/imports/state flags, and unnecessary direct dependencies. Public tool-server endpoints and package initializers remain intentionally.

See CODE_REFERENCE.md for a source-linked inventory of every Python class/function in the final tree.

## 19. Provider verification

`tests/test_groq.py` verifies environment-selected model configuration and real ChatGroq construction/tool-schema binding without making API calls. No real credentials are written to the repository.

The Groq model ID/tool support and configured price examples can be checked in [Groq's model page](https://console.groq.com/docs/model/qwen/qwen3.8-27b). The adapter follows [LangChain ChatGroq documentation](https://docs.langchain.com/oss/python/integrations/chat/groq). Parsed reasoning format is described in [Groq's response-format documentation](https://console.groq.com/docs/reasoning). No external service is called by these tests.

## 20. Tracing verification

`tests/test_langsmith.py` covers disabled tracing, missing credentials, client configuration/caching, initialization failure, context metadata/restoration on exceptions, and native LangGraph trace generation using mocked create/update run submission. It verifies that graph and researcher node records include task correlation without using a real API key or contacting LangSmith.

## 21. Running the workflow through MCP

`mcp_server/server.py` registers four standard MCP tools through the standalone fastmcp package using `from fastmcp import FastMCP`. The module defines `mcp = FastMCP(...)` and registers start_research, get_research_status, get_research_result, and respond_to_approval directly with @mcp.tool. They call the existing run handlers rather than duplicating the graph. `_api_result` serializes the response models and turns HTTP lifecycle errors into readable MCP ToolError responses.

The start tool returns a task ID quickly. Status can await the existing background task for up to 20 seconds using asyncio.wait, which does not cancel it on timeout. Result returns the generated report and feedback. Approval requires an explicit choice; pending tool arguments are included in status so the proposed file path/content can be shown first. Tool annotations mark status/result read-only and approval as a write action. Server instructions describe the expected sequence for ChatGPT.

The server attaches a FastMCP lifespan that initializes the optional LangSmith client and flushes traces on shutdown. There is no application-mounting wrapper or create_workflow_app helper. Native FastMCP settings in .env control stateless HTTP and JSON responses. Transport settings do not persist application state: all jobs remain in process memory. The standalone MCP server can run the complete graph without starting src.main on port 8000.

See [the MCP/ChatGPT guide](MCP_CHATGPT.md) and tests/test_mcp_workflow.py for complete examples and protocol tests. No hosting or authentication implementation is added.
