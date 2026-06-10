from database.pinecone_db import index


def save_vector(
    chunk_id,
    embedding,
    metadata
):

    index.upsert(
        vectors=[
            {
                "id": chunk_id,
                "values": embedding,
                "metadata": metadata
            }
        ]
    )


def search_vectors(
    embedding,
    user_id,
    top_k=5
):

    results = index.query(
        vector=embedding,
        top_k=top_k,
        include_metadata=True,
        filter={
            "user_id": user_id
        }
    )

    return results