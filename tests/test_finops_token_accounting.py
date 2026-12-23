"""Offline FinOps accounting contracts."""
from decimal import Decimal
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest

from core.token_accounting import measured_counts, configured_openai_rates, estimate_openai_cost, usage_for_storage
from api.rag import _record_usage
from rag.answer_generator import RAGAnswerGenerator


@pytest.mark.parametrize("value", [True, -1, "1", None, 1.5, 2147483648])
def test_invalid_token_counts(value):
    assert measured_counts(value, 1) == (0, 0, False)


@pytest.mark.parametrize("rate", ["NaN", "Infinity", "-1", "", "invalid"])
def test_invalid_pricing_configuration(monkeypatch, rate):
    monkeypatch.setenv("OPENAI_INPUT_USD_PER_1M", rate)
    monkeypatch.setenv("OPENAI_OUTPUT_USD_PER_1M", "5")
    assert configured_openai_rates() is None
    assert estimate_openai_cost(10, 5) is None


def usage(**patch):
    data = {"provider": "openai", "measured": True, "model": "fixture",
            "input_tokens": 10, "output_tokens": 5, "total_tokens": 15,
            "estimated_cost_usd": "0.01"}
    data.update(patch)
    return data


@pytest.mark.parametrize("patch", [
    {"provider": "unknown"}, {"measured": False}, {"total_tokens": 16},
    {"input_tokens": True}, {"model": " "}, {"total_tokens": "15"},
])
def test_invalid_usage_not_persisted(patch):
    assert usage_for_storage(usage(**patch)) is None


@pytest.mark.parametrize("provider", ["ollama", "huggingface"])
def test_non_openai_usage_keeps_provider_and_no_openai_price(provider):
    result = usage_for_storage(usage(provider=provider))
    assert result["provider"] == provider
    assert result["cost"] is None


def test_priced_usage_keeps_exact_decimal():
    assert usage_for_storage(usage())["cost"] == Decimal("0.01")


@pytest.mark.asyncio
async def test_storage_uses_reported_provider():
    db = AsyncMock()
    await _record_usage(db, "owner", usage(provider="ollama"))
    values = db.execute.await_args.args[1]
    assert values["provider"] == "ollama"
    assert values["cost"] is None
    db.commit.assert_awaited_once()


@pytest.mark.asyncio
async def test_invalid_usage_skips_database():
    db = AsyncMock()
    await _record_usage(db, "owner", usage(total_tokens="invalid"))
    db.execute.assert_not_awaited()


@pytest.mark.asyncio
async def test_telemetry_database_failure_preserves_answer():
    db = AsyncMock()
    db.execute.side_effect = RuntimeError("unavailable")
    db.rollback.side_effect = RuntimeError("unavailable")
    await _record_usage(db, "owner", usage())
    db.rollback.assert_awaited_once()


@pytest.mark.asyncio
async def test_malformed_provider_metadata_does_not_discard_answer():
    client = SimpleNamespace(responses=SimpleNamespace(create=AsyncMock(
        return_value=SimpleNamespace(output_text="Answer [1].",
                                     usage=SimpleNamespace(input_tokens="bad", output_tokens=5)))))
    result = await RAGAnswerGenerator(client=client).generate_answer(
        "Question", [{"source": "fixture", "page": 1, "text": "Answer"}])
    assert result["answer"] == "Answer [1]."
    assert result["usage"]["measured"] is False
    assert result["usage"]["estimated_cost_usd"] is None
