from database.mongodb import db

from services.embedding_service import (
    create_embedding
)


def cosine_similarity(
    vec1,
    vec2
):

    dot_product = sum(
        a * b
        for a, b in zip(
            vec1,
            vec2
        )
    )

    magnitude1 = sum(
        a * a
        for a in vec1
    ) ** 0.5

    magnitude2 = sum(
        b * b
        for b in vec2
    ) ** 0.5

    if (
        magnitude1 == 0
        or magnitude2 == 0
    ):
        return 0

    return (
        dot_product
        /
        (
            magnitude1
            * magnitude2
        )
    )


def find_qa_answer(
    question: str
):
    try:
        user_embedding = create_embedding(question)
        qa_list = list(db.qa_pairs.find({}))
        
        best_score = 0
        best_answer = None

        for qa in qa_list:
            qa_embedding = qa.get("question_embedding")
            if not qa_embedding:
                # Self-healing fallback: calculate and update document in DB
                try:
                    qa_embedding = create_embedding(qa["question"])
                    db.qa_pairs.update_one(
                        {"_id": qa["_id"]},
                        {"$set": {"question_embedding": qa_embedding}}
                    )
                except Exception as ee:
                    print(f"Failed to generate embedding during self-heal for QA {qa.get('_id')}: {ee}")
                    continue
            
            score = cosine_similarity(user_embedding, qa_embedding)

            if score > best_score:
                best_score = score
                best_answer = qa["answer"]

        if best_score >= 0.80:
            return best_answer

        return None
    except Exception as e:
        print(f"FIND QA ANSWER ERROR: {e}")
        return None