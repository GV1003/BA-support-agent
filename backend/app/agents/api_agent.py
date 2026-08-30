import requests

from .base import AgentResult
from ..config import settings


def run(query: str) -> AgentResult:
    try:
        response = requests.get(settings.ba_api_health_url, timeout=5)

        return AgentResult(
            agent="api_agent",
            success=response.ok,
            summary=f"API health returned HTTP {response.status_code}.",
            evidence=[
                {
                    "check": "api_health",
                    "url": settings.ba_api_health_url,
                    "status_code": response.status_code,
                    "response_time_ms": round(response.elapsed.total_seconds() * 1000, 2),
                }
            ],
            confidence=0.92,
        )
    except Exception as exc:
        return AgentResult(
            agent="api_agent",
            success=False,
            summary="API health endpoint is unreachable.",
            confidence=0.95,
            error=str(exc),
        )
