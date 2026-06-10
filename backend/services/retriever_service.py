from services.embedding_service import (
    create_embedding
)

from services.vector_service import (
    search_vectors
)


def retrieve_context(
    question: str,
    user_id: str,
    top_k: int = 5
):

    query_embedding = create_embedding(
        question
    )

    results = search_vectors(
        query_embedding,
        user_id,
        top_k
    )

    contexts = []

    for match in results["matches"]:

        contexts.append(
            {
                "score":
                match["score"],

                "content":
                match["metadata"]["content"]
            }
        )

    return contexts