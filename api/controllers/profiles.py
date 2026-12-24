from fastapi import APIRouter, HTTPException, Depends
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
    
@router.post("/discord/link/confirm/{code}")
def confirmDiscordLink(code: str, user: User = Depends(get_current_user)):
    if user.source != "bot":
        raise HTTPException(status_code=403, detail="This endpoint can only be used by the Discord bot")

    code = code.upper()

    res = supabase.table("discord_link_codes").select("code, player_id, expires_at").eq("code", code).execute()
    if not res.data:
        raise HTTPException(status_code=400, detail="Invalid linking code")
    link = res.data[0]
    
    expires_at = datetime.fromisoformat(link["expires_at"].replace("Z", "+00:00"))
    if datetime.now(timezone.utc) >= expires_at:
        supabase.table("discord_link_codes").delete().eq("code", code).execute()
        raise HTTPException(status_code=400, detail="Linking code has expired")

    web_player_res = supabase.table("players").select(
        "id, auth_user_id, discord_id, username"
    ).eq("id", link["player_id"]).execute()

    if not web_player_res.data:
        raise HTTPException(status_code=404, detail="Player not found")

    web_player = web_player_res.data[0]

    if web_player["discord_id"] is not None:
        supabase.table("discord_link_codes").delete().eq("code", code).execute()
        raise HTTPException(status_code=400, detail="A Discord account is already linked to this player")

    if user.id is None:
        supabase.table("players").update({
            "discord_id": user.discord_id
        }).eq("id", web_player["id"]).execute()

    else:
        if user.auth_user_id is not None:
            raise HTTPException(status_code=400, detail="This Discord account is already linked to a web account")

        web_nation_res = supabase.table("nations").select("name").eq("ruler", web_player["id"]).execute()
        
        web_nation = web_nation_res.data[0]["name"] if web_nation_res.data else None
        discord_nation = user.nation.name if user.nation else None

        if web_nation and discord_nation and web_nation != discord_nation:
            raise HTTPException(
                status_code=400,
                detail="These accounts belong to different nations and cannot be merged"
            )

        if discord_nation and not web_nation:
            keep_id, delete_id = user.id, web_player["id"]
            keep_username, delete_username = user.username, web_player["username"]
        else:
            keep_id, delete_id = web_player["id"], user.id
            keep_username, delete_username = web_player["username"], user.username

        supabase.rpc("merge_players", {
            "p_keep_player_id": keep_id,
            "p_delete_player_id": delete_id
        }).execute()

        if keep_username is None and delete_username is not None:
            supabase.table("players").update({
                "username": delete_username
            }).eq("id", keep_id).execute()

    supabase.table("discord_link_codes").delete().eq("code", code).execute()

    return {
        "success": True,
        "message": "Discord account linked successfully"
    }

@router.patch("/discord/link/skip")
def skipLinkingAccount(user: User = Depends(get_current_user)):
    if user.source != "website" or user.id is None:
        raise HTTPException(status_code=401, detail="Website authentication required")
      
    supabase.table("players").update({"linking_skipped": True}).eq("id", user.id).execute()
    return { "success": True }


@router.patch("/username/{username}")
def setUsername(username: str, user: User = Depends(get_current_user)):
    username = username.strip()
    if not username:
        raise HTTPException(status_code=400, detail="Username cannot be empty")

    supabase.table("players").update({"username": username}).eq("id", user.id).execute()
    return {"success": True, "username": username}