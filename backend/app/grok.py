from openai import OpenAI

from .config import settings


def ask_grok(instruction: str) -> str:
    if not settings.groq_api_key:
        raise RuntimeError(
            "GROQ_API_KEY is not configured."
        )

    client = OpenAI(
        api_key=settings.groq_api_key,
        base_url="https://api.groq.com/openai/v1",
    )

    response = client.chat.completions.create(
        model=settings.grok_model,
        messages=[
            {
                "role": "user",
                "content": instruction,
            }
        ],
    )

    return response.choices[0].message.content.strip()