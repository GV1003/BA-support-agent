from . import db
from .capability_registry import initialize_capabilities
from .embeddings import embed_texts


AGENT_PROFILES = {
    "application_agent": (
        "Application support agent. Handles application errors, "
        "application behavior, service failures, configuration issues, "
        "API failures, and application-level troubleshooting."
    ),

    "db_agent": (
        "Database support agent. Handles database connectivity, "
        "SQL queries, database errors, tables, records, transactions, "
        "schema issues, and database performance problems."
    ),

    "github_agent": (
        "GitHub support agent. Handles GitHub repositories, commits, "
        "branches, pull requests, issues, workflows, Actions, "
        "repository information, and GitHub-related development tasks."
    ),
}


def initialize_agent_registry() -> None:
    """
    Initialize semantic agent profiles and capabilities.
    """

    agent_names = list(AGENT_PROFILES.keys())

    descriptions = [
        AGENT_PROFILES[name]
        for name in agent_names
    ]

    embeddings = embed_texts(descriptions)

    for name, description, embedding in zip(
        agent_names,
        descriptions,
        embeddings,
    ):
        db.upsert_agent_profile(
            agent_name=name,
            description=description,
            embedding=embedding,
        )

    initialize_capabilities()
