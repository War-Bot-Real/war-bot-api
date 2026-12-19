from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel

from api.database import gameData, supabase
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
    
    if not user.discord_id:
        raise HTTPException(status_code=400, detail="Discord ID is required")

    player_res = supabase.table("players").select("id").eq("discord_id", user.discord_id).execute()

    if player_res.data:
        ruler = player_res.data[0]["id"]
    else:
        player_res = supabase.table("players").insert({
            "discord_id": user.discord_id
        }).execute()

        if not player_res.data:
            raise HTTPException(status_code=500, detail="Failed to create player")

        ruler = player_res.data[0]["id"]
    
    try:
        return registerNation(gameData, nation, ruler, data.channel)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    
@router.post("/reset")
def reset(user=Depends(checkAdmin)):
    try:
        return resetGame(gameData)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))