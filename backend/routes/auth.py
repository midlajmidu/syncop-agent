from datetime import datetime

from fastapi import (
    APIRouter,
    HTTPException,
    Depends
)

from database.mongodb import db

from services.auth_service import (
    hash_password,
    verify_password,
    create_access_token
)
from models.auth import (
    RegisterRequest,
    LoginRequest
)

from dependencies.auth import (
    get_current_user
)
from dependencies.rate_limit import check_auth_rate_limit
from pydantic import BaseModel, EmailStr

router = APIRouter(
    prefix="/auth",
    tags=["Auth"]
)


class ProfileUpdateRequest(BaseModel):
    name: str
    email: str


@router.post(
    "/register",
    dependencies=[Depends(check_auth_rate_limit)]
)
def register(
    data: RegisterRequest
):

    existing_user = db.users.find_one({"email": data.email})

    if existing_user:
        raise HTTPException(
            status_code=400,
            detail="Email already exists"
        )

    user = {
        "name": data.name,
        "email": data.email,
        "password_hash": hash_password(data.password),
        "created_at": datetime.utcnow()
    }

    result = db.users.insert_one(user)

    return {"user_id": str(result.inserted_id)}


@router.post(
    "/login",
    dependencies=[Depends(check_auth_rate_limit)]
)
def login(
    data: LoginRequest
):
    user = db.users.find_one({"email": data.email})

    if not user:
        raise HTTPException(
            status_code=401,
            detail="Invalid credentials"
        )

    valid = verify_password(data.password, user["password_hash"])

    if not valid:
        raise HTTPException(
            status_code=401,
            detail="Invalid credentials"
        )

    token = create_access_token(str(user["_id"]))

    return {
        "access_token": token,
        "token_type": "bearer"
    }


@router.get("/me")
def get_me(
    current_user=Depends(get_current_user)
):

    return {
        "id": str(current_user["_id"]),
        "name": current_user["name"],
        "email": current_user["email"]
    }


@router.put("/profile")
def update_profile(
    data: ProfileUpdateRequest,
    current_user=Depends(get_current_user)
):
    """
    Update the authenticated user's name and email.
    Validates that the new email is not already taken by another account.
    Returns the updated user profile.
    """
    user_id = str(current_user["_id"])

    # Check email uniqueness — allow keeping the same email
    if data.email != current_user["email"]:
        conflict = db.users.find_one({"email": data.email})
        if conflict:
            raise HTTPException(
                status_code=400,
                detail="Email is already in use by another account"
            )

    db.users.update_one(
        {"_id": current_user["_id"]},
        {"$set": {
            "name": data.name.strip(),
            "email": data.email.strip().lower(),
            "updated_at": datetime.utcnow()
        }}
    )

    return {
        "id": user_id,
        "name": data.name.strip(),
        "email": data.email.strip().lower()
    }