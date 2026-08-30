import os
import shutil

from .base import AgentResult


def run(query: str) -> AgentResult:
    disk = shutil.disk_usage(".")
    total_gb = round(disk.total / (1024 ** 3), 2)
    free_gb = round(disk.free / (1024 ** 3), 2)

    return AgentResult(
        agent="infrastructure_agent",
        success=True,
        summary="Basic local infrastructure diagnostics completed.",
        evidence=[
            {
                "check": "cpu_logical_processors",
                "value": os.cpu_count() or 1,
            },
            {
                "check": "disk_total_gb",
                "value": total_gb,
            },
            {
                "check": "disk_free_gb",
                "value": free_gb,
            },
        ],
        confidence=0.72,
    )
