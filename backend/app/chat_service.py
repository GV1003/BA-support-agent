from typing import Any

from . import db
from .embeddings import (
    cosine_similarity,
    embed_query,
)
from .service import handle_query


# ============================================================
# CONVERSATION SERVICE
#
# Responsibilities:
#
# 1. Create conversations
# 2. Load conversations
# 3. Save user messages
# 4. Detect contextual follow-ups
# 5. Continue previous agent context when appropriate
# 6. Run L1 / L2 / L3 support pipeline
# 7. Save assistant messages
# 8. Persist everything in SQLite
# ============================================================


# ============================================================
# AGENT LABELS
# ============================================================

AGENT_LABELS = {
    "github_agent": "GitHub",
    "db_agent": "database",
    "application_agent": "application",
}


# ============================================================
# CREATE CONVERSATION
# ============================================================

def create_conversation(
    user_id: int,
    title: str = "New Chat",
) -> dict:

    title = (
        str(title).strip()
        or "New Chat"
    )

    conversation_id = db.create_chat_session(
        user_id=user_id,
        title=title[:100],
    )

    conversation = db.get_chat_session(
        conversation_id,
        user_id,
    )

    return conversation or {
        "id": conversation_id,
        "user_id": user_id,
        "title": title[:100],
    }


# ============================================================
# GET USER CONVERSATIONS
# ============================================================

def get_user_conversations(
    user_id: int,
) -> list[dict]:

    return db.get_chat_sessions(
        user_id
    )


# ============================================================
# GET ONE CONVERSATION
# ============================================================

def get_conversation(
    conversation_id: int,
    user_id: int,
) -> dict | None:

    return db.get_chat_session(
        conversation_id,
        user_id,
    )


# ============================================================
# GET CONVERSATION MESSAGES
# ============================================================

def get_messages(
    conversation_id: int,
    user_id: int,
) -> list[dict]:

    conversation = db.get_chat_session(
        conversation_id,
        user_id,
    )

    if conversation is None:

        raise ValueError(
            "Conversation not found."
        )

    return db.get_chat_messages(
        conversation_id
    )


# ============================================================
# BUILD CHAT CONTEXT
# ============================================================

def build_context(
    conversation_id: int,
    user_id: int,
    limit: int = 10,
) -> list[dict]:

    conversation = db.get_chat_session(
        conversation_id,
        user_id,
    )

    if conversation is None:

        raise ValueError(
            "Conversation not found."
        )

    messages = db.get_chat_messages(
        conversation_id
    )

    if not messages:

        return []

    return messages[-limit:]


# ============================================================
# FORMAT CONTEXT
# ============================================================

def format_context(
    messages: list[dict],
) -> str:

    if not messages:

        return ""

    lines = []

    for message in messages:

        role = message.get(
            "role",
            "user",
        )

        content = message.get(
            "content",
            "",
        )

        if not content:

            continue

        if role == "user":

            lines.append(
                f"User: {content}"
            )

        elif role == "assistant":

            lines.append(
                f"Assistant: {content}"
            )

        elif role == "system":

            lines.append(
                f"System: {content}"
            )

    return "\n".join(
        lines
    )


# ============================================================
# ADD USER MESSAGE
# ============================================================

def add_user_message(
    conversation_id: int,
    user_id: int,
    content: str,
) -> int:

    conversation = db.get_chat_session(
        conversation_id,
        user_id,
    )

    if conversation is None:

        raise ValueError(
            "Conversation not found."
        )

    content = content.strip()

    if not content:

        raise ValueError(
            "Message cannot be empty."
        )

    return db.add_chat_message(
        session_id=conversation_id,
        role="user",
        content=content,
    )


# ============================================================
# ADD ASSISTANT MESSAGE
# ============================================================

def add_assistant_message(
    conversation_id: int,
    content: str,
    level: str | None = None,
    route: list[str] | None = None,
    metadata: dict[str, Any] | None = None,
) -> int:

    return db.add_chat_message(
        session_id=conversation_id,
        role="assistant",
        content=content,
        level=level,
        route=route,
        metadata=metadata,
    )


# ============================================================
# UPDATE TITLE
# ============================================================

def update_title_from_first_message(
    conversation_id: int,
    user_id: int,
    query: str,
) -> None:

    conversation = db.get_chat_session(
        conversation_id,
        user_id,
    )

    if conversation is None:

        return

    current_title = conversation.get(
        "title",
        "New Chat",
    )

    if current_title != "New Chat":

        return

    title = query.strip()

    if not title:

        return

    title = title[:60]

    if len(query.strip()) > 60:

        title += "..."

    db.update_chat_title(
        session_id=conversation_id,
        user_id=user_id,
        title=title,
    )


