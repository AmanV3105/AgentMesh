from __future__ import annotations

from pydantic import Field
from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    model_config = {"env_file": ".env", "env_file_encoding": "utf-8", "extra": "ignore"}

    # All agent roles use Groq; the model can be changed in .env.
    llm_model: str = Field(default="qwen/qwen3.8-27b")
    groq_api_key: str = Field(default="")

    # Tavily web search
    tavily_api_key: str = Field(default="")

    # Optional LangSmith tracing
    langsmith_tracing: bool = Field(default=False)
    langsmith_api_key: str = Field(default="")
    langsmith_project: str = Field(default="agentmesh")
    langsmith_endpoint: str = Field(default="https://api.smith.langchain.com")

    # Local agent file workspace
    workspace_root: str = Field(default="/tmp/mcp_workspace")

    # Token budgets
    supervisor_token_budget: int = Field(default=4000)
    researcher_token_budget: int = Field(default=8000)
    analyst_token_budget: int = Field(default=8000)
    writer_token_budget: int = Field(default=10000)
    reviewer_token_budget: int = Field(default=6000)

    # Retry
    max_retries: int = Field(default=3)
    retry_base_delay: float = Field(default=1.0)

    # Cost tracking (per 1M tokens)
    input_cost_per_m: float = Field(default=0.80)
    output_cost_per_m: float = Field(default=4.00)


settings = Settings()
