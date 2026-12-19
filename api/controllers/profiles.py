from fastapi import APIRouter, HTTPException, Depends
from pydantic import BaseModel
import secrets
import string
from datetime import datetime, timedelta, timezone

from api.controllers.game import get_current_user
from api.database import supabase
from api.models import User

router = APIRouter(tags=["profiles"])

def generateDiscordLinkCode():
    alphabet = string.ascii_uppercase + string.digits
    return "".join(secrets.choice(alphabet) for _ in range(8))
    
@router.post("/discord/link/generate")
def startDiscordLink(user: User = Depends(get_current_user)):
    
    player_id = user.id
    supabase.table("discord_link_codes").delete().eq("player_id", player_id).execute()
    
    code = generateDiscordLinkCode()
    expires_at = datetime.now(timezone.utc) + timedelta(minutes=10)
    supabase .table("discord_link_codes").insert({
      "code": code,
      "player_id": player_id,
      "expires_at": expires_at.isoformat()
    }).execute()

    return {
        "code": code,
        "expires_at": expires_at.isoformat()
    }
    
class DiscordLinkRequest(BaseModel):
    code: str
    discord_id: str    
    
@router.post("/discord/link/confirm")
def confirmDiscordLink(request: DiscordLinkRequest, user: User = Depends(get_current_user)):
    if user.source != "bot":
        raise HTTPException(status_code=403, detail="This endpoint can only be used by the Discord bot")

    res = supabase.table("discord_link_codes").select("code, player_id, expires_at").eq("code", request.code.upper()).execute()
    if not res.data:
        raise HTTPException(status_code=400, detail="Invalid linking code")

    link = res.data[0]
    
    expires_at = datetime.fromisoformat(link["expires_at"].replace("Z", "+00:00"))
    if datetime.now(timezone.utc) >= expires_at:
        supabase.table("discord_link_codes").delete().eq("code", request.code.upper()).execute()
        raise HTTPException(status_code=400, detail="Linking code has expired")

    player_res = supabase.table("players").select("id, discord_id").eq("id", link["player_id"]).execute()
    if not player_res.data:
        raise HTTPException(status_code=404, detail="Player not found")

    player = player_res.data[0]
    if player["discord_id"] is not None:
        supabase.table("discord_link_codes").delete().eq("code", request.code.upper()).execute()
        raise HTTPException(status_code=400, detail="A Discord account is already linked to this player")

    existing_res = supabase.table("players").select("id").eq("discord_id", request.discord_id).execute()
    if existing_res.data:
        raise HTTPException(status_code=400, detail="This Discord account is already linked to a player")

    supabase.table("players").update({"discord_id": request.discord_id}).eq("id", link["player_id"]).execute()
    supabase.table("discord_link_codes").delete().eq("code", request.code.upper()).execute()

    return {
        "success": True,
        "message": "Discord account linked successfully"
    }

@router.patch("/username/{username}")
def setUsername(username: str, user: User = Depends(get_current_user)):
    username = username.strip()
    if not username:
        raise HTTPException(status_code=400, detail="Username cannot be empty")

    supabase.table("players").update({"username": username}).eq("id", user.id).execute()
    return {"success": True, "username": username}