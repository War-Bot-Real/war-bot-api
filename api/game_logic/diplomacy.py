from api.models import Nation
from api.database import GameData
from api.game_logic.messages.diplomacy import allianceNews, napNews, allianceAccept, allianceRequest, napAccept, napRequest, trustedMessage, enemyMessage, callInMessage

wpDefaultTruce = 7200

class DiplomacyType:
  def __init__(self, diplomacyKey: str, singular: str, brokenPenalty: int):
    self.diplomacyKey = diplomacyKey
    self.singular = singular
    self.brokenPenalty = brokenPenalty

diplomacyTypes = {
  "ally": DiplomacyType("Allies", "an alliance", 21600),
  "nap": DiplomacyType("Non-Aggression Pacts", "a non-aggression pact", 21600),
  "trusted": DiplomacyType("Trusted", "trusted", 36000)
}

def allyNation(gameData, nation, otherNation):
    if nation.name == otherNation.name:
        raise ValueError("You can't ally with yourself")

    if otherNation.name in nation.diplomacy["Allies"]:
        raise ValueError(f"You are already allied with {otherNation.name}")

    accepted = requestDiplomaticAgreement(gameData, nation, otherNation, "ally")

    if accepted:
        gameData.createMessage(None, otherNation.name, "ally", allianceAccept(nation))
        gameData.createMessage(None, None, "news", allianceNews(nation, otherNation))
    else:
        gameData.createMessage(None, otherNation.name, "ally", allianceRequest(nation))

    return {
        "accepted": accepted,
        "nation": otherNation.name
    }

def napNation(gameData, nation, otherNation):
    if nation.name == otherNation.name:
        raise ValueError("You can't establish a NAP with yourself")

    if gameData.atWar(nation.name, otherNation.name):
        raise ValueError(f"You are currently at war with {otherNation.name}")

    if otherNation.name in nation.diplomacy["Non-Aggression Pacts"]:
        raise ValueError(f"You already have a non-aggression pact with {otherNation.name}")

    accepted = requestDiplomaticAgreement(gameData, nation, otherNation, "nap", "Non-Aggression Pacts")

    if accepted:
        gameData.createMessage(None, otherNation.name, "nap", napAccept(nation))
        gameData.createMessage(None, None, "news", napNews(nation, otherNation))
    else:
        gameData.createMessage(None, otherNation.name, "nap", napRequest(nation))

    return {
        "accepted": accepted,
        "nation": otherNation.name
    }

def requestDiplomaticAgreement(gameData: GameData, nation: Nation, otherNation: Nation, interactionType: str):
    diplomacyType = diplomacyTypes[interactionType]
    existing = gameData.getInteraction(nation.name, otherNation.name, interactionType)

    if existing is not None:
        raise ValueError(f"You have already requested {diplomacyType.singular} with {otherNation.name}")

    incoming = gameData.getInteraction(otherNation.name, nation.name, interactionType)

    if incoming is not None:
        gameData.deleteInteraction(incoming["id"])

        nationDiplomacy = nation.diplomacy.copy()
        otherDiplomacy = otherNation.diplomacy.copy()

        nationDiplomacy[diplomacyType.diplomacyKey] = [*nationDiplomacy[diplomacyType.diplomacyKey], otherNation.name]
        otherDiplomacy[diplomacyType.diplomacyKey] = [*otherDiplomacy[diplomacyType.diplomacyKey], nation.name]

        gameData.updateNation(nation.name, {"diplomacy": nationDiplomacy})
        gameData.updateNation(otherNation.name, {"diplomacy": otherDiplomacy})

        return True

    gameData.createInteraction(nation.name, otherNation.name, interactionType)

    return False

def trustNation(gameData: GameData, nation: Nation, otherNation: Nation):
    if nation.name == otherNation.name:
        raise ValueError("You can't trust yourself")

    if gameData.atWar(nation.name, otherNation.name):
        raise ValueError(f"You are at war with {otherNation.name}")

    if otherNation.name in nation.diplomacy["Enemies"]:
        raise ValueError(f"{otherNation.name} is designated an enemy, so can't be trusted!")
      
    if otherNation.name in nation.diplomacy["Trusted"]:
        raise ValueError(f"{otherNation.name} is already trusted")

    diplomacy = nation.diplomacy.copy()
    diplomacy["Trusted"] = [*diplomacy["Trusted"], otherNation.name]

    gameData.updateNation(nation.name, {"diplomacy": diplomacy})

    gameData.createMessage(None, otherNation.name, "trusted", trustedMessage(nation))

    return {
        "nation": otherNation.name,
        "trusted": True
    }

def makeEnemy(gameData: GameData, nation: Nation, otherNation: Nation):
    if nation.name == otherNation.name:
        raise ValueError("You can't designate yourself as an enemy")

    if otherNation.name in nation.diplomacy["Trusted"]:
        raise ValueError(f"You trust {otherNation.name}, so cannot make them an enemy!")

    if otherNation.name in nation.diplomacy["Allies"]:
        raise ValueError(f"You are allied to {otherNation.name}, so cannot make them an enemy!")
      
    if otherNation.name in nation.diplomacy["Enemies"]:
        raise ValueError(f"You have already designated {otherNation.name} as an enemy")

    diplomacy = nation.diplomacy.copy()
    diplomacy["Enemies"] = [*diplomacy["Enemies"], otherNation.name]

    gameData.updateNation(nation.name, {"diplomacy": diplomacy})

    gameData.createMessage(None, otherNation.name, "enemy", enemyMessage(nation))

    return {
        "nation": otherNation.name,
        "enemy": True
    }

