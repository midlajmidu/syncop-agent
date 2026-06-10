import hashlib
import uuid
import tempfile
import requests
from datetime import datetime
from pathlib import Path
from bs4 import BeautifulSoup
import fitz  # PyMuPDF
from bson import ObjectId

from database.mongodb import db
from database.redis_db import redis_client
from services.document_parser import extract_text

UPLOAD_DIR = "uploads"
ALLOWED_EXTENSIONS = {"pdf", "docx", "txt", "csv"}
MAX_FILE_SIZE = 20 * 1024 * 1024  # 20 MB

def calculate_hash(content: bytes) -> str:
    """Calculate SHA-256 hash of byte content."""
    return hashlib.sha256(content).hexdigest()

def get_agent_for_user(user_id: str):
    """Retrieve agent for user or raise exception if not found."""
    agent = db.agents.find_one({"user_id": user_id})
    if not agent:
        raise ValueError("No agent found for user")
    return agent

def handle_file_upload(user_id: str, filename: str, content: bytes) -> dict:
    """Validate, deduplicate, save and store uploaded file."""
    agent = get_agent_for_user(user_id)

    if not filename:
        raise ValueError("No file uploaded")

    extension = filename.split(".")[-1].lower()
    if extension not in ALLOWED_EXTENSIONS:
        raise ValueError("Only PDF, DOCX, TXT, and CSV files are allowed")

    if len(content) > MAX_FILE_SIZE:
        raise ValueError("File exceeds 20 MB limit")

    content_hash = calculate_hash(content)

    # Check for duplicate
    existing = db.documents.find_one({
        "user_id": user_id,
        "content_hash": content_hash
    })
    if existing:
        return {
            "message": "Document already uploaded (duplicate detected)",
            "document_id": str(existing["_id"]),
            "status": existing.get("status", "uploaded"),
            "duplicate": True
        }

    # Save File
    Path(UPLOAD_DIR).mkdir(exist_ok=True)
    unique_filename = f"{uuid.uuid4()}_{filename}"
    file_path = f"{UPLOAD_DIR}/{unique_filename}"

    with open(file_path, "wb") as f:
        f.write(content)

    # Extract Text
    extracted_text = extract_text(file_path, extension)
    if not extracted_text or not extracted_text.strip():
        # Clean up file on failure
        try:
            Path(file_path).unlink()
        except Exception:
            pass
        raise ValueError("Unable to extract text from file or file is empty")

    # Store Metadata
    document = {
        "user_id": user_id,
        "agent_id": str(agent["_id"]),
        "file_name": filename,
        "file_type": extension,
        "file_path": file_path,
        "file_size": len(content),
        "content": extracted_text,
        "content_hash": content_hash,
        "status": "uploaded",
        "created_at": datetime.utcnow(),
        "processed": False,
        "source_type": "file"
    }

    result = db.documents.insert_one(document)
    return {
        "message": "Document uploaded successfully",
        "document_id": str(result.inserted_id),
        "status": "uploaded",
        "duplicate": False
    }

def handle_text_upload(user_id: str, content: str) -> dict:
    """Validate, deduplicate and store raw text content."""
    agent = get_agent_for_user(user_id)

    content_bytes = content.encode("utf-8")
    content_hash = calculate_hash(content_bytes)

    # Check duplicate
    existing = db.documents.find_one({
        "user_id": user_id,
        "content_hash": content_hash
    })
    if existing:
        return {
            "message": "Text already uploaded (duplicate detected)",
            "document_id": str(existing["_id"]),
            "status": existing.get("status", "uploaded"),
            "duplicate": True
        }

    document = {
        "user_id": user_id,
        "agent_id": str(agent["_id"]),
        "source_type": "text",
        "content": content,
        "file_size": len(content_bytes),
        "content_hash": content_hash,
        "status": "uploaded",
        "created_at": datetime.utcnow(),
        "processed": False
    }

    result = db.documents.insert_one(document)
    return {
        "message": "Text uploaded successfully",
        "document_id": str(result.inserted_id),
        "status": "uploaded",
        "duplicate": False
    }

def handle_url_upload(user_id: str, url: str) -> dict:
    """Fetch URL, extract text, validate, deduplicate and store content."""
    agent = get_agent_for_user(user_id)

    if not (url.startswith("http://") or url.startswith("https://")):
        raise ValueError("Invalid URL schema")

    try:
        response = requests.get(url, timeout=15)
    except Exception as e:
        raise ValueError(f"Unable to access URL: {str(e)}")

    if response.status_code != 200:
        raise ValueError(f"URL returned status code {response.status_code}")

    content_type = response.headers.get("content-type", "")

    # PDF URL
    if "application/pdf" in content_type:
        with tempfile.NamedTemporaryFile(delete=False, suffix=".pdf") as temp_pdf:
            temp_pdf.write(response.content)
            temp_path = temp_pdf.name

        try:
            pdf = fitz.open(temp_path)
            content = ""
            for page in pdf:
                content += page.get_text() + "\n"
            pdf.close()
        finally:
            try:
                Path(temp_path).unlink()
            except Exception:
                pass
    # HTML URL
    else:
        soup = BeautifulSoup(response.text, "html.parser")
        content = soup.get_text(separator=" ", strip=True)

    if len(content.strip()) < 20:
        raise ValueError("No readable content found (minimum 20 characters)")

    content_bytes = content.encode("utf-8")
    content_hash = calculate_hash(content_bytes)

    # Check duplicate
    existing = db.documents.find_one({
        "user_id": user_id,
        "content_hash": content_hash
    })
    if existing:
        return {
            "message": "URL already processed (duplicate content detected)",
            "document_id": str(existing["_id"]),
            "status": existing.get("status", "uploaded"),
            "duplicate": True
        }

    document = {
        "user_id": user_id,
        "agent_id": str(agent["_id"]),
        "source_type": "url",
        "url": url,
        "content": content,
        "file_size": len(content_bytes),
        "content_hash": content_hash,
        "status": "uploaded",
        "created_at": datetime.utcnow(),
        "processed": False
    }

    result = db.documents.insert_one(document)
    return {
        "message": "URL uploaded successfully",
        "document_id": str(result.inserted_id),
        "status": "uploaded",
        "duplicate": False
    }

def start_processing_job(user_id: str) -> dict:
    """
    Find all uploaded (unprocessed) documents, mark them queued,
    store their exact IDs in the job record, and push the job to the queue.

    The worker uses job["document_ids"] to process ONLY these specific
    documents — preventing two concurrent jobs from racing over the same files.
    """
    documents = list(db.documents.find({
        "user_id": user_id,
        "status": {"$in": ["uploaded", "failed"]}
    }))

    if len(documents) == 0:
        raise ValueError("No uploaded or failed documents found to process")

    document_ids = [str(doc["_id"]) for doc in documents]

    # Mark the exact documents as queued atomically
    db.documents.update_many(
        {"_id": {"$in": [doc["_id"] for doc in documents]}},
        {"$set": {"status": "queued"}}
    )

    job_id = str(uuid.uuid4())
    job = {
        "job_id": job_id,
        "user_id": user_id,
        "status": "queued",
        "document_ids": document_ids,       # ← critical: exact doc list
        "total_documents": len(document_ids),
        "processed_documents": 0,
        "created_at": datetime.utcnow()
    }

    db.processing_jobs.insert_one(job)
    redis_client.lpush("document_queue", job_id)

    return {
        "message": "Processing started",
        "job_id": job_id,
        "total_documents": len(document_ids)
    }
