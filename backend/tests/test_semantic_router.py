from backend.app.agent_registry import DEFAULT_AGENT_PROFILES
from backend.app.embeddings import embed_texts, cosine_similarity


def test_semantic_db_profile_is_closer_to_database_query():
    descriptions = [x[1] for x in DEFAULT_AGENT_PROFILES]
    vectors = embed_texts(descriptions)
    query = embed_texts(["database connection timeout"])[0]

    scores = [
        cosine_similarity(query, vector)
        for vector in vectors
    ]

    names = [x[0] for x in DEFAULT_AGENT_PROFILES]
    assert names[scores.index(max(scores))] == "db_agent"
