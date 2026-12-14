import asyncio
import time
from agents.prompt_versioning import (
    PromptVersion,
    render_prompt,
)
from agents.local_llm_client import generate_local_response as generate_response


async def compare_prompts(
    version_a: PromptVersion,
    version_b: PromptVersion,
    role: str,
    task: str,
):
    if version_a.name != version_b.name:
        raise ValueError("Prompt names must match")

    if version_a.version == version_b.version:
        raise ValueError("Select two different versions")

    async def evaluate(version):
        prompt = render_prompt(version, role, task)

        start = time.perf_counter()

        response = await generate_response(
            prompt,
            max_output_tokens=500,
        )

        latency = (
            time.perf_counter() - start
        ) * 1000

        return {
            "version": version.version,
            "checksum": version.checksum,
            "response": response,
            "latency_ms": round(latency, 2),
            "response_length": len(response),
        }

    result_a, result_b = await asyncio.gather(
        evaluate(version_a),
        evaluate(version_b),
    )

    return {
        "prompt_name": version_a.name,
        "version_a": result_a,
        "version_b": result_b,
        "faster_version": min(
            [result_a, result_b],
            key=lambda item: item["latency_ms"],
        )["version"],
        "quality_evaluation": "PENDING",
    }
