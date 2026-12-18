from fastapi import APIRouter, HTTPException, Depends
from pydantic import BaseModel
import secrets
import string
from datetime import datetime, timedelta, timezone
from typing import Optional, Literal

from api.auth import get_current_user
from api.database import gameData, supabase
from api.models import Nation, Territory
from api.game_logic.income import collectIncome, calcRevByTerr, collectResources, getResourceFlow
from api.game_logic.shop import buyItem
from api.game_logic.military.management import deployUnit, getForces, mergeUnits, splitUnit, disbandUnit
from api.game_logic.diplomacy import allyNation, declareWar, napNation, trustNation, makeEnemy
from api.game_logic.admin import registerNation
from api.game_logic.top import top
from api.game_logic.give import giveMoney, cedeTerritory
from api.game_logic.military.attack import attack as executeAttack
from api.game_logic.military.movement import executeMove, executeHaul
from api.game_logic.military.loading import executeLoad, executeUnload
from api.game_logic.buildings import executeBuild, executeBulldoze, executeBulldozeTrack, getRailPrices, executePave, approvePave

router = APIRouter()

@router.get("/me")
def getMe(user = Depends(get_current_user)):
    return user

@router.get("/")
def root():
    return {"status": "War Bot API running"}

@router.get("/territories")
def getAllTerr():
    # All aspects of a territory are public information
    res = supabase.table("territories").select("*").execute()
    return res.data

@router.get("/territory/{name}")
def getTerr(name: str):
    # All aspects of a territory are public information
    res = supabase.table("territories").select("*").ilike("name", name).execute()

    if not res.data:
        raise HTTPException(status_code=404, detail="Territory not found")

    return res.data[0]
  
nationPublicFields = ["name", "ideology", "flag", "demonym", "color", "capital", "diplomacy"]

@router.get("/nations")
def getNations():
  res = supabase.table("nations").select(", ".join(nationPublicFields)).execute()
          
  return res.data

@router.get("/nation/{nation}")
def getNation(nation: str, user = Depends(get_current_user)):
  if user["admin"]:
    res = supabase.table("nations").select("*").eq("name", nation).execute()
  elif user["nation"] == nation:
    res = supabase.table("nations").select("*").eq("name", nation).execute()
  elif user.get("source") == "bot":
    res = supabase.table("nations").select(", ".join(nationPublicFields + ["channel"])).eq("name", nation).execute()
  else:
    res = supabase.table("nations").select(", ".join(nationPublicFields)).eq("name", nation).execute()
  
  return res.data[0]

@router.get("/territories/{nation}")
def getNationTerr(nation: str):
    nations = [i["name"].lower() for i in getNations()]
    if nation.lower() not in nations:
        raise HTTPException(status_code=404, detail="Nation does not exist")
      
    # All aspects of a territory are public information
    res = supabase.table("territories").select("*").ilike("nation", nation).execute()
    return res.data
  
@router.get("/borders/terr/{name}")
def getBordersTerr(name: str):
    res = supabase.table("territories").select("bordering").ilike("name", name).execute()

    if not res.data:
        raise HTTPException(status_code=404, detail="No territory found")
    
    data = []
    for i in res.data[0]['bordering']:
      nation = getTerr(i)['nation']
      data.append({"Name": i, "Nation": nation, "NationFlag": gameData.getNation(nation).flag})
    
    return data
      
@router.get("/borders/nation/{name}")
def getBordersNat(name: str):
  terrlist = getNationTerr(name)
  
  borders = []
  for i in terrlist:
    for t in getBordersTerr(i['name']):
      if t["Nation"].lower() != name.lower() and t["Name"] not in [b["Name"] for b in borders]:
        borders.append(t)
  
  return borders

