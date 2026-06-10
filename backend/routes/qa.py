from datetime import datetime

from bson import ObjectId
from bson.errors import InvalidId

from fastapi import APIRouter, HTTPException, status
from pydantic import BaseModel, Field

from database.mongodb import db
from services.embedding_service import create_embedding

router = APIRouter()


class QACreate(BaseModel):

    question: str = Field(
        min_length=3,
        max_length=500
    )

    answer: str = Field(
        min_length=3,
        max_length=5000
    )


@router.post(
    "/qa",
    status_code=status.HTTP_201_CREATED
)
def create_qa(
    qa: QACreate
):

    try:

        existing = db.qa_pairs.find_one(
            {
                "question":
                qa.question
            }
        )

        if existing:

            raise HTTPException(
                status_code=400,
                detail=
                "Question already exists"
            )

        qa_data = {
            "question":
            qa.question,

            "answer":
            qa.answer,

            "question_embedding":
            create_embedding(qa.question),

            "created_at":
            datetime.utcnow(),

            "updated_at":
            datetime.utcnow()
        }

        result = db.qa_pairs.insert_one(
            qa_data
        )

        return {
            "message":
            "QA created successfully",

            "qa_id":
            str(result.inserted_id)
        }

    except HTTPException:
        raise

    except Exception as e:

        print(
            "CREATE QA ERROR:",
            e
        )

        raise HTTPException(
            status_code=500,
            detail=
            "Internal server error"
        )


@router.get("/qa")
def get_all_qa():

    try:

        qa_list = list(
            db.qa_pairs.find({})
        )

        for item in qa_list:

            item["_id"] = str(
                item["_id"]
            )

        return qa_list

    except Exception as e:

        print(
            "GET QA ERROR:",
            e
        )

        raise HTTPException(
            status_code=500,
            detail=
            "Internal server error"
        )


@router.get("/qa/{qa_id}")
def get_qa(
    qa_id: str
):

    try:

        qa = db.qa_pairs.find_one(
            {
                "_id":
                ObjectId(qa_id)
            }
        )

        if not qa:

            raise HTTPException(
                status_code=404,
                detail=
                "QA not found"
            )

        qa["_id"] = str(
            qa["_id"]
        )

        return qa

    except InvalidId:

        raise HTTPException(
            status_code=400,
            detail=
            "Invalid QA ID"
        )

    except HTTPException:
        raise

    except Exception as e:

        print(
            "GET QA ERROR:",
            e
        )

        raise HTTPException(
            status_code=500,
            detail=
            "Internal server error"
        )


@router.put("/qa/{qa_id}")
def update_qa(
    qa_id: str,
    qa: QACreate
):

    try:

        result = db.qa_pairs.update_one(
            {
                "_id":
                ObjectId(qa_id)
            },
            {
                "$set": {
                    "question":
                    qa.question,

                    "answer":
                    qa.answer,

                    "question_embedding":
                    create_embedding(qa.question),

                    "updated_at":
                    datetime.utcnow()
                }
            }
        )

        if result.matched_count == 0:

            raise HTTPException(
                status_code=404,
                detail=
                "QA not found"
            )

        return {
            "message":
            "QA updated successfully"
        }

    except InvalidId:

        raise HTTPException(
            status_code=400,
            detail=
            "Invalid QA ID"
        )

    except HTTPException:
        raise

    except Exception as e:

        print(
            "UPDATE QA ERROR:",
            e
        )

        raise HTTPException(
            status_code=500,
            detail=
            "Internal server error"
        )


@router.delete("/qa/{qa_id}")
def delete_qa(
    qa_id: str
):

    try:

        result = db.qa_pairs.delete_one(
            {
                "_id":
                ObjectId(qa_id)
            }
        )

        if result.deleted_count == 0:

            raise HTTPException(
                status_code=404,
                detail=
                "QA not found"
            )

        return {
            "message":
            "QA deleted successfully"
        }

    except InvalidId:

        raise HTTPException(
            status_code=400,
            detail=
            "Invalid QA ID"
        )

    except HTTPException:
        raise

    except Exception as e:

        print(
            "DELETE QA ERROR:",
            e
        )

        raise HTTPException(
            status_code=500,
            detail=
            "Internal server error"
        )