# ============================================================
# FIND LAST USER MESSAGE
# ============================================================

def get_last_user_message(
    messages: list[dict],
) -> str:

    for message in reversed(messages):

        if (
            message.get("role")
            == "user"
        ):

            content = message.get(
                "content",
                "",
            ).strip()

            if content:

                return content

    return ""


# ============================================================
# FIND LAST SUCCESSFUL AGENT
#
# Example:
#
# User:
# What is the repository name?
#
# Assistant:
# route = ["github_agent"]
#
# Next:
# Is it public?
#
# We can continue with github_agent.
# ============================================================

def get_last_agent(
    messages: list[dict],
) -> str | None:

    for message in reversed(messages):

        if (
            message.get("role")
            != "assistant"
        ):

            continue

        level = message.get(
            "level"
        )

        if level != "L2":

            continue

        route = message.get(
            "route",
            [],
        )

        if (
            isinstance(route, list)
            and route
        ):

            return str(
                route[0]
            )

        metadata = message.get(
            "metadata",
            {},
        )

        if (
            isinstance(
                metadata,
                dict,
            )
        ):

            route = metadata.get(
                "route",
                [],
            )

            if (
                isinstance(route, list)
                and route
            ):

                return str(
                    route[0]
                )

    return None


# ============================================================
# DETECT SIMPLE CONVERSATIONAL MESSAGE
#
# These should NOT trigger technical agents.
# ============================================================

SHORT_CONVERSATION_MESSAGES = {
    "yes",
    "yeah",
    "yep",
    "yup",
    "ok",
    "okay",
    "sure",
    "fine",
    "continue",
    "proceed",
    "go ahead",
    "do it",
    "correct",
    "right",
    "thanks",
    "thank you",
    "thank",
    "hello",
    "hi",
    "hey",
    "good morning",
    "good evening",
    "good night",
    "no",
    "nope",
}


def is_simple_conversation(
    query: str,
) -> bool:

    normalized = (
        query.strip().lower()
    )

    return (
        normalized
        in SHORT_CONVERSATION_MESSAGES
    )


# ============================================================
# FOLLOW-UP WORDS
#
# These are common indicators that the user is
# continuing the previous topic.
# ============================================================

FOLLOWUP_TERMS = {
    "it",
    "this",
    "that",
    "they",
    "them",
    "their",
    "its",
    "same",
    "also",
    "then",
    "next",
    "another",
    "more",
}


# ============================================================
# DETECT CONTEXTUAL FOLLOW-UP
#
# IMPORTANT:
#
# This is NOT keyword-based agent routing.
#
# We first determine whether the current message is
# contextually connected to the previous message.
#
# We then use embedding similarity to verify the relationship.
# ============================================================

def is_contextual_followup(
    current_query: str,
    previous_query: str,
) -> bool:

    current = (
        current_query.strip().lower()
    )

    previous = (
        previous_query.strip().lower()
    )

    if not current or not previous:

        return False

    # --------------------------------------------------------
    # Very short queries are usually contextual.
    # But "yes", "no", "thanks" etc. are handled separately.
    # --------------------------------------------------------

    words = current.split()

    if len(words) <= 6:

        try:

            current_embedding = embed_query(
                current_query
            )

            previous_embedding = embed_query(
                previous_query
            )

            score = cosine_similarity(
                current_embedding,
                previous_embedding,
            )

            # Lower threshold for short follow-ups.
            if score >= 0.12:

                return True

        except Exception:

            pass

    # --------------------------------------------------------
    # Pronoun / reference based continuation.
    # --------------------------------------------------------

    if any(
        term in words
        for term in FOLLOWUP_TERMS
    ):

        return True

    # --------------------------------------------------------
    # Explicit contextual phrases.
    # --------------------------------------------------------

    contextual_phrases = {
        "what about",
        "how about",
        "and what",
        "also tell me",
        "show me more",
        "what else",
        "what next",
        "is there",
        "are there",
        "can you show",
        "can you tell",
    }

    if any(
        phrase in current
        for phrase in contextual_phrases
    ):

        return True

    return False


# ============================================================
# DETERMINE CONTEXT AGENT
#
# Returns the previous agent only when the new query
# looks like a continuation of the previous topic.
# ============================================================

def get_context_agent(
    messages: list[dict],
    current_query: str,
) -> str | None:

    if not messages:

        return None

    previous_query = get_last_user_message(
        messages
    )

    if not previous_query:

        return None

    previous_agent = get_last_agent(
        messages
    )

    if not previous_agent:

        return None

    if is_contextual_followup(
        current_query,
        previous_query,
    ):

        return previous_agent

    return None


