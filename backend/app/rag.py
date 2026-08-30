import json

from .config import settings
from .db import get_all_chunks
from .embeddings import cosine_similarity, embed_query


def retrieve(query: str, top_k: int | None = None) -> list[dict]:
    top_k = top_k or settings.rag_top_k

    # Convert the user's question into an embedding
    q_vector = embed_query(query)

    results = []

    # Get all PDF chunks and their stored embeddings
    for row in get_all_chunks():
        embedding = row["embedding"]

        # get_all_chunks() already converts the JSON embedding
        # into a Python list, so do not json.loads() it again.
        score = cosine_similarity(q_vector, embedding)

        results.append(
            {
                "chunk_id": row["chunk_id"],
                "document": row["document"],
                "chunk_index": row["chunk_index"],
                "text": row["text"],
                "score": score,
            }
        )

    # Highest semantic similarity first
    results.sort(
        key=lambda x: x["score"],
        reverse=True,
    )

    return results[:top_k]


def high_confidence(results: list[dict]) -> bool:
    return (
        bool(results)
        and results[0]["score"] >= settings.rag_min_score
    )