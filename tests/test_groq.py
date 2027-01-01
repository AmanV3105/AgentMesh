"""Groq configuration checks without external API calls."""
from langchain_groq import ChatGroq

from src.agents.base import get_llm
from src.config import Settings, settings


def test_groq_model_comes_from_environment(monkeypatch):
    monkeypatch.setenv("LLM_MODEL", "qwen/qwen3.8-27b")
    monkeypatch.setenv("GROQ_API_KEY", "test-groq-key")
    configured = Settings(_env_file=None)
    assert configured.llm_model == "qwen/qwen3.8-27b"
    monkeypatch.setenv("LLM_MODEL", "another-groq-model")
    assert Settings(_env_file=None).llm_model == "another-groq-model"


def test_shared_llm_factory_is_groq(monkeypatch):
    monkeypatch.setattr(settings, "groq_api_key", "test-groq-key")
    monkeypatch.setattr(settings, "llm_model", "qwen/qwen3.8-27b")
    llm = get_llm()
    assert isinstance(llm, ChatGroq)
    assert llm.model_name == settings.llm_model
    assert llm.groq_api_key.get_secret_value() == "test-groq-key"
    assert llm.reasoning_format == "parsed"
    # Tool schemas must remain compatible with the new provider adapter.
    from src.tools.web_search import file_write_tool
    assert llm.bind_tools([file_write_tool]) is not None