@router.get("/distance/{from_territory}/{to_territory}")
def getDistance(from_territory: str, to_territory: str):
    from_res = (
        supabase
        .table("territories")
        .select("name, location")
        .ilike("name", from_territory)
        .execute()
    )

    if not from_res.data:
        raise HTTPException(status_code=404, detail="Starting territory not found")

    to_res = (
        supabase
        .table("territories")
        .select("name, location")
        .ilike("name", to_territory)
        .execute()
    )

    if not to_res.data:
        raise HTTPException(status_code=404, detail="Destination territory not found")

    loc1 = from_res.data[0]["location"]
    loc2 = to_res.data[0]["location"]

    x1, y1 = loc1[0]
    x2, y2 = loc2[0]

    distance = ((x2 - x1) ** 2 + (y2 - y1) ** 2) ** 0.5

    return {
        "from": from_res.data[0]["name"],
        "to": to_res.data[0]["name"],
        "distance": distance
    }

@router.get("/players")
def getPlayers():
    data = gameData.getDefaultGameData()
    show_ids = data["Settings"]["Admin"]["Anonymous Players"]["Value"]

    res = supabase.table("nations").select("name, flag, ideology, ruler").execute()

    players = []
    for nation in res.data:
        players.append({
            "Nation": nation["name"],
            "Flag": nation["flag"],
            "Ideology": nation["ideology"],
            "Ruler": nation["ruler"] if show_ids else None
        })

    return players

@router.get("/seas")
def getAllSeas():
    res = supabase.table("seas").select("*").execute()
    return res.data

@router.get("/sea/{name}")
def getSea(name: str):
    res = (
        supabase
        .table("seas")
        .select("*")
        .ilike("name", name)
        .execute()
    )

    if not res.data:
        raise HTTPException(status_code=404, detail="Sea not found")

    return res.data[0]

@router.get("/borders/sea/{name}")
def getBordersSea(name: str):
    res = (
        supabase
        .table("seas")
        .select("bordering")
        .ilike("name", name)
        .execute()
    )

    if not res.data:
        raise HTTPException(status_code=404, detail="Sea not found")

    return res.data[0]

@router.get("/maps")
def getAllMaps():
    res = supabase.table("maps").select("*").execute()
    return res.data
  
@router.get("/map/{map}/image")
def getMapImage(map: str):
    try:
        res = supabase.storage.from_("maps").create_signed_url(f"{map}/map.png", expires_in=60)
          
        return {"url": res}
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))
  
@router.get("/map/{map}/seaimage")
def getMapSeaImage(map: str):
    try:
        res = supabase.storage.from_("maps").create_signed_url(f"{map}/seas.png", expires_in=60)
          
        return {"url": res}
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))

@router.get("/map/{map}/data")
def getMapData(map: str):
    try:
        return gameData.getMapData(map)
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))

@router.get("/shop")
def shop():
    return gameData.getShop()

@router.get("/market")
def getMarket():
    res = supabase.table("market").select("*").execute()
    return res.data

def checkNation(user) -> Nation:
  if user["nation"] is None:
    raise HTTPException(status_code=403, detail="User is not a nation.")
  return gameData.getNation(user["nation"])

@router.patch("/settax/{rate}")
def settax(rate: int, user = Depends(get_current_user)):
  checkNation(user)
  
  if rate < 0:
    raise HTTPException(status_code=400, detail="Tax rate cannot be below 0!")
  
  if rate > 100:
    raise HTTPException(status_code=400, detail="Tax rate cannot be above 100!")
  
  res = supabase.table("nations").update({"tax_rate": rate}).eq("name", user["nation"]).execute()
  return res.data[0]

@router.get("/bal")
def balance(user = Depends(get_current_user)):
  checkNation(user)
  
  res = supabase.table("nations").select("balance, stability, political_power").eq("name", user["nation"]).execute()
  return res.data[0]

@router.get("/inv")
def inventory(user = Depends(get_current_user)):
  checkNation(user)
  
  res = supabase.table("nations").select("inventory").eq("name", user["nation"]).execute()
  return res.data[0]

