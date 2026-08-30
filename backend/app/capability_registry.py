from . import db
from .embeddings import embed_texts

from .capabilites.application_capabilities import (
    APPLICATION_CAPABILITIES,
)

from .capabilites.database_capabilities import (
    DATABASE_CAPABILITIES,
)

from .capabilites.github_capabilities import (
    GITHUB_CAPABILITIES,
)


CAPABILITIES = {
    "application_agent": APPLICATION_CAPABILITIES,
    "db_agent": DATABASE_CAPABILITIES,
    "github_agent": GITHUB_CAPABILITIES,
}


def initialize_capabilities() -> None:
    """
    Register all agent capabilities in SQLite.

    Each capability gets a semantic embedding generated
    from its description.
    """

    for agent_name, capabilities in CAPABILITIES.items():

        for capability_name, description in capabilities.items():

            embedding = embed_texts(
                [description]
            )[0]

            db.upsert_capability(
                agent_name=agent_name,
                capability_name=capability_name,
                description=description,
                embedding=embedding,
            )
