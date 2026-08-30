import json

from . import db
from .embeddings import embed_texts
from .grok import ask_grok
from .guardrail import guardrail_message
from .orchestrator import orchestrate
from .rag import retrieve, high_confidence


# ============================================================
# AGENT RESULT -> JSON SAFE DICT
# ============================================================

def _agent_result_to_dict(result) -> dict:

    return {
        "agent": result.agent,
        "capability": result.capability,
        "success": result.success,
        "summary": result.summary,
        "evidence": result.evidence,
        "confidence": result.confidence,
        "error": result.error,
    }


# ============================================================
# HISTORICAL CASES
# ============================================================

def _historical_cases(
    orchestration: dict,
) -> list[dict]:

    cases = []

    for case in orchestration.get(
        "historical_cases",
        [],
    ):

        cases.append(
            {
                "query": case.get(
                    "query",
                    "",
                ),

                "score": float(
                    case.get(
                        "score",
                        0.0,
                    )
                ),

                "level": case.get(
                    "level",
                    "UNKNOWN",
                ),

                "selected_agents": case.get(
                    "selected_agents",
                    [],
                ),
            }
        )

    return cases


# ============================================================
# GET CONVERSATION MESSAGES
# ============================================================

def get_conversation_messages(
    conversation_id: int | None,
) -> list[dict]:

    if conversation_id is None:
        return []

    try:

        return db.get_chat_messages(
            conversation_id
        )

    except Exception:

        return []


# ============================================================
# BUILD CONVERSATION CONTEXT
# ============================================================