@router.get("/income")
def income(user = Depends(get_current_user)):
    checkNation(user)

    res = supabase.table("nations").select("*").eq("ruler", user["id"]).execute()

    if not res.data:
        raise HTTPException(status_code=404, detail="User Nation not found")

    nation = Nation(res.data[0])
    income = calcRevByTerr(gameData, nation)

    return {
        "success": True,
        "Nation": nation.name,
        "Income": income
    }

class BuyRequest(BaseModel):
    item: str
    quantity: int
    
@router.post("/buy")
def buy(request: BuyRequest, user=Depends(get_current_user)):
    checkNation(user)

    try:
        nation = gameData.getNation(user["nation"])
        result = buyItem(nation, gameData, request.item, request.quantity)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))

    return {
        "success": True,
        "result": result
    }
    
class DeployRequest(BaseModel):
    unit: str
    quantity: int
    territory: str    
    
@router.post("/deploy")
def deploy(request: DeployRequest, user=Depends(get_current_user)):
    checkNation(user)
    nation = gameData.getNation(user["nation"])

    territory = supabase.table("territories").select("*").eq("name", request.territory).execute()

    if not territory.data:
        raise HTTPException(status_code=404, detail="Territory not found")

    try:
        result = deployUnit(gameData, nation, Territory(territory.data[0]), request.unit, request.quantity)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))

    return {
        "success": True,
        "result": result
    }

@router.post("/ally/{nation}")
def ally(nation: str, user=Depends(get_current_user)):
    myNation = checkNation(user)

    try:
        otherNation = gameData.getNation(nation)
        result = allyNation(gameData, myNation, otherNation)

        return {
            "success": True,
            "result": result
        }

    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
      
@router.post("/nap/{nation}")
def nap(nation: str, user=Depends(get_current_user)):
    myNation = checkNation(user)

    try:
        otherNation = gameData.getNation(nation)
        result = napNation(gameData, myNation, otherNation)

        return {
            "success": True,
            "result": result
        }

    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
      
@router.post("/trust/{nation}")
def trust(nation: str, user=Depends(get_current_user)):
    myNation = checkNation(user)

    try:
        otherNation = gameData.getNation(nation)
        result = trustNation(gameData, myNation, otherNation)

        return {
            "success": True,
            "result": result
        }

    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
       
@router.post("/enemy/{nation}")
def enemy(nation: str, user=Depends(get_current_user)):
    myNation = checkNation(user)

    try:
        otherNation = gameData.getNation(nation)
        result = makeEnemy(gameData, myNation, otherNation)

        return {
            "success": True,
            "result": result
        }

    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
      
def generateDiscordLinkCode():
    alphabet = string.ascii_uppercase + string.digits
    return "".join(secrets.choice(alphabet) for _ in range(8))
    
@router.post("/discord/link/generate")
def startDiscordLink(user=Depends(get_current_user)):
    
    player_id = user["id"]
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
def confirmDiscordLink(request: DiscordLinkRequest, user=Depends(get_current_user)):
    if user.get("source") != "bot":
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

class RegisterRequest(BaseModel):
    nation: str
    ruler: int
    channel: int

@router.post("/register")
def register(data: RegisterRequest, user = Depends(get_current_user)):
    if not user["admin"]:
        raise HTTPException(status_code=403, detail="Admin only")

    nation = gameData.getNation(data.nation)
    result = registerNation(gameData, nation, data.ruler, data.channel)

    return result

@router.get("/gametime")
def getGameTime():
  return gameData.gameTime()

class DeclareWarRequest(BaseModel):
    nation: str
  
@router.post("/declarewar")
def declareWarEndpoint(request: DeclareWarRequest, user=Depends(get_current_user)):
    checkNation(user)

    try:
        nation = gameData.getNation(user["nation"])
        target = gameData.getNation(request.nation)
        result = declareWar(gameData, nation, target)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))

    return {
        "success": True,
        "result": result
    }

