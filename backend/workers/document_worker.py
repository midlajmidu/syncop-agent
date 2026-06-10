import time
import uuid
from bson import ObjectId

from database.mongodb import db
from database.redis_db import redis_client

from services.chunking_service import create_chunks
from services.embedding_service import create_embedding
from services.vector_service import save_vector


def log(msg: str):
    """Timestamped console log for the worker."""
    print(f"[WORKER] {msg}", flush=True)


log("Document Worker Started — waiting for jobs...")

while True:

    try:

        job = redis_client.brpop("document_queue", timeout=5)

        if not job:
            continue

        job_id = str(job[1])

        log(f"==============================")
        log(f"Processing Started — Job ID: {job_id}")

        # ── Mark job as processing ─────────────────────────────────────────────
        db.processing_jobs.update_one(
            {"job_id": job_id},
            {"$set": {"status": "processing"}}
        )

        job_data = db.processing_jobs.find_one({"job_id": job_id})

        if not job_data:
            log(f"WARN: Job {job_id} not found in DB — skipping")
            continue

        user_id = job_data["user_id"]

        # ── Retrieve EXACT document IDs stored at job-creation time ───────────
        # This prevents racing with other jobs or re-processing docs that were
        # already handled by a previous job for the same user.
        document_ids = job_data.get("document_ids", [])
        if not document_ids:
            log(f"WARN: Job {job_id} has no document_ids — falling back to user scan")
            # Backward-compat: if an old job record lacks document_ids, scan user
            documents = list(
                db.documents.find({"user_id": user_id, "status": "queued"})
            )
        else:
            object_ids = [ObjectId(did) for did in document_ids]
            documents = list(
                db.documents.find(
                    {"_id": {"$in": object_ids}, "processed": False}
                )
            )

        log(f"Documents to process: {len(documents)}")

        if not documents:
            log(f"No eligible documents found for Job {job_id} — marking complete")
            db.processing_jobs.update_one(
                {"job_id": job_id},
                {"$set": {"status": "completed", "processed_documents": 0}}
            )
            continue

        processed_count = 0

        for document in documents:

            document_id = str(document["_id"])
            doc_name = document.get("file_name") or document.get("url") or "text-snippet"

            try:

                log(f"--- Document Started: {document_id} ({doc_name})")

                # Mark document as processing
                db.documents.update_one(
                    {"_id": document["_id"]},
                    {"$set": {"status": "processing"}}
                )

                # ── Load content ───────────────────────────────────────────────
                content = document.get("content", "")

                if not content or not content.strip():
                    log(f"SKIP: Document {document_id} has no extractable content")
                    db.documents.update_one(
                        {"_id": document["_id"]},
                        {"$set": {"status": "failed", "error": "No content"}}
                    )
                    continue

                log(f"Document Loaded — chars: {len(content)}")

                # ── Chunking ───────────────────────────────────────────────────
                chunks = create_chunks(content)
                log(f"Chunk Count: {len(chunks)}")

                if not chunks:
                    log(f"SKIP: Document {document_id} produced zero chunks")
                    db.documents.update_one(
                        {"_id": document["_id"]},
                        {"$set": {"status": "failed", "error": "Zero chunks produced"}}
                    )
                    continue

                # ── Embed + Upsert each chunk ──────────────────────────────────
                for chunk_index, chunk in enumerate(chunks):

                    chunk_id = str(uuid.uuid4())

                    db.document_chunks.insert_one({
                        "chunk_id": chunk_id,
                        "user_id": user_id,
                        "document_id": document_id,
                        "chunk_index": chunk_index,
                        "content": chunk
                    })

                    log(f"Embedding Generated — chunk {chunk_index + 1}/{len(chunks)}")
                    embedding = create_embedding(chunk)

                    log(f"Pinecone Upload Started — chunk {chunk_index + 1}/{len(chunks)}")
                    save_vector(
                        chunk_id,
                        embedding,
                        {
                            "user_id": user_id,
                            "document_id": document_id,
                            "chunk_index": chunk_index,
                            "content": chunk
                        }
                    )
                    log(f"Pinecone Upload Complete — chunk {chunk_index + 1}/{len(chunks)}")

                # ── Mark document completed ────────────────────────────────────
                db.documents.update_one(
                    {"_id": document["_id"]},
                    {"$set": {"processed": True, "status": "completed"}}
                )

                processed_count += 1
                log(f"Processing Complete — Document {document_id}")

                # ── Update running job counter ─────────────────────────────────
                db.processing_jobs.update_one(
                    {"job_id": job_id},
                    {"$set": {"processed_documents": processed_count}}
                )

            except Exception as doc_error:

                log(f"Processing Failed — Document {document_id}: {doc_error}")

                db.documents.update_one(
                    {"_id": document["_id"]},
                    {"$set": {"status": "failed", "error": str(doc_error)}}
                )

                continue  # Move on to the next document

        # ── Finalise job ───────────────────────────────────────────────────────
        final_status = "completed" if processed_count > 0 else "failed"
        db.processing_jobs.update_one(
            {"job_id": job_id},
            {
                "$set": {
                    "status": final_status,
                    "processed_documents": processed_count,
                    "completed_at": __import__("datetime").datetime.utcnow()
                }
            }
        )

        log(f"Job {job_id} {final_status.upper()} — {processed_count}/{len(documents)} documents processed")
        log(f"==============================")

    except Exception as worker_error:

        log(f"WORKER FATAL ERROR: {worker_error}")

    time.sleep(1)