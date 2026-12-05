from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel

from api.auth import get_current_user
from api.database import gameData
from api.controllers.game import checkNation
from api.game_logic.treaties import draftTreaty, updateTreaty, ratifyTreaty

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

class TreatyDraftRequest(BaseModel):
    name: str | None = None
    war_id: str
    partial: bool = False
    baseline: str

@router.post("/draft")
def create_draft(data: TreatyDraftRequest, user=Depends(get_current_user)):
    nation = checkNation(user)
    try:
        result = draftTreaty(gameData, nation, data.name, data.war_id, data.partial, data.baseline)
        return {"success": True, "result": result}
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))

class TreatyUpdateRequest(BaseModel):
    borders: dict[str, list[str]] | None = None
    reparations: dict[str, int] | None = None
    truce: int | None = None

@router.patch("/treaties/{name}")
def update_treaty(name: str, data: TreatyUpdateRequest, user=Depends(get_current_user)):
    nation = checkNation(user)
    try:
        result = updateTreaty(gameData, nation, name, data.model_dump(exclude_unset=True))
        return {"success": True, "result": result}
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
  
@router.post("/ratify/{name}")
def ratify_treaty(name: str, user=Depends(get_current_user)):
    nation = checkNation(user)
    try:
        result = ratifyTreaty(gameData, nation, name)
        return {"success": True, "result": result}
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))