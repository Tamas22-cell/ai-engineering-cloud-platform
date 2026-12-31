import pytest
from pydantic import ValidationError
from core.config import Settings

def test_local_rag_timeout_default(monkeypatch):
    monkeypatch.delenv("RAG_OLLAMA_TIMEOUT", raising=False)
    assert Settings(_env_file=None).rag_ollama_timeout == 45.0

def test_local_rag_timeout_override(monkeypatch):
    monkeypatch.setenv("RAG_OLLAMA_TIMEOUT", "180")
    assert Settings(_env_file=None).rag_ollama_timeout == 180.0

@pytest.mark.parametrize("value", ["0", "301", "nan", "inf", "invalid"])
def test_local_rag_timeout_rejects_invalid_values(monkeypatch, value):
    monkeypatch.setenv("RAG_OLLAMA_TIMEOUT", value)
    with pytest.raises(ValidationError):
        Settings(_env_file=None)