def build_conversation_context(
    conversation_id: int | None,
    limit: int = 10,
) -> str:

    messages = get_conversation_messages(
        conversation_id
    )

    if not messages:
        return ""

    messages = messages[-limit:]

    lines = []

    for message in messages:

        role = message.get(
            "role",
            "",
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
# BUILD ROUTING CONTEXT
#
# This is VERY IMPORTANT.
#
# Example conversation:
#
# User:
# What is the repository name?
#
# Assistant:
# The repository is Sakthiyeager/Project.
# route = ["github_agent"]
#
# Next:
# Is it public?
#
# routing context becomes:
#
# ACTIVE_AGENT=github_agent
# RECENT_USER_QUESTIONS:
# - What is the repository name?
#
# The orchestrator uses this to preserve the topic.
# ============================================================

def build_routing_context(
    conversation_id: int | None,
) -> str:

    if conversation_id is None:
        return ""

    messages = get_conversation_messages(
        conversation_id
    )

    if not messages:
        return ""

    active_agent = None

    # --------------------------------------------------------
    # Find last successful agent route
    # --------------------------------------------------------

    for message in reversed(messages):

        if message.get(
            "role"
        ) != "assistant":

            continue

        route = message.get(
            "route",
            [],
        )

        if isinstance(
            route,
            str,
        ):

            try:

                parsed = json.loads(
                    route
                )

                if isinstance(
                    parsed,
                    list,
                ):

                    route = parsed

            except Exception:

                route = [
                    item.strip()
                    for item in route.split(",")
                    if item.strip()
                ]

        if route:

            active_agent = (
                str(
                    route[0]
                )
                .strip()
                .lower()
            )

            break

    # --------------------------------------------------------
    # Recent user questions
    # --------------------------------------------------------

    recent_questions = []

    for message in reversed(messages):

        if message.get(
            "role"
        ) != "user":

            continue

        content = message.get(
            "content",
            "",
        ).strip()

        if content:

            recent_questions.append(
                content
            )

        if len(
            recent_questions
        ) >= 3:

            break

    recent_questions.reverse()

    lines = []

    if active_agent:

        lines.append(
            f"ACTIVE_AGENT={active_agent}"
        )

    if recent_questions:

        lines.append(
            "RECENT_USER_QUESTIONS:"
        )

        for question in recent_questions:

            lines.append(
                f"- {question}"
            )

    return "\n".join(
        lines
    )


# ============================================================
# SHORT CONVERSATIONAL MESSAGES
# ============================================================

SHORT_MESSAGES = {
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
    "no",
    "nope",
    "thanks",
    "thank you",
    "thank",
    "hello",
    "hi",
    "hey",
}


def is_short_followup(
    query: str,
) -> bool:

    normalized = (
        query
        .strip()
        .lower()
    )

    if normalized in SHORT_MESSAGES:
        return True

    words = normalized.split()

    # Very short conversational messages.
    #
    # This should happen BEFORE RAG/L2.
    if (
        len(words) <= 2
        and len(normalized) <= 20
    ):

        return True

    return False


# ============================================================
# CONVERSATIONAL RESPONSE
# ============================================================

def conversational_answer(
    query: str,
    conversation_id: int | None,
) -> str:

    context = build_conversation_context(
        conversation_id
    )

    if not context:

        return (
            "I'm ready to help. "
            "Please tell me what you need assistance with."
        )

    prompt = f"""
You are the conversational layer of the
BA Support System.

The user is continuing a conversation.

Conversation history:
{context}

Current user message:
{query}

Rules:

1. Do not invent technical information.
2. Do not claim that an agent performed an action.
3. Understand replies such as:
   yes, no, okay, sure, thanks, continue,
   correct, right.
4. If the user says yes/okay/continue,
   acknowledge naturally.
5. If the user says no, acknowledge naturally.
6. If the user says thanks, respond politely.
7. If the user says hello or hi, greet them.
8. Keep the answer concise.
9. Do not mention embeddings, RAG, routing,
   vector similarity, or internal implementation.
""".strip()

    return ask_grok(
        prompt
    )


# ============================================================
# L1 ANSWER
# ============================================================

def l1_answer(
    query: str,
    retrievals: list[dict],
) -> str:

    context = "\n\n".join(
        [
            (
                f"Document: "
                f"{item.get('document', '')}\n"
                f"Content:\n"
                f"{item.get('text', '')}"
            )

            for item in retrievals
        ]
    )

    prompt = f"""
You are the L1 support assistant for the
BA Support System.

Answer the user's question using ONLY the
supplied knowledge-base content.

User question:
{query}

Knowledge-base content:
{context}

Rules:

1. Do not invent information.
2. Use only the supplied knowledge base.
3. Do not use general model knowledge.
4. Do not mention embeddings.
5. Do not mention vector similarity.
6. Do not mention RAG.
7. Do not mention agents.
8. If the supplied content does not answer
   the question, say the information is not
   available in the knowledge base.
9. Answer directly.
10. Keep the response concise.
""".strip()

    return ask_grok(
        prompt
    )


# ============================================================
# L2 ANSWER
# ============================================================

def l2_answer(
    query: str,
    orchestration: dict,
    conversation_context: str,
) -> str:

    findings = [
        _agent_result_to_dict(
            result
        )

        for result in orchestration.get(
            "agent_results",
            [],
        )
    ]

    prompt = f"""
You are the L2 technical support assistant
for the BA Support System.

The Python support orchestrator has already
selected the agent and capability.

Your job is ONLY to convert returned technical
evidence into a human-readable answer.

User question:
{query}

Conversation context:
{conversation_context}

Selected agent:
{json.dumps(
    orchestration.get(
        "selected_agents",
        [],
    ),
    indent=2,
)}

Technical findings:
{json.dumps(
    findings,
    indent=2,
)}

Rules:

1. Do not select an agent.
2. Do not change the selected agent.
3. Do not invent evidence.
4. Do not invent GitHub data.
5. Do not invent database data.
6. Do not invent application data.
7. Do not claim an action was performed unless
   the findings explicitly show it.
8. Do not mention embeddings.
9. Do not mention vector similarity.
10. Do not mention the orchestrator.
11. If the evidence directly answers the question,
    answer the question directly.
12. Use previous conversation context when the
    user uses words such as:
    "it", "that", "this", "the repository", etc.
13. Keep simple information answers concise.

Example:

Question:
What is the repository name?

Evidence:
full_name = Sakthiyeager/Project

Answer:
The repository is **Sakthiyeager/Project**.

Question:
Is it public?

Evidence:
visibility = public
private = false

Answer:
Yes, the repository is public.

Question:
What is the default branch?

Evidence:
default_branch = main

Answer:
The default branch is **main**.
""".strip()

    return ask_grok(
        prompt
    )


# ============================================================
# MAIN L1 -> L2 -> L3 PIPELINE
# ============================================================

def handle_query(
    query: str,
    confirmed_agent: str | None = None,
    user_id: int | None = None,
    conversation_id: int | None = None,
) -> dict:

    query = query.strip()

    # ========================================================
    # EMPTY
    # ========================================================

    if not query:

        return {
            "level":
                "CONVERSATION",

            "route":
                [],

            "answer":
                "Please enter a question.",

            "conversation_id":
                conversation_id,
        }

    # ========================================================
    # CONVERSATION CONTEXT
    # ========================================================

    context_text = (
        build_conversation_context(
            conversation_id
        )
    )

    routing_context = (
        build_routing_context(
            conversation_id
        )
    )

    # ========================================================
    # SHORT CONVERSATION
    #
    # These should not go through L1/L2 by themselves.
    # ========================================================

    if (
        confirmed_agent is None
        and is_short_followup(query)
    ):

        answer = conversational_answer(
            query,
            conversation_id,
        )

        return {
            "level":
                "CONVERSATION",

            "route":
                [],

            "answer":
                answer,

            "retrievals":
                [],

            "agent_results":
                [],

            "historical_cases":
                [],

            "ranking_trace":
                [],

            "enough_evidence":
                False,

            "semantic_agent_match":
                False,

            "confirmation_required":
                False,

            "conversation_id":
                conversation_id,
        }

    # ========================================================
    # L1 RAG
    # ========================================================

    try:

        rag_results = retrieve(
            query
        )

    except Exception:

        rag_results = []

    # ========================================================
    # L1 SUCCESS
    # ========================================================

    if (
        rag_results
        and high_confidence(
            rag_results
        )
    ):

        answer = l1_answer(
            query,
            rag_results,
        )

        query_embedding = embed_texts(
            [query]
        )[0]

        db.insert_support_case(
            query=query,

            query_embedding=query_embedding,

            level="L1",

            selected_agents=[],

            findings=[
                {
                    "source":
                        result.get(
                            "document"
                        ),

                    "chunk_id":
                        result.get(
                            "chunk_id"
                        ),

                    "score":
                        result.get(
                            "score",
                            0.0,
                        ),
                }

                for result in rag_results
            ],

            answer=answer,
        )

        return {
            "level":
                "L1",

            "route":
                ["rag"],

            "answer":
                answer,

            "retrievals":
                rag_results,

            "agent_results":
                [],

            "historical_cases":
                [],

            "ranking_trace":
                [],

            "enough_evidence":
                True,

            "semantic_agent_match":
                False,

            "confirmation_required":
                False,

            "conversation_id":
                conversation_id,
        }

    # ========================================================
    # L2 ORCHESTRATOR
    #
    # IMPORTANT:
    #
    # routing_context:
    #     previous conversation + active agent
    #
    # query:
    #     current question
    #
    # ========================================================

    orchestration = orchestrate(
        query=query,

        confirmed_agent=confirmed_agent,

        routing_context=routing_context,
    )

    # ========================================================
    # CONFIRMATION
    # ========================================================

    if orchestration.get(
        "confirmation_required",
        False,
    ):

        confirmation = (
            orchestration.get(
                "confirmation",
                {},
            )
        )

        answer = orchestration.get(
            "answer",

            (
                "I found a possible matching "
                "support area. Please confirm "
                "before I continue."
            ),
        )

        return {
            "level":
                "CONFIRMATION_REQUIRED",

            "route":
                [],

            "answer":
                answer,

            "confirmation":
                confirmation,

            "retrievals":
                rag_results,

            "agent_results":
                [],

            "historical_cases":
                _historical_cases(
                    orchestration
                ),

            "ranking_trace":
                orchestration.get(
                    "ranking_trace",
                    [],
                ),

            "enough_evidence":
                False,

            "semantic_agent_match":
                False,

            "confirmation_required":
                True,

            "conversation_id":
                conversation_id,
        }

    # ========================================================
    # GUARDRAIL
    #
    # IMPORTANT:
    #
    # NEVER call Grok with a general question here.
    #
    # No supported agent =
    # unsupported request
    #
    # Therefore:
    # GUARDRAIL
    # ========================================================

    if not orchestration.get(
        "semantic_agent_match",
        False,
    ):

        answer = guardrail_message()

        return {
            "level":
                "GUARDRAIL",

            "route":
                [],

            "answer":
                answer,

            "retrievals":
                rag_results,

            "agent_results":
                [],

            "historical_cases":
                _historical_cases(
                    orchestration
                ),

            "ranking_trace":
                orchestration.get(
                    "ranking_trace",
                    [],
                ),

            "enough_evidence":
                False,

            "semantic_agent_match":
                False,

            "confirmation_required":
                False,

            "conversation_id":
                conversation_id,
        }

    # ========================================================
    # L2 FINDINGS
    # ========================================================

    findings = [
        _agent_result_to_dict(
            result
        )

        for result in orchestration.get(
            "agent_results",
            [],
        )
    ]

    selected_agents = (
        orchestration.get(
            "selected_agents",
            [],
        )
    )

    # ========================================================
    # L2 SUCCESS
    # ========================================================

    if orchestration.get(
        "enough_evidence",
        False,
    ):

        answer = l2_answer(
            query=query,

            orchestration=orchestration,

            conversation_context=
                context_text,
        )

        db.insert_support_case(
            query=query,

            query_embedding=orchestration.get(
                "query_embedding",
                embed_texts(
                    [query]
                )[0],
            ),

            level="L2",

            selected_agents=
                selected_agents,

            findings=
                findings,

            answer=
                answer,
        )

        return {
            "level":
                "L2",

            "route":
                selected_agents,

            "answer":
                answer,

            "retrievals":
                rag_results,

            "agent_results":
                findings,

            "historical_cases":
                _historical_cases(
                    orchestration
                ),

            "ranking_trace":
                orchestration.get(
                    "ranking_trace",
                    [],
                ),

            "enough_evidence":
                True,

            "semantic_agent_match":
                True,

            "confirmation_required":
                False,

            "learned_case_id":
                orchestration.get(
                    "learned_case_id"
                ),

            "contextual_agent":
                orchestration.get(
                    "contextual_agent"
                ),

            "conversation_id":
                conversation_id,
        }

    # ========================================================
    # L3
    #
    # The request WAS relevant to a supported agent,
    # but the agent could not provide enough evidence.
    # ========================================================

    try:

        # Match the db.py version that uses:
        # create_incident(
        #     query,
        #     severity,
        #     selected_agents,
        #     findings,
        # )
        incident_id = db.create_incident(
            query=query,

            severity="HIGH",

            selected_agents=
                selected_agents,

            findings=
                findings,
        )

    except TypeError:

        # Compatibility with a newer db.py that optionally
        # accepts user_id.
        incident_id = db.create_incident(
            query=query,

            severity="HIGH",

            selected_agents=
                selected_agents,

            findings=
                findings,

            user_id=user_id,
        )

    answer = (
        "I couldn't resolve this issue automatically "
        "with the available technical information.\n\n"
        f"I've created support ticket **#{incident_id}** "
        "and escalated it to human support."
    )

    return {
        "level":
            "L3",

        "route":
            selected_agents,

        "answer":
            answer,

        "incident_id":
            incident_id,

        "retrievals":
            rag_results,

        "agent_results":
            findings,

        "historical_cases":
            _historical_cases(
                orchestration
            ),

        "ranking_trace":
            orchestration.get(
                "ranking_trace",
                [],
            ),

        "enough_evidence":
            False,

        "semantic_agent_match":
            True,

        "confirmation_required":
            False,

        "conversation_id":
            conversation_id,

        "contextual_agent":
            orchestration.get(
                "contextual_agent"
            ),
    }


# ============================================================
# PDF INGESTION
# ============================================================

def ingest_pdf(
    filename: str,
    data: bytes,
) -> dict:

    from .pdf_service import (
        extract_pdf_text,
        chunk_text,
    )

    text = extract_pdf_text(
        data
    )

    if not text.strip():

        raise ValueError(
            "No extractable text found in the PDF."
        )

    chunks = chunk_text(
        text
    )

    if not chunks:

        raise ValueError(
            "No extractable text found in the PDF."
        )

    embeddings = embed_texts(
        chunks
    )

    document_id = db.insert_document(
        filename
    )

    db.insert_chunks(
        document_id,
        chunks,
        embeddings,
    )

    return {
        "document_id":
            document_id,

        "filename":
            filename,

        "chunks":
            len(chunks),
    }
