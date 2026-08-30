
"""
Semantic guardrail for BA Support System.

IMPORTANT:
This file intentionally contains NO keyword-based routing.

The system decides whether a question belongs to the support
domain through:
    1. L1 knowledge-base similarity
    2. L2 agent-profile similarity

The guardrail is only the final response when neither semantic
layer can establish relevance.
"""


def guardrail_message() -> str:
    return (
        "I could not find this question relevant to the knowledge "
        "available in the BA Support System. Please ask about a topic "
        "covered by the uploaded knowledge base or about a supported "
        "application, database, API, log, infrastructure, or service issue."
    )


def is_ba_related(text: str) -> bool:
    """
    Deprecated compatibility function.

    There are intentionally NO hardcoded keywords here.

    Routing is handled by semantic embedding similarity in:
        - rag.py
        - orchestrator.py

    This function remains only so older imports do not break.
    """

    # The actual semantic decision is performed by the caller.
    # Returning True prevents keyword-based blocking.
    return True
