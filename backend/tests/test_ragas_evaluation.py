import asyncio
from types import SimpleNamespace
import pytest
from evaluate_ragas import score_rows

class Judge:
    async def ascore(self, **kwargs):
        return SimpleNamespace(value=0.75)

def test_scores():
    row = dict(user_input="question", response="answer", retrieved_contexts=["context"], reference="reference")
    result = asyncio.run(score_rows([row], {"faithfulness": (Judge(), ("response",))}))
    assert result["sample_count"] == 1
    assert result["metrics"] == {"faithfulness": 0.75}

def test_empty():
    with pytest.raises(ValueError):
        asyncio.run(score_rows([], {}))
