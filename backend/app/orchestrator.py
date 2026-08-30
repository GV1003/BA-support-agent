from dataclasses import dataclass

from . import db

from .agents import (
    db_agent,
    github_agent,
    application_agent,
)

from .agents.base import AgentResult

from .embeddings import (
    cosine_similarity,
    embed_query,
)


# ============================================================
# REGISTERED AGENTS
# ============================================================

AGENT_FUNCTIONS = {
    "db_agent": db_agent.run,
    "github_agent": github_agent.run,
    "application_agent": application_agent.run,
}


# ============================================================
# AGENT CANDIDATE
# ============================================================

@dataclass
class AgentCandidate:
    name: str
    semantic_score: float
    profile_score: float
    memory_score: float


# ============================================================
# THRESHOLDS
# ============================================================

# Your actual embedding scores showed:
#
# github profile score:
#     ~0.44 for strong GitHub questions
#
# combined score:
#     ~0.33
#
# Therefore 0.45 was too high.
#
# These are intentionally separated from the
# capability threshold.

AGENT_MIN_SCORE = 0.22

CAPABILITY_MIN_SCORE = 0.05

MEMORY_MIN_SCORE = 0.55

MIN_EVIDENCE = 1

MAX_AGENTS = 2


# ============================================================
# ROUTING HELPERS
# ============================================================

def _normalize_agent_name(
    agent_name: str | None,
) -> str | None:

    if not agent_name:
        return None

    return (
        str(agent_name)
        .strip()
        .lower()
    )


def _get_contextual_agent(
    routing_context: str,
) -> str | None:

    if not routing_context:
        return None

    for line in routing_context.splitlines():

        line = line.strip()

        if line.startswith(
            "ACTIVE_AGENT="
        ):

            agent = line.split(
                "=",
                1,
            )[1].strip()

            return _normalize_agent_name(
                agent
            )

    return None


# ============================================================
# RANK AGENTS
# ============================================================

def rank_agents(
    query_embedding: list[float],
    historical_cases: list[dict],
) -> list[AgentCandidate]:

    profiles = db.get_agent_profiles()

    memory_by_agent: dict[str, float] = {}

    # --------------------------------------------------------
    # Learned memory
    # --------------------------------------------------------

    for case in historical_cases:

        score = float(
            case.get(
                "score",
                0.0,
            )
        )

        # Support normal support-case format
        for agent in case.get(
            "selected_agents",
            [],
        ):

            normalized_agent = (
                _normalize_agent_name(
                    agent
                )
            )

            if normalized_agent:

                memory_by_agent[
                    normalized_agent
                ] = max(
                    memory_by_agent.get(
                        normalized_agent,
                        0.0,
                    ),
                    score,
                )

        # Support learned_cases format
        agent_name = _normalize_agent_name(
            case.get(
                "agent_name"
            )
        )

        if agent_name:

            memory_by_agent[
                agent_name
            ] = max(
                memory_by_agent.get(
                    agent_name,
                    0.0,
                ),
                score,
            )

    candidates = []

    # --------------------------------------------------------
    # Semantic profile ranking
    # --------------------------------------------------------

    for profile in profiles:

        agent_name = _normalize_agent_name(
            profile.get(
                "agent_name"
            )
        )

        embedding = profile.get(
            "embedding"
        )

        if not agent_name:
            continue

        if not embedding:
            continue

        try:

            profile_score = cosine_similarity(
                query_embedding,
                embedding,
            )

            profile_score = float(
                profile_score
            )

        except Exception:

            continue

        memory_score = float(
            memory_by_agent.get(
                agent_name,
                0.0,
            )
        )

        combined_score = (
            0.75 * profile_score
            + 0.25 * memory_score
        )

        candidates.append(
            AgentCandidate(
                name=agent_name,

                semantic_score=float(
                    combined_score
                ),

                profile_score=profile_score,

                memory_score=memory_score,
            )
        )

    candidates.sort(
        key=lambda item:
            item.semantic_score,
        reverse=True,
    )

    return candidates


# ============================================================
# RANK CAPABILITIES
# ============================================================