@router.get("/messages")
def getMessages(user=Depends(get_current_user)):
  toAll = supabase.table("messages").select("*").eq("recipient", None).execute()
  
  if user["nation"] is None:
    return toAll.data
  
  recieved = supabase.table("messages").select("*").eq("recipient", user["nation"]).execute()
  sent = supabase.table("messages").select("*").eq("sender", user["nation"]).execute()
  news = supabase.table("messages").select("*").eq("type", "news").execute()
  
  return {
    "success": True,
    "result": toAll.data + recieved.data + sent.data + news.data
  }

@router.get("/last/read")
def getMessages(user=Depends(get_current_user)):
    nation = checkNation(user)

    if "read" not in nation.last:
        nation.last["read"] = {}

    for i in ["notifications", "messages", "news"]:
        if i not in nation.last["read"]:
            nation.last["read"][i] = 0

    gameData.updateNation(nation.name, {"last": nation.last})

    return nation.last["read"]

@router.post("/read/{category}")
def readMessage(category: str, user=Depends(get_current_user)):
    nation = checkNation(user)
    category = category.lower()
    
    if category not in ["notifications", "messages", "news"]:
        raise HTTPException(status_code=400, detail="Invalid Category. Valid categories are notifications, messages, and news.")

    if "read" not in nation.last:
        nation.last["read"] = {}

    nation.last["read"][category] = datetime.now(timezone.utc).isoformat()

    gameData.updateNation(nation.name, {"last": nation.last})

    return nation.last

@router.get("/gametime")
def gameTime():
  return gameData.gameTime()

@router.get("/wars")
def currentWars():
    wars = gameData.getWars()
    response = []
    for i in wars:
      war = {}
      attacker = gameData.getNation(i.aggressors[0])
      defender = gameData.getNation(i.defenders[0])
      war["name"] = f"{attacker.demonym}-{defender.demonym} War"
      war["aggressors"] = i.aggressors
      war["defenders"] = i.defenders
      response.append(war)
    return response
      
@router.get("/top/{category}")
def rankNations(category: str):
  try:
    return top(gameData, category.lower())
  except ValueError as e:
    raise HTTPException(status_code=400, detail=str(e))

class GiveRequest(BaseModel):
  nation: str
  money: int
  message: str = ""

@router.post("/give")
def give(request: GiveRequest, user=Depends(get_current_user)):
  nation = checkNation(user)
  try:
    response = giveMoney(gameData, nation, gameData.getNation(request.nation), request.money, request.message)  
  except ValueError as e:
    raise HTTPException(status_code=400, detail=str(e))
  
  response["success"] = True
  return response

@router.get("/forces")
def forces(domain: Optional[str] = None, theater: Optional[str] = None, user=Depends(get_current_user)):
    nation = checkNation(user)

    try:
        result = getForces(gameData, nation, domain, theater)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))

    return {
        "success": True,
        "result": result
    }  

class MergeRequest(BaseModel):
  units: list[str]

@router.post("/merge")
def merge(request: MergeRequest, user=Depends(get_current_user)):
  nation = checkNation(user)
  try:
    result = mergeUnits(gameData, nation, request.units)
  except ValueError as e:
    raise HTTPException(status_code=400, detail=str(e))
  
  return {
      "success": True,
      "result": result
  }

class SplitRequest(BaseModel):
  unit: str
  parts: int = 2

@router.post("/split")
def split(request: SplitRequest, user=Depends(get_current_user)):
  nation = checkNation(user)
  try:
    result = splitUnit(gameData, nation, request.unit, request.parts)
  except ValueError as e:
    raise HTTPException(status_code=400, detail=str(e))
  
  return {
      "success": True,
      "result": result
  }

@router.post("/disband/{unit}")
def disband(unit: str, user=Depends(get_current_user)):
  nation = checkNation(user)
  try:
    result = disbandUnit(gameData, nation, unit)
  except ValueError as e:
    raise HTTPException(status_code=400, detail=str(e))
  
  return {
      "success": True,
      "result": result
  }

class AttackRequest(BaseModel):
    units: list[str]
    target: str

