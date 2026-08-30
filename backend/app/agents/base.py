from dataclasses import dataclass, field
from typing import Any


@dataclass
class AgentResult:
    agent: str
    capability: str | None
    success: bool

    summary: str = ""

    evidence: list[dict[str, Any]] = field(
        default_factory=list
    )

    confidence: float = 0.0

    error: str | None = None

    raw_data: Any = None