def rank_capabilities(
    agent_name: str,
    query_embedding: list[float],
) -> list[dict]:

    capabilities = db.get_capabilities(
        agent_name
    )

    ranked = []

    for capability in capabilities:

        embedding = capability.get(
            "embedding"
        )

        if not embedding:

            continue

        try:

            score = cosine_similarity(
                query_embedding,
                embedding,
            )

            score = float(
                score
            )

        except Exception:

            continue

        ranked.append(
            {
                "agent":
                    agent_name,

                "capability":
                    capability[
                        "capability_name"
                    ],

                "description":
                    capability.get(
                        "description",
                        "",
                    ),

                "score":
                    score,
            }
        )

    ranked.sort(
        key=lambda item:
            item["score"],
        reverse=True,
    )

    return ranked


# ============================================================
# EXECUTE ONE AGENT
# ============================================================

def execute_single_agent(
    agent_name: str,
    capability: str,
    query: str,
) -> AgentResult:

    agent_function = AGENT_FUNCTIONS.get(
        agent_name
    )

    if not agent_function:

        return AgentResult(
            agent=agent_name,

            capability=capability,

            success=False,

            summary=(
                "Agent is not registered."
            ),

            evidence=[],

            confidence=0.0,

            error=(
                f"Unknown agent: "
                f"{agent_name}"
            ),
        )

    try:

        result = agent_function(
            query,
            capability,
        )

        return result

    except Exception as exc:

        return AgentResult(
            agent=agent_name,

            capability=capability,

            success=False,

            summary=(
                "Agent execution failed."
            ),

            evidence=[],

            confidence=0.0,

            error=str(exc),
        )


# ============================================================
# EXECUTE SELECTED AGENTS
# ============================================================

def execute_agents(
    candidates: list[AgentCandidate],
    query: str,
    query_embedding: list[float],
) -> list[AgentResult]:

    results = []

    for candidate in candidates:

        capability_rankings = (
            rank_capabilities(
                candidate.name,
                query_embedding,
            )
        )

        if not capability_rankings:
            continue

        capability = (
            capability_rankings[0]
        )

        capability_score = float(
            capability["score"]
        )

        # ----------------------------------------------------
        # IMPORTANT
        #
        # Current query embedding is used here.
        #
        # The routing/context embedding is NOT used
        # for capability matching.
        # ----------------------------------------------------

        if (
            capability_score
            < CAPABILITY_MIN_SCORE
        ):

            continue

        result = execute_single_agent(
            agent_name=candidate.name,

            capability=capability[
                "capability"
            ],

            query=query,
        )

        results.append(
            result
        )

    return results


# ============================================================
# EVIDENCE CHECK
# ============================================================

def has_enough_evidence(
    results: list[AgentResult],
) -> bool:

    successful = [
        result

        for result in results

        if (
            result.success
            and bool(
                result.evidence
            )
        )
    ]

    return (
        len(successful)
        >= MIN_EVIDENCE
    )


# ============================================================
# RANKING TRACE
# ============================================================

def create_ranking_trace(
    candidates: list[AgentCandidate],
) -> list[dict]:

    return [
        {
            "agent":
                candidate.name,

            "score":
                round(
                    candidate.semantic_score,
                    4,
                ),

            "profile_score":
                round(
                    candidate.profile_score,
                    4,
                ),

            "memory_score":
                round(
                    candidate.memory_score,
                    4,
                ),
        }

        for candidate in candidates
    ]


# ============================================================
# CONFIRMATION
# ============================================================

def build_confirmation(
    candidate: AgentCandidate,
    capability: dict,
) -> dict:

    labels = {
        "github_agent":
            "GitHub",

        "db_agent":
            "database",

        "application_agent":
            "application",
    }

    label = labels.get(
        candidate.name,
        candidate.name,
    )

    return {
        "required":
            True,

        "agent":
            candidate.name,

        "capability":
            capability[
                "capability"
            ],

        "score":
            round(
                candidate.semantic_score,
                4,
            ),

        "profile_score":
            round(
                candidate.profile_score,
                4,
            ),

        "capability_score":
            round(
                capability["score"],
                4,
            ),

        "question":
            (
                f"Your question appears to be "
                f"related to {label}. "
                f"Do you want me to use the "
                f"{label} agent?"
            ),
    }


# ============================================================
# LEARNING
# ============================================================

def learn_confirmed_case(
    query: str,
    query_embedding: list[float],
    agent_name: str,
    capability_name: str,
    result: AgentResult,
) -> int:

    resolution = (
        result.summary
        or
        "User confirmed this agent "
        "for the query."
    )

    return db.insert_learned_case(
        query=query,

        query_embedding=query_embedding,

        agent_name=agent_name,

        capability_name=capability_name,

        resolution=resolution,
    )