@router.post("/attack")
def attack(request: AttackRequest, user=Depends(get_current_user)):
    nation = checkNation(user)

    invalidUnits = []
    validUnits = []
    for i in request.units:
        unit = gameData.getUnit(i)
        if not unit:
            invalidUnits.append(i)
        else:
            validUnits.append(unit)
    if invalidUnits:
        raise HTTPException(status_code=404, detail=f"Invalid units: {', '.join(invalidUnits)}")

    try:
        potentialTerritory = gameData.getTerritory(request.target)
    except ValueError:
        potentialTerritory = None

    try:
        potentialSea = gameData.getSea(request.target)
    except ValueError:
        potentialSea = None

    if not potentialTerritory and not potentialSea:
        raise HTTPException(status_code=404, detail=f"{request.target} is not a valid territory or sea")

    if potentialTerritory and potentialSea:
        raise HTTPException(status_code=400, detail=f"Both a sea {potentialSea.name} and a territory {potentialTerritory.name} found. Please specify which one you want to attack.")

    try:
        result = executeAttack(gameData, nation, potentialTerritory or potentialSea, validUnits)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))

    return {
        "success": True,
        "result": result
    }

class MoveRequest(BaseModel):
    units: list[str]
    target: str

@router.post("/move")
def move(request: MoveRequest, user=Depends(get_current_user)):
    nation = checkNation(user)

    validUnits = []
    invalidUnits = []
    for unitName in request.units:
        unit = gameData.getUnit(unitName)
        if not unit:
            invalidUnits.append(unitName)
        else:
            validUnits.append(unit)

    if invalidUnits:
        raise HTTPException(status_code=404, detail=f"Invalid units: {', '.join(invalidUnits)}")

    try:
        result = executeMove(gameData, nation, validUnits, request.target)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))

    return result

class LoadRequest(BaseModel):
    carrier: str
    units: list[str]

@router.post("/load")
def load(request: LoadRequest, user=Depends(get_current_user)):
    nation = checkNation(user)

    carrier = gameData.getUnit(request.carrier)
    if not carrier:
        raise HTTPException(status_code=404, detail=f"Could not find transporter/aircraft carrier {request.carrier}")

    invalidUnits, validUnits = [], []
    for unitId in request.units:
        unit = gameData.getUnit(unitId)
        if not unit:
            invalidUnits.append(unitId)
        elif unit.nation != nation.name:
            invalidUnits.append(unitId)
        else:
            validUnits.append(unit)

    if invalidUnits:
        raise HTTPException(status_code=404, detail=f"Invalid units: {', '.join(invalidUnits)}")

    if not validUnits:
        raise HTTPException(status_code=400, detail="Specify some divisions to load onto the carrier.")

    if len({unit.name for unit in validUnits}) != len(validUnits):
        raise HTTPException(status_code=400, detail="Duplicate units were specified.")

    try:
        result = executeLoad(gameData, nation, carrier, validUnits)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))

    return {"success": True, "result": result}

@router.post("/collect")
def collect(user=Depends(get_current_user)):
    nation = checkNation(user)

    try:
        result = collectIncome(gameData, nation)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))

    return {"success": True, "result": result}


@router.get("/resflow")
def resflow(user=Depends(get_current_user)):
    nation = checkNation(user)

    ideal = getResourceFlow(gameData, nation)
    actual = collectResources(gameData, nation)

    return {
        "ideal": {resource: round(amount, 2) for resource, amount in ideal.items()},
        "actual": {resource: round(amount, 2) for resource, amount in actual.items()}
    }

class HaulRequest(BaseModel):
    unit: str
    destination: str

@router.post("/haul")
def haul(request: HaulRequest, user=Depends(get_current_user)):
    nation = checkNation(user)
    try:
        unit = gameData.getUnit(request.unit)
        destination = gameData.getTerritory(request.destination)
        result = executeHaul(gameData, nation, unit, destination)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    return {"success": True, "result": result}

@router.post("/unload/{unit}")
def unload(unit: str, user=Depends(get_current_user)):
    nation = checkNation(user)
    try:
        carrier = gameData.getUnit(unit)
        result = executeUnload(gameData, nation, carrier)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    return {"success": True, "result": result}
  
