import os
from typing import Literal

from fastapi import HTTPException, Depends, Header
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from dotenv import load_dotenv

from api.database import supabase
from api.models import Nation, User

load_dotenv()

BOT_TOKEN = os.environ["BOT_TOKEN"]
security = HTTPBearer()

def get_current_user(credentials: HTTPAuthorizationCredentials = Depends(security), discord_id: str | None = Header(None)) -> User:
    token = credentials.credentials
    if token == BOT_TOKEN:
        if discord_id is None:
            return User(source="bot")

        res = supabase.table("players").select("id, auth_user_id, discord_id, admin, username").eq("discord_id", discord_id).execute()
        if not res.data:
            return User(source="bot", discord_id=discord_id)
    else:
        try:
            user = supabase.auth.get_user(token)
        except Exception:
            raise HTTPException(status_code=401, detail="Invalid or expired authentication token")

        if not user or not user.user:
            raise HTTPException(status_code=401, detail="Invalid authentication")

        res = supabase.table("players").select("id, auth_user_id, discord_id, admin, username").eq("auth_user_id", user.user.id).execute()

        if not res.data:
            raise HTTPException(status_code=404, detail="Player not found")

    player = res.data[0]
    nation_res = supabase.table("nations").select("*").eq("ruler", player["id"]).execute()
    nation = Nation(nation_res.data[0]) if nation_res.data else None
    source: Literal["bot", "website"] = "bot" if token == BOT_TOKEN else "website"

    return User(
        id=player["id"],
        auth_user_id=player["auth_user_id"],
        discord_id=player["discord_id"],
        admin=player["admin"],
        username=player["username"],
        nation=nation,
        source=source,
    )

def checkAdmin(user: User = Depends(get_current_user)) -> User:
    if not user.admin:
        raise HTTPException(status_code=403, detail="Admin access required")
    return user