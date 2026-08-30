import os
import urllib.request
import urllib.error

from .base import AgentResult


def run(
    query: str,
    capability: str | None = None,
) -> AgentResult:

    try:

        if capability == "application_health":
            return application_health(query)

        if capability == "application_status":
            return application_status(query)

        if capability == "application_error":
            return application_error(query)

        if capability == "api_health":
            return api_health(query)

        if capability == "configuration":
            return configuration(query)

        return AgentResult(
            agent="application_agent",
            capability=capability,
            success=False,
            summary="Unsupported application capability.",
            evidence=[],
            confidence=0.0,
            error=f"Unsupported capability: {capability}",
        )

    except Exception as exc:

        return AgentResult(
            agent="application_agent",
            capability=capability,
            success=False,
            summary="Application agent failed.",
            evidence=[],
            confidence=0.0,
            error=str(exc),
        )


def _check_url(url: str) -> dict:

    try:

        with urllib.request.urlopen(
            url,
            timeout=5,
        ) as response:

            body = response.read().decode(
                "utf-8",
                errors="replace",
            )

            return {
                "url": url,
                "status_code": response.status,
                "response": body[:2000],
            }

    except urllib.error.HTTPError as exc:

        return {
            "url": url,
            "status_code": exc.code,
            "error": str(exc),
        }

    except Exception as exc:

        return {
            "url": url,
            "error": str(exc),
        }


def application_health(query: str) -> AgentResult:

    url = os.getenv(
        "BA_APP_HEALTH_URL",
        "http://localhost:8000/health",
    )

    evidence = _check_url(url)

    success = (
        evidence.get("status_code") == 200
    )

    return AgentResult(
        agent="application_agent",
        capability="application_health",
        success=success,
        summary=(
            "Application health check passed."
            if success
            else "Application health check failed."
        ),
        evidence=[evidence],
        confidence=1.0 if success else 0.0,
    )


def application_status(query: str) -> AgentResult:

    return application_health(query)


def api_health(query: str) -> AgentResult:

    url = os.getenv(
        "BA_API_HEALTH_URL",
        "http://localhost:8000/health",
    )

    evidence = _check_url(url)

    success = (
        evidence.get("status_code") == 200
    )

    return AgentResult(
        agent="application_agent",
        capability="api_health",
        success=success,
        summary=(
            "API health check passed."
            if success
            else "API health check failed."
        ),
        evidence=[evidence],
        confidence=1.0 if success else 0.0,
    )


def application_error(query: str) -> AgentResult:

    return AgentResult(
        agent="application_agent",
        capability="application_error",
        success=True,
        summary="Application error request received for analysis.",
        evidence=[
            {
                "type": "application_error_query",
                "text": query,
            }
        ],
        confidence=0.8,
    )


def configuration(query: str) -> AgentResult:

    evidence = {
        "BA_APP_HEALTH_URL": os.getenv(
            "BA_APP_HEALTH_URL"
        ),
        "BA_API_HEALTH_URL": os.getenv(
            "BA_API_HEALTH_URL"
        ),
        "BA_LOG_PATH": os.getenv(
            "BA_LOG_PATH"
        ),
        "BA_API_URL": os.getenv(
            "BA_API_URL"
        ),
    }

    return AgentResult(
        agent="application_agent",
        capability="configuration",
        success=True,
        summary="Application configuration was inspected.",
        evidence=[evidence],
        confidence=0.95,
    )