@router.post("/build/{territory}/{building}")
def build(territory: str, building: str, user=Depends(get_current_user)):
    nation = checkNation(user)
    try:
        territory = gameData.getTerritory(territory)
        result = executeBuild(gameData, nation, territory, building)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    return {"success": True, "result": result}
  
@router.post("/bulldoze/building/{territory}/{building}")
def bulldoze(territory: str, building: str, user=Depends(get_current_user)):
    nation = checkNation(user)
    try:
        territory = gameData.getTerritory(territory)
        result = executeBulldoze(gameData, nation, territory, building)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    return {"success": True, "result": result}


@router.post("/bulldoze/track/{territory1}/{territory2}")
def bulldozeTrack(territory1: str, territory2: str, user=Depends(get_current_user)):
    nation = checkNation(user)
    try:
        terr1 = gameData.getTerritory(territory1)
        terr2 = gameData.getTerritory(territory2)
        result = executeBulldozeTrack(gameData, nation, terr1, terr2)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    return {"success": True, "result": result}

class PaveContribution(BaseModel):
    type: Literal["percent", "dollar"]
    value: int

@router.get("/pave/{territory}/prices")
def pavePrices(territory: str, user=Depends(get_current_user)):
    nation = checkNation(user)
    try:
        territory = gameData.getTerritory(territory)
        if territory.nation != nation.name:
            raise ValueError("You do not own this territory")
        return {"prices": getRailPrices(gameData, nation, territory)}
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))

@router.post("/pave/{territory1}/{territory2}")
def pave(territory1: str, territory2: str, contribution: PaveContribution, user=Depends(get_current_user)):
    nation = checkNation(user)
    try:
        terr1 = gameData.getTerritory(territory1)
        terr2 = gameData.getTerritory(territory2)
        result = executePave(gameData, nation, terr1, terr2, contribution.type, contribution.value)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    return {"success": True, "result": result}

@router.post("/approve/rail/{interactionId}")
def approveRailById(interactionId: str, user=Depends(get_current_user)):
    nation = checkNation(user)
    try:
        result = approvePave(gameData, nation, interactionId)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    return {"success": True, "result": result}

@router.post("/approve/rail/{territory1}/{territory2}")
def approveRailByTerritories(territory1: str, territory2: str, user=Depends(get_current_user)):
    nation = checkNation(user)
    try:
        terr1 = gameData.getTerritory(territory1)
        terr2 = gameData.getTerritory(territory2)

        if terr2.name not in terr1.bordering:
            raise ValueError("Territories do not border each other")

        requests = [
            interaction for interaction in gameData.getInteractions("rail")
            if set(interaction.get("details", {}).get("territories", [])) == {terr1.name, terr2.name}
        ]

        if not requests:
            raise ValueError(f"No rail requests exist between {terr1.name} and {terr2.name}")

        if len(requests) > 1:
            return {
                "success": True,
                "result": {
                    "status": "multiple_requests",
                    "requests": [
                        {
                            "id": request["id"],
                            "proposer": request["from"],
                            "payments": request["details"]["payments"]
                        }
                        for request in requests
                    ]
                }
            }

        result = approvePave(gameData, nation, requests[0]["id"])
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))

    return {"success": True, "result": result}

@router.patch("/username/{username}")
def setUsername(username: str, user=Depends(get_current_user)):
    username = username.strip()
    if not username:
        raise HTTPException(status_code=400, detail="Username cannot be empty")

    supabase.table("players").update({"username": username}).eq("id", user["id"]).execute()
    return {"success": True, "username": username}

@router.get("/unitdata")
def getUnitData():
    return gameData.getDefaultGameData()["Units"]

@router.post("/cede/{territory}/{recipientNation}")
def cedeEndpoint(territory: str, recipientNation: str, user=Depends(get_current_user)):
    nation = checkNation(user)
    try:
        result = cedeTerritory(gameData, nation, territory, recipientNation)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    return {"success": True, "result": result}