def declareWar(gameData, nation, target):
    if nation.name == target.name:
        raise ValueError("You can't declare war on yourself")

    if gameData.atWar(nation.name, target.name):
        raise ValueError("You're already at war with that nation")

    if target.name in nation.diplomacy["Allies"]:
        raise ValueError(f"You are currently allied to {target.name}")

    if target.name in nation.diplomacy["Trusted"]:
        raise ValueError("You cannot go to war with someone you trust")

    napBroken = False

    if target.name in nation.diplomacy["Non-Aggression Pacts"]:
        if nation.ideology != "Fascism":
            raise ValueError(f"You currently have a non-aggression pact with {target.name}")
        napBroken = True

    # TODO: Implement the actual political power cost.
    ppCost = 30

    if nation.political_power < ppCost:
        raise ValueError(f"You require {ppCost - nation.political_power} more political power to declare war on {target.name}")

    defenders = [target.name] + target.diplomacy["Allies"]

    treatyName = createWhitePeaceTreaty(gameData, nation, target)
    warDetails = {
        "aggressors": [nation.name],
        "defenders": defenders,
        "treaties": [treatyName],
        "name": f"{nation.demonym}-{target.demonym} War"
    }

    gameData.createInteraction(nation.name, target.name, "war", warDetails)

    nationDiplomacy = nation.diplomacy.copy()

    breakmsg = ""
    if napBroken:
        nationDiplomacy["Non-Aggression Pacts"].remove(target.name)

        targetDiplomacy = target.diplomacy.copy()
        targetDiplomacy["Non-Aggression Pacts"].remove(nation.name)

        gameData.updateNation(target.name, {
            "diplomacy": targetDiplomacy
        })
        breakmsg = ", breaking your non-aggression pact" if napBroken else ""

    gameData.createMessage(None, target.name, "war", f"Alert! {nation.name} has declared war on {target.name}{breakmsg}!")

    for allyName in target.diplomacy["Allies"]:
        gameData.createMessage(None, allyName, "war", f"You have been called into the {nation.demonym}-{target.demonym} War on the side of {target.name}!")

    gameData.createMessage(None, None, "news", f"{nation.name} has declared war on {target.name}!")
    
    gameData.updateNation(nation.name, {
        "political_power": nation.political_power - ppCost,
        "diplomacy": nationDiplomacy
    })

    return {
        "target": target.name,
        "cost": ppCost,
        "nap_broken": napBroken,
        "war": warDetails
    }

def createWhitePeaceTreaty(gameData: GameData, nation: Nation, target: Nation):
    treatyName = f"{nation.demonym}-{target.demonym} White Peace"

    treaty = {
        "name": treatyName,
        "author": "Auto-Generated",
        "draft": False,
        "truce": wpDefaultTruce,
        "reparations": {},
        "borders": {},
        "ratifiers": []
    }

    participants = [nation.name, target.name] + target.diplomacy["Allies"]

    for t in gameData.getAllTerr():
      if t.nation in participants:
        if t.nation in treaty["borders"]:
          treaty["borders"][t.nation].append(t.name)
        else:
          treaty["borders"][t.nation] = [t.name]
          
    if target.ruler is None:
        treaty["ratifiers"].append(target.name)

    gameData.createTreaty(treaty)
    
    return treatyName

def callInWar(gameData: GameData, niq: Nation, nation: Nation, warIdentifier: int | str):
    if nation.name == niq.name:
        raise ValueError("You cannot call yourself into a war")

    wars = gameData.getWars()

    if isinstance(warIdentifier, int):
        matches = [war for war in wars if war.id == warIdentifier]
    else:
        matches = [war for war in wars if war.name.lower() == warIdentifier.strip().lower()]

    if not matches:
        raise ValueError("That is not a valid war")

    if len(matches) > 1:
        raise ValueError("Multiple wars found. Be more specific.")

    war = matches[0]

    if niq.name in war.aggressors:
        side = "Aggressors"
        opposingSide = war.defenders
    elif niq.name in war.defenders:
        side = "Defenders"
        opposingSide = war.aggressors
    else:
        raise ValueError("You are not a part of this war")

    if nation.name in war.aggressors:
        if side == "Aggressors":
            raise ValueError(f"{nation.name} is already on your side")
        raise ValueError(f"{nation.name} is on the opposing side")

    if nation.name in war.defenders:
        if side == "Defenders":
            raise ValueError(f"{nation.name} is already on your side")
        raise ValueError(f"{nation.name} is on the opposing side")

    if nation.name not in niq.diplomacy["Allies"]:
        raise ValueError(f"You are not allied with {nation.name}")

    currentTime = gameData.gameTime()
    opposingNation = opposingSide[0]

    for interaction in gameData.getInteractions("truce"):
        if interaction["details"]["expires"] <= currentTime:
            continue

        if {interaction["from"], interaction["to"]} == {nation.name, opposingNation}:
            raise ValueError(f"{nation.name} is currently in a truce with {opposingNation}, so they cannot join just yet.")

    for interaction in gameData.getInteractions("Call In"):
        details = interaction["details"]

        if interaction["to"] == nation.name and details["war_id"] == war.id and details["side"] == side:
            raise ValueError(f"Someone on your side has already called {nation.name} into this war")

    gameData.createInteraction(
        niq.name,
        nation.name,
        "Call In",
        {
            "war_id": war.id,
            "side": side
        }
    )
    
    gameData.createMessage(None, nation.name, "Call In", callInMessage(niq, war.name))

    return {
        "nation": nation.name,
        "war_id": war.id,
        "war_name": war.details["name"],
        "side": side
    }