# ============================================================
# RESULT BUILDER
# ============================================================

def _result(
    query_embedding,
    selected_agents,
    agent_results,
    historical_cases,
    ranking_trace,
    enough_evidence,
    semantic_agent_match,
    confirmation_required=False,
    confirmation=None,
    learned_case_id=None,
    contextual_agent=None,
):

    data = {
        "level":
            (
                "L2"
                if semantic_agent_match
                else "CONVERSATION"
            ),

        "query_embedding":
            query_embedding,

        "selected_agents":
            selected_agents,

        "agent_results":
            agent_results,

        "historical_cases":
            historical_cases,

        "ranking_trace":
            ranking_trace,

        "enough_evidence":
            enough_evidence,

        "semantic_agent_match":
            semantic_agent_match,

        "confirmation_required":
            confirmation_required,
    }

    if confirmation is not None:

        data["confirmation"] = (
            confirmation
        )

    if learned_case_id is not None:

        data["learned_case_id"] = (
            learned_case_id
        )

    if contextual_agent:

        data["contextual_agent"] = (
            contextual_agent
        )

    return data


# ============================================================
# MAIN ORCHESTRATOR
# ============================================================

def orchestrate(
    query: str,
    confirmed_agent: str | None = None,
    routing_context: str = "",
) -> dict:

    query = query.strip()

    confirmed_agent = (
        _normalize_agent_name(
            confirmed_agent
        )
    )

    # ========================================================
    # EMPTY QUERY
    # ========================================================

    if not query:

        return _result(
            query_embedding=[],

            selected_agents=[],

            agent_results=[],

            historical_cases=[],

            ranking_trace=[],

            enough_evidence=False,

            semantic_agent_match=False,
        )

    # ========================================================
    # CONTEXTUAL AGENT
    # ========================================================

    contextual_agent = (
        _get_contextual_agent(
            routing_context
        )
    )

    # ========================================================
    # TWO DIFFERENT EMBEDDINGS
    #
    # 1. routing_embedding:
    #    conversation context + current query
    #
    #    Used for deciding WHICH AGENT.
    #
    # 2. query_embedding:
    #    current query only
    #
    #    Used for deciding WHICH CAPABILITY.
    #
    # This distinction fixes:
    #
    # "What is the repository?"
    # followed by
    # "Is it public?"
    #
    # ========================================================

    if routing_context.strip():

        routing_text = (
            "Previous conversation:\n"
            f"{routing_context.strip()}\n\n"
            "Current user question:\n"
            f"{query}"
        )

    else:

        routing_text = query

    routing_embedding = embed_query(
        routing_text
    )

    query_embedding = embed_query(
        query
    )

    # ========================================================
    # LEARNED MEMORY
    #
    # Use routing embedding here because memory should
    # understand the conversation topic.
    # ========================================================

    historical_cases = db.find_similar_cases(
        routing_embedding,

        cosine_similarity,

        limit=5,
    )

    useful_memory = [
        case

        for case in historical_cases

        if float(
            case.get(
                "score",
                0.0,
            )
        )
        >= MEMORY_MIN_SCORE
    ]

    # ========================================================
    # AGENT RANKING
    # ========================================================

    candidates = rank_agents(
        routing_embedding,
        useful_memory,
    )

    ranking_trace = (
        create_ranking_trace(
            candidates
        )
    )

    # ========================================================
    # CONFIRMED AGENT
    #
    # If frontend explicitly sends:
    #
    # confirmed_agent=github_agent
    #
    # use that agent.
    # ========================================================

    if confirmed_agent:

        confirmed_candidate = next(
            (
                candidate

                for candidate in candidates

                if candidate.name
                == confirmed_agent
            ),
            None,
        )

        # ----------------------------------------------------
        # Agent may not be ranked highly because the current
        # query is short. If it is a valid registered agent,
        # still allow it.
        # ----------------------------------------------------

        if confirmed_candidate is None:

            profiles = (
                db.get_agent_profiles()
            )

            exists = any(
                _normalize_agent_name(
                    profile.get(
                        "agent_name"
                    )
                )
                == confirmed_agent

                for profile in profiles
            )

            if not exists:

                return _result(
                    query_embedding=
                        query_embedding,

                    selected_agents=[],

                    agent_results=[],

                    historical_cases=
                        useful_memory,

                    ranking_trace=
                        ranking_trace,

                    enough_evidence=False,

                    semantic_agent_match=
                        False,
                )

            confirmed_candidate = (
                AgentCandidate(
                    name=confirmed_agent,

                    semantic_score=0.0,

                    profile_score=0.0,

                    memory_score=0.0,
                )
            )

        selected = [
            confirmed_candidate
        ]

        results = execute_agents(
            selected,
            query,
            query_embedding,
        )

        learned_case_id = None

        if results:

            successful_result = next(
                (
                    result

                    for result in results

                    if result.success
                ),
                None,
            )

            if successful_result:

                learned_case_id = (
                    learn_confirmed_case(
                        query=
                            query,

                        query_embedding=
                            query_embedding,

                        agent_name=
                            successful_result.agent,

                        capability_name=
                            successful_result.capability,

                        result=
                            successful_result,
                    )
                )

        enough_evidence = (
            has_enough_evidence(
                results
            )
        )

        return _result(
            query_embedding=
                query_embedding,

            selected_agents=[
                confirmed_agent
            ],

            agent_results=
                results,

            historical_cases=
                useful_memory,

            ranking_trace=
                ranking_trace,

            enough_evidence=
                enough_evidence,

            semantic_agent_match=
                True,

            learned_case_id=
                learned_case_id,

            contextual_agent=
                contextual_agent,
        )

    # ========================================================
    # CONTEXTUAL AGENT FOLLOW-UP
    #
    # Example:
    #
    # First:
    # "What is the repository name?"
    #
    # route:
    # github_agent
    #
    # Next:
    # "Is it public?"
    #
    # ACTIVE_AGENT=github_agent
    #
    # We use github_agent even if the standalone query
    # has a low generic GitHub profile score.
    # ========================================================

    if contextual_agent:

        contextual_candidate = next(
            (
                candidate

                for candidate in candidates

                if candidate.name
                == contextual_agent
            ),
            None,
        )

        # ----------------------------------------------------
        # If active agent was not in current ranking,
        # reconstruct it from the profile.
        # ----------------------------------------------------

        if contextual_candidate is None:

            profiles = (
                db.get_agent_profiles()
            )

            profile = next(
                (
                    item

                    for item in profiles

                    if _normalize_agent_name(
                        item.get(
                            "agent_name"
                        )
                    )
                    == contextual_agent
                ),
                None,
            )

            if profile:

                contextual_profile_score = (
                    cosine_similarity(
                        routing_embedding,
                        profile[
                            "embedding"
                        ],
                    )
                )

                contextual_candidate = (
                    AgentCandidate(
                        name=
                            contextual_agent,

                        semantic_score=
                            float(
                                contextual_profile_score
                            ),

                        profile_score=
                            float(
                                contextual_profile_score
                            ),

                        memory_score=
                            0.0,
                    )
                )

        if contextual_candidate:

            # ------------------------------------------------
            # CAPABILITY MATCHING MUST USE CURRENT QUERY
            # ------------------------------------------------

            contextual_capabilities = (
                rank_capabilities(
                    contextual_agent,
                    query_embedding,
                )
            )

            if contextual_capabilities:

                best_capability = (
                    contextual_capabilities[0]
                )

                # --------------------------------------------
                # For contextual follow-ups we allow a lower
                # capability similarity because the active
                # agent is already established by the
                # conversation.
                # --------------------------------------------

                contextual_capability_ok = (
                    best_capability["score"]
                    >= CAPABILITY_MIN_SCORE
                )

                if contextual_capability_ok:

                    selected = [
                        contextual_candidate
                    ]

                    results = execute_agents(
                        selected,
                        query,
                        query_embedding,
                    )

                    # ----------------------------------------
                    # FALLBACK:
                    #
                    # execute_agents may reject capability
                    # if its score is unexpectedly low.
                    #
                    # For a known active agent, directly
                    # execute the best capability.
                    # ----------------------------------------

                    if not results:

                        direct_result = (
                            execute_single_agent(
                                agent_name=
                                    contextual_agent,

                                capability=
                                    best_capability[
                                        "capability"
                                    ],

                                query=query,
                            )
                        )

                        results = [
                            direct_result
                        ]

                    learned_case_id = None

                    # ------------------------------------------------
                    # Learn successful contextual follow-ups.
                    #
                    # This creates memory such as:
                    #
                    # "Is it public?" -> github_agent
                    # "What is the branch?" -> github_agent
                    # ------------------------------------------------

                    if results:

                        successful_result = next(
                            (
                                result

                                for result in results

                                if result.success
                            ),
                            None,
                        )

                        if successful_result:

                            learned_case_id = (
                                learn_confirmed_case(
                                    query=
                                        query,

                                    query_embedding=
                                        query_embedding,

                                    agent_name=
                                        successful_result.agent,

                                    capability_name=
                                        successful_result.capability,

                                    result=
                                        successful_result,
                                )
                            )

                    enough_evidence = (
                        has_enough_evidence(
                            results
                        )
                    )

                    return _result(
                        query_embedding=
                            query_embedding,

                        selected_agents=[
                            contextual_agent
                        ],

                        agent_results=
                            results,

                        historical_cases=
                            useful_memory,

                        ranking_trace=
                            ranking_trace,

                        enough_evidence=
                            enough_evidence,

                        semantic_agent_match=
                            True,

                        learned_case_id=
                            learned_case_id,

                        contextual_agent=
                            contextual_agent,
                    )

    # ========================================================
    # NO CANDIDATES
    # ========================================================

    if not candidates:

        return _result(
            query_embedding=
                query_embedding,

            selected_agents=[],

            agent_results=[],

            historical_cases=
                useful_memory,

            ranking_trace=
                ranking_trace,

            enough_evidence=False,

            semantic_agent_match=False,
        )

    # ========================================================
    # TOP AGENT
    # ========================================================

    top_candidate = candidates[0]

    # ========================================================
    # TOP CAPABILITY
    #
    # IMPORTANT:
    #
    # Capability uses CURRENT QUERY ONLY.
    # ========================================================

    top_capabilities = (
        rank_capabilities(
            top_candidate.name,
            query_embedding,
        )
    )

    if not top_capabilities:

        return _result(
            query_embedding=
                query_embedding,

            selected_agents=[],

            agent_results=[],

            historical_cases=
                useful_memory,

            ranking_trace=
                ranking_trace,

            enough_evidence=False,

            semantic_agent_match=False,
        )

    top_capability = (
        top_capabilities[0]
    )

    # ========================================================
    # AGENT + CAPABILITY VALIDATION
    # ========================================================

    agent_is_strong = (
        top_candidate.semantic_score
        >= AGENT_MIN_SCORE
    )

    capability_is_strong = (
        top_capability["score"]
        >= CAPABILITY_MIN_SCORE
    )

    # --------------------------------------------------------
    # Neither agent nor capability understands the query.
    # --------------------------------------------------------

    if (
        not agent_is_strong
        and not capability_is_strong
    ):

        return _result(
            query_embedding=
                query_embedding,

            selected_agents=[],

            agent_results=[],

            historical_cases=
                useful_memory,

            ranking_trace=
                ranking_trace,

            enough_evidence=False,

            semantic_agent_match=False,
        )

    # ========================================================
    # AUTOMATIC AGENT SELECTION
    # ========================================================

    eligible = [
        candidate

        for candidate in candidates

        if candidate.semantic_score
        >= AGENT_MIN_SCORE
    ]

    # --------------------------------------------------------
    # If the profile score is weak but the capability strongly
    # matches, still use the top agent.
    # --------------------------------------------------------

    if not eligible:

        selected = [
            top_candidate
        ]

    else:

        selected = eligible[
            :MAX_AGENTS
        ]

    # ========================================================
    # EXECUTE
    # ========================================================

    results = execute_agents(
        selected,
        query,
        query_embedding,
    )

    # ========================================================
    # LEARNING
    #
    # Automatic successful queries are NOT inserted into
    # learned_cases here unless confirmed.
    #
    # Confirmed queries are learned through the
    # confirmed_agent path above.
    # ========================================================

    learned_case_id = None

    # ========================================================
    # EVIDENCE
    # ========================================================

    enough_evidence = (
        has_enough_evidence(
            results
        )
    )

    # ========================================================
    # FINAL
    # ========================================================

    return _result(
        query_embedding=
            query_embedding,

        selected_agents=[
            candidate.name
            for candidate in selected
        ],

        agent_results=
            results,

        historical_cases=
            useful_memory,

        ranking_trace=
            ranking_trace,

        enough_evidence=
            enough_evidence,

        semantic_agent_match=
            True,

        learned_case_id=
            learned_case_id,

        contextual_agent=
            contextual_agent,
    )
