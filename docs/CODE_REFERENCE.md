# Final code reference

Use this index beside [the beginner walkthrough](PROJECT_WALKTHROUGH.md). Each entry links to the actual final source; section numbers refer to the walkthrough. Methods and nested functions are included. Source line anchors work in repository viewers that support them; your editor can also navigate by symbol.

Read in learning order: configuration → models → API → graph → common LLM helper → specialist agents → approval → tools → middleware → observability → tests.

## src/config.py

Explanation: walkthrough section 5.

| Symbol | Source |
|---|---|
| `Settings` (class) | [line 7](../src/config.py#L7) |

## src/main.py

Explanation: walkthrough section 5.

| Symbol | Source |
|---|---|
| `lifespan` (async function) | [line 21](../src/main.py#L21) |

## src/models/state.py

Explanation: walkthrough section 6.

| Symbol | Source |
|---|---|
| `AgentRole` (class) | [line 12](../src/models/state.py#L12) |
| `CostEntry` (class) | [line 20](../src/models/state.py#L20) |
| `ResearchFinding` (class) | [line 27](../src/models/state.py#L27) |
| `AnalysisResult` (class) | [line 33](../src/models/state.py#L33) |
| `ReviewFeedback` (class) | [line 40](../src/models/state.py#L40) |
| `PipelineState` (class) | [line 47](../src/models/state.py#L47) |

## src/models/api.py

Explanation: walkthrough section 6.

| Symbol | Source |
|---|---|
| `RunRequest` (class) | [line 8](../src/models/api.py#L8) |
| `RunStatus` (class) | [line 14](../src/models/api.py#L14) |
| `RunResponse` (class) | [line 26](../src/models/api.py#L26) |
| `ApprovalRequest` (class) | [line 37](../src/models/api.py#L37) |
| `ApprovalResponse` (class) | [line 42](../src/models/api.py#L42) |

## src/api/routes.py

Explanation: walkthrough section 7.

| Symbol | Source |
|---|---|
| `_load_run` (function) | [line 30](../src/api/routes.py#L30) |
| `_execute` (async function) | [line 36](../src/api/routes.py#L36) |
| `start_run` (async function) | [line 51](../src/api/routes.py#L51) |
| `get_run_status` (async function) | [line 65](../src/api/routes.py#L65) |
| `get_run_result` (async function) | [line 81](../src/api/routes.py#L81) |
| `approve_action` (async function) | [line 96](../src/api/routes.py#L96) |
| `health_check` (async function) | [line 118](../src/api/routes.py#L118) |

## src/graph/builder.py

Explanation: walkthrough section 8.

| Symbol | Source |
|---|---|
| `_route_after_supervisor` (function) | [line 20](../src/graph/builder.py#L20) |
| `_route_after_approval` (function) | [line 36](../src/graph/builder.py#L36) |
| `_wrap_with_retry` (async function) | [line 42](../src/graph/builder.py#L42) |
| `_researcher_with_retry` (async function) | [line 53](../src/graph/builder.py#L53) |
| `_analyst_with_retry` (async function) | [line 57](../src/graph/builder.py#L57) |
| `_writer_with_retry` (async function) | [line 61](../src/graph/builder.py#L61) |
| `_reviewer_with_retry` (async function) | [line 65](../src/graph/builder.py#L65) |
| `finalize_node` (async function) | [line 69](../src/graph/builder.py#L69) |
| `build_graph` (function) | [line 86](../src/graph/builder.py#L86) |
| `get_compiled_graph` (function) | [line 135](../src/graph/builder.py#L135) |

## src/agents/base.py

Explanation: walkthrough section 9.

| Symbol | Source |
|---|---|
| `get_llm` (function) | [line 23](../src/agents/base.py#L23) |
| `get_token_budget` (function) | [line 32](../src/agents/base.py#L32) |
| `run_agent_llm` (async function) | [line 43](../src/agents/base.py#L43) |

## src/agents/supervisor.py

Explanation: walkthrough section 10.

| Symbol | Source |
|---|---|
| `supervisor_node` (async function) | [line 36](../src/agents/supervisor.py#L36) |

## src/agents/researcher.py

Explanation: walkthrough section 10.

| Symbol | Source |
|---|---|
| `researcher_node` (async function) | [line 36](../src/agents/researcher.py#L36) |

## src/agents/analyst.py

Explanation: walkthrough section 10.

| Symbol | Source |
|---|---|
| `analyst_node` (async function) | [line 44](../src/agents/analyst.py#L44) |

## src/agents/writer.py

Explanation: walkthrough section 10.

| Symbol | Source |
|---|---|
| `writer_node` (async function) | [line 44](../src/agents/writer.py#L44) |

## src/agents/reviewer.py

Explanation: walkthrough section 10.

| Symbol | Source |
|---|---|
| `reviewer_node` (async function) | [line 45](../src/agents/reviewer.py#L45) |

## src/graph/checkpoints.py

Explanation: walkthrough section 11.

| Symbol | Source |
|---|---|
| `approval_gate_node` (async function) | [line 12](../src/graph/checkpoints.py#L12) |

## src/tools/registry.py

Explanation: walkthrough section 12.

| Symbol | Source |
|---|---|
| `ToolRegistry` (class) | [line 28](../src/tools/registry.py#L28) |
| `ToolRegistry.__init__` (function) | [line 31](../src/tools/registry.py#L31) |
| `ToolRegistry.get_tools_for_agent` (function) | [line 35](../src/tools/registry.py#L35) |
| `ToolRegistry.requires_approval` (function) | [line 39](../src/tools/registry.py#L39) |

## src/tools/web_search.py

Explanation: walkthrough section 12.

| Symbol | Source |
|---|---|
| `web_search_tool` (async function) | [line 14](../src/tools/web_search.py#L14) |

## src/tools/files.py

Explanation: walkthrough section 12.

| Symbol | Source |
|---|---|
| `resolve_workspace_path` (function) | [line 9](../src/tools/files.py#L9) |
| `file_read_tool` (async function) | [line 18](../src/tools/files.py#L18) |
| `file_write_tool` (async function) | [line 24](../src/tools/files.py#L24) |

## mcp_server/server.py

Explanation: walkthrough section 21.

| Symbol | Source |
|---|---|
| `_api_result` (async function) | [line 19](../mcp_server/server.py#L19) |
| `lifespan` (async function) | [line 29](../mcp_server/server.py#L29) |
| `start_research` (async function) | [line 56](../mcp_server/server.py#L56) |
| `get_research_status` (async function) | [line 75](../mcp_server/server.py#L75) |
| `get_research_result` (async function) | [line 93](../mcp_server/server.py#L93) |
| `respond_to_approval` (async function) | [line 104](../mcp_server/server.py#L104) |

## src/middleware/token_budget.py

Explanation: walkthrough section 13.

| Symbol | Source |
|---|---|
| `TokenBudgetExceeded` (class) | [line 12](../src/middleware/token_budget.py#L12) |
| `TokenBudgetExceeded.__init__` (function) | [line 13](../src/middleware/token_budget.py#L13) |
| `TokenBudgetGuard` (class) | [line 22](../src/middleware/token_budget.py#L22) |
| `TokenBudgetGuard.__init__` (function) | [line 23](../src/middleware/token_budget.py#L23) |
| `TokenBudgetGuard.count_tokens` (function) | [line 29](../src/middleware/token_budget.py#L29) |
| `TokenBudgetGuard.truncate_to_budget` (function) | [line 32](../src/middleware/token_budget.py#L32) |
| `TokenBudgetGuard.check_budget` (function) | [line 48](../src/middleware/token_budget.py#L48) |

## src/middleware/retry.py

Explanation: walkthrough section 13.

| Symbol | Source |
|---|---|
| `RetryExhausted` (class) | [line 15](../src/middleware/retry.py#L15) |
| `RetryExhausted.__init__` (function) | [line 16](../src/middleware/retry.py#L16) |
| `with_retry` (async function) | [line 25](../src/middleware/retry.py#L25) |

## src/observability/cost_tracker.py

Explanation: walkthrough section 14.

| Symbol | Source |
|---|---|
| `CostTracker` (class) | [line 7](../src/observability/cost_tracker.py#L7) |
| `CostTracker.__init__` (function) | [line 8](../src/observability/cost_tracker.py#L8) |
| `CostTracker.compute_cost` (function) | [line 16](../src/observability/cost_tracker.py#L16) |
| `CostTracker.record` (function) | [line 21](../src/observability/cost_tracker.py#L21) |
| `CostTracker.aggregate` (function) | [line 35](../src/observability/cost_tracker.py#L35) |

## src/observability/langsmith_client.py

Explanation: walkthrough section 14.

| Symbol | Source |
|---|---|
| `get_langsmith` (function) | [line 16](../src/observability/langsmith_client.py#L16) |
| `trace_pipeline` (function) | [line 31](../src/observability/langsmith_client.py#L31) |

## tests/test_mcp_workflow.py

Explanation: walkthrough section 21.

| Symbol | Source |
|---|---|
| `model_with` (function) | [line 18](../tests/test_mcp_workflow.py#L18) |
| `tool` (async function) | [line 25](../tests/test_mcp_workflow.py#L25) |
| `test_full_pipeline_can_run_entirely_through_mcp` (async function) | [line 32](../tests/test_mcp_workflow.py#L32) |
| `test_mcp_approval_controls_real_workspace_write` (async function) | [line 57](../tests/test_mcp_workflow.py#L57) |
| `test_mcp_reviewer_revision_loop` (async function) | [line 88](../tests/test_mcp_workflow.py#L88) |
| `test_mcp_errors_are_model_readable` (async function) | [line 112](../tests/test_mcp_workflow.py#L112) |
| `test_wait_does_not_cancel_running_pipeline` (async function) | [line 128](../tests/test_mcp_workflow.py#L128) |
| `test_wait_does_not_cancel_running_pipeline.slow_graph` (async function) | [line 132](../tests/test_mcp_workflow.py#L132) |
| `test_streamable_http_initialization_discovery_and_workflow` (async function) | [line 154](../tests/test_mcp_workflow.py#L154) |
| `test_mcp_researcher_uses_tavily` (async function) | [line 195](../tests/test_mcp_workflow.py#L195) |
| `test_mcp_surfaces_pipeline_failure` (async function) | [line 219](../tests/test_mcp_workflow.py#L219) |

## tests/test_groq.py

Explanation: walkthrough section 19.

| Symbol | Source |
|---|---|
| `test_groq_model_comes_from_environment` (function) | [line 8](../tests/test_groq.py#L8) |
| `test_shared_llm_factory_is_groq` (function) | [line 17](../tests/test_groq.py#L17) |

## tests/test_langsmith.py

Explanation: walkthrough section 20.

| Symbol | Source |
|---|---|
| `test_disabled_or_missing_key_does_not_create_client` (function) | [line 18](../tests/test_langsmith.py#L18) |
| `test_client_configuration_and_reuse` (function) | [line 28](../tests/test_langsmith.py#L28) |
| `test_initialization_failure_disables_tracing` (function) | [line 40](../tests/test_langsmith.py#L40) |
| `test_context_sets_metadata_and_restores_on_error` (function) | [line 48](../tests/test_langsmith.py#L48) |
| `test_native_graph_traces_use_configured_client` (async function) | [line 63](../tests/test_langsmith.py#L63) |

## tests/conftest.py

Explanation: walkthrough section 16.

| Symbol | Source |
|---|---|
| `_disable_external_tracing` (function) | [line 13](../tests/conftest.py#L13) |
| `async_client` (async function) | [line 23](../tests/conftest.py#L23) |
| `isolated_runs` (async function) | [line 30](../tests/conftest.py#L30) |

## tests/test_integration.py

Explanation: walkthrough section 16.

| Symbol | Source |
|---|---|
| `_make_mock_response` (function) | [line 24](../tests/test_integration.py#L24) |
| `_build_llm_side_effects` (function) | [line 32](../tests/test_integration.py#L32) |
| `test_full_pipeline_end_to_end` (async function) | [line 71](../tests/test_integration.py#L71) |
| `test_pipeline_respects_max_iterations` (async function) | [line 108](../tests/test_integration.py#L108) |
| `test_pipeline_respects_max_iterations._side_effect` (async function) | [line 118](../tests/test_integration.py#L118) |
| `test_retry_with_exponential_backoff` (async function) | [line 148](../tests/test_integration.py#L148) |
| `test_retry_with_exponential_backoff._flaky_fn` (async function) | [line 152](../tests/test_integration.py#L152) |
| `test_retry_exhausted_raises` (async function) | [line 170](../tests/test_integration.py#L170) |
| `test_retry_exhausted_raises._always_fails` (async function) | [line 172](../tests/test_integration.py#L172) |
| `test_token_budget_truncation` (function) | [line 186](../tests/test_integration.py#L186) |
| `test_token_budget_exceeded` (function) | [line 195](../tests/test_integration.py#L195) |
| `test_cost_tracker` (function) | [line 203](../tests/test_integration.py#L203) |
| `test_health_endpoint` (async function) | [line 222](../tests/test_integration.py#L222) |
| `test_run_endpoint_starts_pipeline` (async function) | [line 231](../tests/test_integration.py#L231) |

## tests/test_regressions.py

Explanation: walkthrough section 16.

| Symbol | Source |
|---|---|
| `test_workspace_boundary` (function) | [line 17](../tests/test_regressions.py#L17) |
| `test_api_approval_resumes_exact_saved_write` (async function) | [line 26](../tests/test_regressions.py#L26) |
| `test_api_approval_resumes_exact_saved_write.complete` (async function) | [line 35](../tests/test_regressions.py#L35) |
| `test_bad_review_cannot_pass` (async function) | [line 64](../tests/test_regressions.py#L64) |
| `test_local_file_tools_respect_workspace` (async function) | [line 72](../tests/test_regressions.py#L72) |
| `test_zero_model_price` (function) | [line 82](../tests/test_regressions.py#L82) |
| `test_writer_tool_request_pauses_before_execution` (async function) | [line 87](../tests/test_regressions.py#L87) |
| `test_search_outage_does_not_fabricate_results` (async function) | [line 114](../tests/test_regressions.py#L114) |
| `test_search_requires_tavily_key` (async function) | [line 126](../tests/test_regressions.py#L126) |
| `test_tavily_search_normalizes_results` (async function) | [line 138](../tests/test_regressions.py#L138) |
| `test_empty_tavily_search_reports_no_evidence` (async function) | [line 158](../tests/test_regressions.py#L158) |
| `test_local_workspace_rejects_symlink_escape` (function) | [line 169](../tests/test_regressions.py#L169) |

## Package initializers and non-Python files

All `__init__.py` files are package markers or public import re-exports. They contain no additional business logic. See walkthrough section 15 for configuration files, Docker, ignore files, and Postman.

## Cleanup and verification

Removed the unreferenced agent DTO module, alternate pipeline entry helper, registry extension/name helpers, client discovery helper, tool tracing helper, unused fixture factories/imports/state fields, and unused direct dependencies. The walkthrough explains retained test utilities and public server endpoints.

Behavior fixes accompany cleanup: saved-write approval resumes at the gate; file wrappers use the server; resolved paths enforce workspace boundaries; search outages no longer fabricate evidence; invalid reviews request revision; zero prices are accepted; API graph recursion supports its configured iteration range.

Run the verification commands from README. Tests use mocked model output and local workspace file operations. No live model, remote tracing, Docker, or factual-quality benchmark is implied.
