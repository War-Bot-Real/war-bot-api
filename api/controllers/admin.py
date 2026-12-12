from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel

from api.database import gameData
from api.auth import checkAdmin
from api.game_logic.admin import registerNation, resetGame

router = APIRouter(tags=["admin"])

class RegisterRequest(BaseModel):
    nation: str
    ruler: int
    channel: int

@router.post("/register")
def register(data: RegisterRequest, user=Depends(checkAdmin)):
    nation = gameData.getNation(data.nation)
    return registerNation(gameData, nation, data.ruler, data.channel)
    
@router.post("/reset")
def reset(user=Depends(checkAdmin)):
    try:
        return resetGame(gameData)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))