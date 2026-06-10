from datetime import datetime

from fastapi import APIRouter, HTTPException, status, Depends
from pydantic import BaseModel, Field

from database.mongodb import db
from dependencies.auth import get_current_user

router = APIRouter()


class AgentCreate(BaseModel):

    name: str = Field(min_length=3, max_length=50)
    description: str = Field(min_length=10, max_length=500)
    instructions: str = Field(min_length=10, max_length=2000)
    weather_enabled: bool = True


@router.post("/agent", status_code=status.HTTP_201_CREATED)
def create_agent(
    agent: AgentCreate,
    current_user=Depends(get_current_user)
):

    try:

        existing_agent = db.agents.find_one({
            "user_id": str(current_user["_id"])
        })

        if existing_agent:
            raise HTTPException(
                status_code=409,
                detail="Agent already exists"
            )

        agent_data = {
            "user_id": str(current_user["_id"]),
            "name": agent.name,
            "description": agent.description,
            "instructions": agent.instructions,
            "weather_enabled": agent.weather_enabled,
            "created_at": datetime.utcnow(),
            "updated_at": datetime.utcnow()
        }

        result = db.agents.insert_one(agent_data)

        return {
            "message": "Agent created successfully",
            "agent_id": str(result.inserted_id)
        }

    except HTTPException:
        raise

    except Exception as e:
        print("CREATE AGENT ERROR:", e)
        raise HTTPException(status_code=500, detail="Internal server error")


@router.get("/agent")
def get_agent(
    current_user=Depends(get_current_user)
):

    try:

        agent = db.agents.find_one({
            "user_id": str(current_user["_id"])
        })

        if not agent:
            raise HTTPException(status_code=404, detail="No agent found")

        agent["_id"] = str(agent["_id"])

        return agent

    except HTTPException:
        raise

    except Exception as e:
        print("GET AGENT ERROR:", e)
        raise HTTPException(status_code=500, detail="Internal server error")


@router.put("/agent")
def update_agent(
    agent: AgentCreate,
    current_user=Depends(get_current_user)
):

    try:

        existing_agent = db.agents.find_one({
            "user_id": str(current_user["_id"])
        })

        if not existing_agent:
            raise HTTPException(status_code=404, detail="No agent found")

        db.agents.update_one(
            {"user_id": str(current_user["_id"])},
            {
                "$set": {
                    "name": agent.name,
                    "description": agent.description,
                    "instructions": agent.instructions,
                    "weather_enabled": agent.weather_enabled,
                    "updated_at": datetime.utcnow()
                }
            }
        )

        return {"message": "Agent updated successfully"}

    except HTTPException:
        raise

    except Exception as e:
        print("UPDATE AGENT ERROR:", e)
        raise HTTPException(status_code=500, detail="Internal server error")


@router.delete("/agent")
def delete_agent(
    current_user=Depends(get_current_user)
):

    try:

        existing_agent = db.agents.find_one({
            "user_id": str(current_user["_id"])
        })

        if not existing_agent:
            raise HTTPException(status_code=404, detail="No agent found")

        db.agents.delete_one({"user_id": str(current_user["_id"])})

        return {"message": "Agent deleted successfully"}

    except HTTPException:
        raise

    except Exception as e:
        print("DELETE AGENT ERROR:", e)
        raise HTTPException(status_code=500, detail="Internal server error")