import os
from openai import AsyncOpenAI


async def generate_local_response(
    message: str,
    max_output_tokens: int = 300,
) -> str:
    async with AsyncOpenAI(
        base_url=os.getenv(
            "LOCAL_LLM_BASE_URL",
            "http://127.0.0.1:8000/v1",
        ),
        api_key="local-vllm",
        timeout=60.0,
        max_retries=0,
    ) as client:
        response = await client.chat.completions.create(
            model="Qwen/Qwen2.5-0.5B-Instruct",
            messages=[
                {"role": "user", "content": message}
            ],
            max_tokens=max_output_tokens,
            temperature=0.0,
        )

        return response.choices[0].message.content or ""
