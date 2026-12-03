from copy import deepcopy

from api.models import Treaty, War, Territory, Nation
from api.repositories.gameData import GameData
from api.game_logic.shared import findItem, romanize

def proposedOwner(gameData: GameData, treaty: Treaty, territory: Territory) -> Nation:
    for nation, territories in treaty.borders.items():
        if territory.name in territories:
            return gameData.getNation(nation)
    return gameData.getNation(territory.nation)

def draftTreaty(gameData: GameData, nation: Nation, name: str | None, warId: str, partial: bool, baseline: str):
    wars = [w for w in gameData.getWars() if str(w.id) == str(warId)]
    if not wars:
        raise ValueError("War not found")

    war = wars[0]
    participants = war.aggressors + war.defenders

    if nation.name not in participants:
        raise ValueError("Your nation is not involved in this war")

    if partial and nation.name not in war.aggressors[1:] + war.defenders[1:]:
        raise ValueError("Only secondary combatants can create partial treaties")

    if baseline not in ["prewar", "current"]:
        raise ValueError("Baseline must be 'prewar' or 'current'")

    if name is not None:
        name = name.strip()

    if name and name.lower() == "white peace":
        raise ValueError("You cannot name a treaty 'White Peace'")

    if name and name.lower() == "help":
        raise ValueError("Invalid treaty name")

    if name and len(name) < 3:
        name = None

    existingTreaties = gameData.getAllTreaties()

    if name and findItem(name, existingTreaties, "name"):
        raise ValueError("That name is too similar to an existing treaty name")

    if not name or name.lower() == "default":
        name = None
        territories = gameData.getNationTerr(nation.name)

        for territory in territories:
            if not any(territory.name in t.name for t in existingTreaties):
                name = f"Treaty of {territory.name}"
                break

        count = 2
        while name is None:
            for territory in territories:
                candidate = f"Treaty of {territory.name} ({romanize(count)})"
                if not any(candidate in t.name for t in existingTreaties):
                    name = f"Treaty of {territory.name} ({romanize(count)})"
                    break
            count += 1

    treaty = {
        "name": name,
        "author": nation.name,
        "draft": True,
        "truce": 0,
        "reparations": {},
        "borders": {},
        "ratifiers": []
    }

    wp = gameData.getTreaty(war.treaties[0])

    if baseline == "prewar":
        if partial:
            treaty["borders"][nation.name] = list(wp.borders[nation.name])

            for territory in gameData.getNationTerr(nation.name):
                owner = proposedOwner(gameData, wp, territory).name
                if owner != nation.name:
                    treaty["borders"].setdefault(owner, []).append(territory.name)
        else:
            treaty["borders"] = deepcopy(wp.borders)

    else:
        if partial:
            treaty["borders"][nation.name] = [
                t.name for t in gameData.getNationTerr(nation.name)
            ]
        else:
            for participant in participants:
                treaty["borders"][participant] = [
                    t.name for t in gameData.getNationTerr(participant)
                ]

    gameData.createTreaty(treaty)

    gameData.updateInteraction(war.id, {
        "details": {
            "aggressors": war.aggressors,
            "defenders": war.defenders,
            "treaties": war.treaties + [name]
        }
    })

    return treaty

def updateTreatyBorders(gameData: GameData, treaty: Treaty, war: War, borders: dict):
    participants = war.aggressors + war.defenders
    results = {"updated": [], "failed": []}

    for nationName, territoryNames in borders.items():
        try:
            nation = gameData.getNation(nationName)
        except ValueError:
            results["failed"].append({"nation": nationName, "reason": "Nation not found"})
            continue

        if nation.name not in participants:
            results["failed"].append({"nation": nationName, "reason": "Nation not involved in war"})
            continue

        for territoryName in territoryNames:
            try:
                territory = gameData.getTerritory(territoryName)
            except ValueError:
                results["failed"].append({"territory": territoryName, "reason": "Territory not found"})
                continue

            if territory.nation not in participants:
                results["failed"].append({"territory": territory.name, "reason": "Territory not owned by a war participant"})
                continue

            for owner in treaty.borders:
                if territory.name in treaty.borders[owner]:
                    treaty.borders[owner].remove(territory.name)

            treaty.borders.setdefault(nation.name, []).append(territory.name)
            results["updated"].append({"territory": territory.name, "owner": nation.name})

    if results["updated"]:
        gameData.updateTreaty(treaty.name, {"borders": treaty.borders})

    return results

def updateTreatyReparations(gameData: GameData, treaty: Treaty, war: War, reparations: dict):
    participants = war.aggressors + war.defenders
    updated = []
    failed = []

    for payment, amount in reparations.items():
        if not isinstance(amount, int) or isinstance(amount, bool) or amount < 0:
            failed.append({"payment": payment, "reason": "Invalid amount"})
            continue

        parts = payment.split("->")
        if len(parts) != 2:
            failed.append({"payment": payment, "reason": "Invalid payment format"})
            continue

        try:
            fromNation = gameData.getNation(parts[0].strip())
            toNation = gameData.getNation(parts[1].strip())
        except ValueError:
            failed.append({"payment": payment, "reason": "Nation not found"})
            continue

        if fromNation.name not in participants or toNation.name not in participants:
            failed.append({"payment": payment, "reason": "Nation not involved in war"})
            continue

        label = f"{fromNation.name}->{toNation.name}"
        reverse = f"{toNation.name}->{fromNation.name}"

        if reverse in treaty.reparations:
            del treaty.reparations[reverse]

        treaty.reparations[label] = amount
        updated.append({"payment": label, "amount": amount})

    if updated:
        gameData.updateTreaty(treaty.name, {"reparations": treaty.reparations})

    return {"updated": updated, "failed": failed}

def updateTreatyTruce(gameData: GameData, treaty: Treaty, truce: int):
    if not isinstance(truce, int) or isinstance(truce, bool) or truce < 0:
        raise ValueError("Truce must be a non-negative integer")

    gameData.updateTreaty(treaty.name, {"truce": truce})
    return {"truce": truce}

def updateTreaty(gameData: GameData, nation: Nation, name: str, changes: dict):
    treaty = gameData.getTreaty(name)

    if not treaty.draft:
        raise ValueError("Only draft treaties can be edited")

    if treaty.author != nation.name:
        raise ValueError("You can only edit treaties you created")

    wars = [war for war in gameData.getWars() if treaty.name in war.treaties]
    if not wars:
        raise ValueError("No war found for this treaty")
    if len(wars) > 1:
        raise ValueError("Treaty is associated with multiple wars")

    war = wars[0]
    results = {}

    if changes.get("borders") is not None:
        results["borders"] = updateTreatyBorders(gameData, treaty, war, changes["borders"])

    if changes.get("reparations") is not None:
        results["reparations"] = updateTreatyReparations(gameData, treaty, war, changes["reparations"])

    if changes.get("truce") is not None:
        results["truce"] = updateTreatyTruce(gameData, treaty, changes["truce"])

    return results