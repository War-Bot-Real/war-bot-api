from fastapi import APIRouter, Depends, HTTPException

from api.database import gameData
from api.auth import get_current_user

router = APIRouter(tags=["treaties"])

@router.get("/treaties")
def get_treaties():
    return {"success": True, "result": gameData.getAllTreaties()}


@router.get("/treaties/{name}")
def get_treaty(name: str):
    try:
        return {"success": True, "result": gameData.getTreaty(name)}
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))