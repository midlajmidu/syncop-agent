from fastapi import (
    Depends,
    HTTPException
)

from fastapi.security import (
    HTTPBearer,
    HTTPAuthorizationCredentials
)

from bson import ObjectId

from database.mongodb import db

from services.auth_service import (
    decode_access_token
)

security = HTTPBearer()


def get_current_user(
    credentials:
    HTTPAuthorizationCredentials
    = Depends(security)
):

    try:

        token = (
            credentials.credentials
        )

        payload = (
            decode_access_token(
                token
            )
        )

        user_id = (
            payload["sub"]
        )

        user = db.users.find_one(
            {
                "_id":
                ObjectId(user_id)
            }
        )

        if not user:

            raise HTTPException(
                status_code=401,
                detail=
                "Invalid user"
            )

        return user

    except Exception:

        raise HTTPException(
            status_code=401,
            detail=
            "Invalid token"
        )