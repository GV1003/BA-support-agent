from pathlib import Path

from .base import AgentResult
from ..config import settings


def run(query: str) -> AgentResult:
    path = Path(settings.ba_log_path)

    if not path.exists():
        return AgentResult(
            agent="log_agent",
            success=False,
            summary=f"Log file not found: {path}",
            confidence=0.85,
        )

    try:
        lines = path.read_text(encoding="utf-8", errors="replace").splitlines()
        recent = lines[-500:]
        errors = [
            line for line in recent
            if any(x in line.upper() for x in ("ERROR", "EXCEPTION", "CRITICAL", "TRACEBACK"))
        ]

        return AgentResult(
            agent="log_agent",
            success=True,
            summary=f"Scanned {len(recent)} recent log lines.",
            evidence=[
                {
                    "check": "error_search",
                    "error_count": len(errors),
                    "samples": errors[-10:],
                }
            ],
            confidence=0.88,
        )
    except Exception as exc:
        return AgentResult(
            agent="log_agent",
            success=False,
            summary="Could not read configured log file.",
            confidence=0.9,
            error=str(exc),
        )
