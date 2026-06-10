from datetime import datetime
from pathlib import Path
from bson import ObjectId
from bson.errors import InvalidId
from pydantic import BaseModel, Field
from fastapi import (
    APIRouter,
    UploadFile,
    File,
    HTTPException,
    status,
    Depends
)

from database.mongodb import db
from dependencies.auth import get_current_user
import services.document_service as doc_service
from dependencies.rate_limit import check_upload_rate_limit, check_process_rate_limit

router = APIRouter()

class TextUploadRequest(BaseModel):
    content: str = Field(min_length=20, max_length=100000)

class UrlUploadRequest(BaseModel):
    url: str = Field(min_length=5, max_length=2000)

@router.post(
    "/documents/upload",
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(check_upload_rate_limit)]
)
async def upload_document(
    file: UploadFile = File(...),
    current_user=Depends(get_current_user)
):
    try:
        content = await file.read()
        result = doc_service.handle_file_upload(
            user_id=str(current_user["_id"]),
            filename=file.filename or "",
            content=content
        )
        return result
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        print("UPLOAD DOCUMENT ERROR:", e)
        raise HTTPException(status_code=500, detail="Internal server error")

@router.get("/files")
def get_files(current_user=Depends(get_current_user)):
    try:
        files = list(db.documents.find({"user_id": str(current_user["_id"])}))
        response = []
        for file in files:
            response.append({
                "document_id": str(file["_id"]),
                "file_name": file.get("file_name") or file.get("url") or "Raw Text",
                "source_type": file.get("source_type") or "file",
                "status": file.get("status", "uploaded"),
                "processed": file.get("processed", False),
                "file_size": file.get("file_size", 0),
                "created_at": file.get("created_at")
            })
        return response
    except Exception as e:
        print("GET FILES ERROR:", e)
        raise HTTPException(status_code=500, detail="Internal server error")

@router.delete("/files/{file_id}")
def delete_file(
    file_id: str,
    current_user=Depends(get_current_user)
):
    try:
        file = db.documents.find_one({
            "_id": ObjectId(file_id),
            "user_id": str(current_user["_id"])
        })
        if not file:
            raise HTTPException(status_code=404, detail="File not found")

        # Physical file delete
        file_path = file.get("file_path")
        if file_path:
            path = Path(file_path)
            if path.exists():
                try:
                    path.unlink()
                except Exception as pe:
                    print(f"Failed to delete physical file {file_path}: {pe}")

        db.documents.delete_one({
            "_id": ObjectId(file_id),
            "user_id": str(current_user["_id"])
        })
        return {"message": "File deleted successfully"}
    except InvalidId:
        raise HTTPException(status_code=400, detail="Invalid file id")
    except HTTPException:
        raise
    except Exception as e:
        print("DELETE FILE ERROR:", e)
        raise HTTPException(status_code=500, detail="Internal server error")

@router.post(
    "/documents/upload/text",
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(check_upload_rate_limit)]
)
def upload_text(
    data: TextUploadRequest,
    current_user=Depends(get_current_user)
):
    try:
        result = doc_service.handle_text_upload(
            user_id=str(current_user["_id"]),
            content=data.content
        )
        return result
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        print("TEXT UPLOAD ERROR:", e)
        raise HTTPException(status_code=500, detail="Internal server error")

@router.post(
    "/documents/upload/url",
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(check_upload_rate_limit)]
)
def upload_url(
    data: UrlUploadRequest,
    current_user=Depends(get_current_user)
):
    try:
        result = doc_service.handle_url_upload(
            user_id=str(current_user["_id"]),
            url=data.url
        )
        return result
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        print("URL UPLOAD ERROR:", e)
        raise HTTPException(status_code=500, detail="Internal server error")

@router.post("/documents/process", dependencies=[Depends(check_process_rate_limit)])
def process_documents(current_user=Depends(get_current_user)):
    try:
        result = doc_service.start_processing_job(user_id=str(current_user["_id"]))
        return result
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        print("PROCESS DOCUMENT ERROR:", e)
        raise HTTPException(status_code=500, detail="Internal server error")

@router.get("/documents/status/{job_id}")
def get_processing_status(
    job_id: str,
    current_user=Depends(get_current_user)
):
    try:
        job = db.processing_jobs.find_one({
            "job_id": job_id,
            "user_id": str(current_user["_id"])
        })
        if not job:
            raise HTTPException(status_code=404, detail="Job not found")

        job["_id"] = str(job["_id"])
        return job
    except HTTPException:
        raise
    except Exception as e:
        print("STATUS ERROR:", e)
        raise HTTPException(status_code=500, detail="Internal server error")