# ============================================================
# CONVERSATION-AWARE QUERY
#
# This makes a follow-up such as:
#
# "Is it public?"
#
# continue the previous GitHub conversation.
#
# We do NOT change the actual user query.
#
# We only provide the previous agent as context.
# ============================================================

def resolve_context_agent(
    conversation_id: int,
    user_id: int,
    query: str,
) -> str | None:

    try:

        messages = build_context(
            conversation_id,
            user_id,
            limit=10,
        )

        return get_context_agent(
            messages,
            query,
        )

    except Exception:

        return None


# ============================================================
# SEND MESSAGE
# ============================================================

def send_message(
    conversation_id: int,
    user_id: int,
    query: str,
    confirmed_agent: str | None = None,
) -> dict:

    query = query.strip()

    if not query:

        raise ValueError(
            "Message cannot be empty."
        )

    # --------------------------------------------------------
    # Verify conversation ownership.
    # --------------------------------------------------------

    conversation = db.get_chat_session(
        conversation_id,
        user_id,
    )

    if conversation is None:

        raise ValueError(
            "Conversation not found."
        )

    # --------------------------------------------------------
    # Get existing messages BEFORE adding the new user message.
    #
    # This is important because we need to inspect the previous
    # conversation to determine contextual follow-up routing.
    # --------------------------------------------------------

    existing_messages = db.get_chat_messages(
        conversation_id
    )

    is_first_message = not existing_messages

    # ========================================================
    # CONTEXTUAL AGENT
    # ========================================================

    contextual_agent = None

    if not is_first_message:

        contextual_agent = get_context_agent(
            existing_messages,
            query,
        )

    # --------------------------------------------------------
    # Explicit confirmation always wins.
    # --------------------------------------------------------

    effective_agent = (
        confirmed_agent
        if confirmed_agent
        else contextual_agent
    )

    # --------------------------------------------------------
    # Save user message.
    # --------------------------------------------------------

    add_user_message(
        conversation_id=conversation_id,
        user_id=user_id,
        content=query,
    )

    # --------------------------------------------------------
    # Set title on first message.
    # --------------------------------------------------------

    if is_first_message:

        update_title_from_first_message(
            conversation_id=conversation_id,
            user_id=user_id,
            query=query,
        )

    # ========================================================
    # RUN SUPPORT PIPELINE
    # ========================================================

    result = handle_query(
        query=query,

        confirmed_agent=effective_agent,

        user_id=user_id,

        conversation_id=conversation_id,
    )

    # ========================================================
    # SPECIAL CASE:
    #
    # If the previous context agent was used but the
    # orchestrator itself still requested confirmation,
    # preserve that confirmation.
    # ========================================================

    # --------------------------------------------------------
    # Save assistant result.
    # --------------------------------------------------------

    answer = result.get(
        "answer",
        "",
    )

    level = result.get(
        "level"
    )

    route = result.get(
        "route",
        [],
    )

    metadata = {
        "level":
            level,

        "route":
            route,

        "incident_id":
            result.get(
                "incident_id"
            ),

        "confirmation":
            result.get(
                "confirmation"
            ),

        "ranking_trace":
            result.get(
                "ranking_trace",
                [],
            ),

        "agent_results":
            result.get(
                "agent_results",
                [],
            ),

        "contextual_agent":
            contextual_agent,
    }

    # Remove empty optional values.

    metadata = {
        key: value
        for key, value
        in metadata.items()
        if value not in (
            None,
            [],
            {},
            "",
        )
    }

    add_assistant_message(
        conversation_id=conversation_id,

        content=answer,

        level=level,

        route=route,

        metadata=metadata,
    )

    # --------------------------------------------------------
    # Return useful information to frontend.
    # --------------------------------------------------------

    result["conversation_id"] = (
        conversation_id
    )

    if contextual_agent:

        result["contextual_agent"] = (
            contextual_agent
        )

    return result


# ============================================================
# DELETE CONVERSATION
# ============================================================

def delete_conversation(
    conversation_id: int,
    user_id: int,
) -> bool:

    conversation = db.get_chat_session(
        conversation_id,
        user_id,
    )

    if conversation is None:

        return False

    conn = db.get_connection()

    try:

        cursor = conn.execute(
            """
            DELETE FROM chat_sessions
            WHERE id = ?
              AND user_id = ?
            """,
            (
                conversation_id,
                user_id,
            ),
        )

        conn.commit()

        return cursor.rowcount > 0

    finally:

        conn.close()
