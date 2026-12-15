from copy import deepcopy
import random
from itertools import combinations

from api.models import Treaty, War, Territory, Nation
from api.repositories.gameData import GameData
from api.game_logic.shared import findItem, romanize, findpop
from api.game_logic.military.shared import findCooldown, calcIntegrationTime

def proposedOwner(gameData: GameData, treaty: Treaty, territory: Territory) -> Nation:
    for nation, territories in treaty.borders.items():
        if territory.name in territories:
            return gameData.getNation(nation)
    return gameData.getNation(territory.nation)

def getTreatyWar(gameData, treaty: Treaty) -> War:
    wars = [w for w in gameData.getWars() if treaty.name in w.treaties]

    if not wars:
        raise ValueError("No war found for this treaty")
    if len(wars) > 1:
        raise ValueError("Treaty is associated with multiple wars")

    return wars[0]

def getTreatyParties(gameData, treaty: Treaty, war: War = None) -> list[str]:
    if war is None:
        war = getTreatyWar(gameData, treaty)

    parties = set()

    for nation, territories in treaty.borders.items():
        parties.add(nation)
        for territory in territories:
            parties.add(gameData.getTerritory(territory).nation)

    for payment in treaty.reparations:
        parties.add(payment["from"])
        parties.add(payment["to"])

    if treaty.author in war.aggressors:
        parties.add(war.defenders[0])
    else:
        parties.add(war.aggressors[0])

    return list(parties)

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
        "reparations": [],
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

def updateTreatyReparations(gameData: GameData, treaty: Treaty, war: War, reparations: list[dict]):
    participants = war.aggressors + war.defenders
    updated = []
    failed = []

    for payment in reparations:
        try:
            fromNation = gameData.getNation(payment["from"])
            toNation = gameData.getNation(payment["to"])
            amount = payment["amount"]
        except (KeyError, ValueError):
            failed.append({"payment": payment, "reason": "Invalid payment or nation not found"})
            continue

        if not isinstance(amount, int) or isinstance(amount, bool) or amount < 0:
            failed.append({"payment": payment, "reason": "Invalid amount"})
            continue

        if fromNation.name not in participants or toNation.name not in participants:
            failed.append({"payment": payment, "reason": "Nation not involved in war"})
            continue

        treaty.reparations = [existing for existing in treaty.reparations if not ({existing["from"], existing["to"]} == {fromNation.name, toNation.name})]

        treaty.reparations.append({
            "from": fromNation.name,
            "to": toNation.name,
            "amount": amount
        })

        updated.append({
            "from": fromNation.name,
            "to": toNation.name,
            "amount": amount
        })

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

def decideRatification(gameData, niq: Nation, treaty: Treaty, parties=None, war=None) -> bool:
    if niq.ruler != 0:
        return niq.dead()

    if parties is None:
        parties = getTreatyParties(gameData, treaty)

    if war is None:
        war = getTreatyWar(gameData, treaty)

    if niq.name in treaty.ratifiers:
        return False

    for name in parties:
        party = gameData.getNation(name)
        if party.ruler != 0 and name not in treaty.ratifiers:
            return decideRatification(gameData, party, treaty, parties, war)

    original = gameData.getTreaty(war.treaties[0])
    originalBorders = set(original.borders[niq.name])

    if gameData.getTerritory(niq.capital).nation == niq.name:
        return originalBorders - set(treaty.borders[niq.name]) == set()

    originalPopulation = sum(gameData.getTerritory(t).pop for t in originalBorders)

    if originalPopulation > 0:
        if findpop(gameData, niq) / originalPopulation < 0.1:
            return True

    treatyBorders = set(treaty.borders[niq.name])
    currentBorders = {t.name for t in gameData.getNationTerr(niq.name)}

    return currentBorders.issubset(treatyBorders)
  
def ratifyTreaty(gameData, nation: Nation, name: str):
    treaty = gameData.getTreaty(name)

    if treaty.draft:
        raise ValueError("You cannot ratify this treaty yet as it is a draft")

    war = getTreatyWar(gameData, treaty)
    parties = getTreatyParties(gameData, treaty, war)

    if nation.name not in parties:
        raise ValueError("You are not a party to this treaty")

    if nation.name in treaty.ratifiers:
        raise ValueError("You have already ratified this treaty")

    ratifiers = list(treaty.ratifiers)
    ratifiers.append(nation.name)

    autoRatified = []

    for name in parties:
        if decideRatification(gameData, gameData.getNation(name), treaty, parties, war):
            if name not in ratifiers:
                ratifiers.append(name)
                autoRatified.append(name)

    gameData.updateTreaty(treaty.name, {"ratifiers": ratifiers})

    ratified = all(name in ratifiers for name in parties)

    if ratified:
        gameData.updateTreaty(treaty.name, {"draft": False})
        implementTreaty(gameData, treaty, war)
    
    return {
        "treaty": treaty.name,
        "ratifiers": ratifiers,
        "parties": parties,
        "auto_ratified": autoRatified,
        "ratified": len(parties) == len(ratifiers)
    }

def implementTreaty(gameData: GameData, treaty: Treaty, war: War = None):
    if war is None:
        war = getTreatyWar(gameData, treaty)

    parties = getTreatyParties(gameData, treaty, war)
    currentTime = gameData.gameTime()

    results = {
        name: {"Disbanded": [], "Moved": [], "Ungrouped": []}
        for name in parties
    }

    # ---------- Transfer territories ----------
    for recipientName, territoryNames in treaty.borders.items():
        recipient = gameData.getNation(recipientName)

        for territoryName in territoryNames:
            territory = gameData.getTerritory(territoryName)
            oldOwner = gameData.getNation(territory.nation)

            if oldOwner.name != recipient.name and oldOwner.name not in recipient.canEnter():
                for unit in gameData.getUnits():
                    if unit.location != territory.name:
                        continue

                    if unit.tiredUntil < currentTime:
                        destinations = [
                            gameData.getTerritory(name)
                            for name in territory.bordering
                            if gameData.getTerritory(name).nation == oldOwner.name
                        ]

                        if destinations:
                            destination = random.choice(destinations)
                            tiredUntil = currentTime + findCooldown(gameData, unit.type, destination.terrain, oldOwner.stability)

                            gameData.updateUnit(unit.name, {
                                "location": destination.name,
                                "tiredUntil": tiredUntil
                            })

                            results[oldOwner.name]["Moved"].append({
                                "unit": unit.name,
                                "territory": destination.name
                            })
                        else:
                            gameData.deleteUnit(unit.name)
                            results[oldOwner.name]["Disbanded"].append(unit.name)
                    else:
                        gameData.deleteUnit(unit.name)
                        results[oldOwner.name]["Disbanded"].append(unit.name)

            integrated = currentTime + calcIntegrationTime(recipient)

            if oldOwner.name != recipient.name:
                gameData.createMapChange(territory, oldOwner.name, recipient.name)

            gameData.updateTerritory(territory.name, {
                "nation": recipient.name,
                "integrated": integrated
            })

    # ---------- Reparations ----------
    debtPairs = {}

    for debt in gameData.getInteractions("war-debt"):
        pair = frozenset((debt["from"], debt["to"]))
        debtPairs.setdefault(pair, []).append(debt)

    for payment in treaty.reparations:
        pair = frozenset((payment["from"], payment["to"]))
        debtPairs.setdefault(pair, [])

    for pair, debts in debtPairs.items():
        if len(pair) != 2:
            continue

        a, b = tuple(pair)
        net = 0

        for debt in debts:
            amount = debt["details"]["amount"]
            net += amount if debt["from"] == a else -amount

        for payment in treaty.reparations:
            if frozenset((payment["from"], payment["to"])) != pair:
                continue

            amount = payment["amount"]
            net += amount if payment["from"] == a else -amount

        if net == 0:
            for debt in debts:
                gameData.deleteInteraction(debt["id"])
            continue

        fromNation, toNation = (a, b) if net > 0 else (b, a)
        amount = abs(net)

        if debts:
            gameData.updateInteraction(debts[0]["id"], {
                "from": fromNation,
                "to": toNation,
                "details": {"amount": amount}
            })

            for debt in debts[1:]:
                gameData.deleteInteraction(debt["id"])
        else:
            gameData.createInteraction(
                fromNation, toNation, "war-debt", {"amount": amount}
            )

    # ---------- Truces ----------
    if treaty.truce > 0:
        expiry = currentTime + treaty.truce

        for a, b in combinations(parties, 2):
            existing = [
                interaction
                for interaction in gameData.getInteractions("truce")
                if {interaction["from"], interaction["to"]} == {a, b}
            ]

            if existing:
                expiry = max(
                    expiry,
                    *(interaction["details"]["expires"] for interaction in existing)
                )

                first = existing[0]
                gameData.updateInteraction(first["id"], {
                    "details": {"expires": expiry}
                })

                for interaction in existing[1:]:
                    gameData.deleteInteraction(interaction["id"])
            else:
                gameData.createInteraction(a, b, "truce", {"expires": expiry})

    # ---------- Update war ----------
    partial = (
        treaty.author in war.aggressors[1:]
        or treaty.author in war.defenders[1:]
    )

    if partial:
        aggressors = [name for name in war.aggressors if name != treaty.author]
        defenders = [name for name in war.defenders if name != treaty.author]

        gameData.updateInteraction(war.id, {
            "details": {
                "aggressors": aggressors,
                "defenders": defenders,
                "treaties": war.treaties
            }
        })
    else:
        for treatyName in war.treaties:
            gameData.deleteTreaty(treatyName)

        gameData.deleteInteraction(war.id)

    # ---------- Nation cleanup ----------
    remainingWars = gameData.getWars()

    for name in parties:
        try:
            nation = gameData.getNation(name)
        except ValueError:
            continue

        involvedInWar = any(name in w.aggressors + w.defenders for w in remainingWars)

        if nation.dead() and not involvedInWar:
            gameData.deleteNation(name)
            continue

        if nation.ruler == 0:
            territories = gameData.getNationTerr(name)

            if territories and (nation.capital not in {t.name for t in territories}):
                capital = max(territories, key=lambda t: t.pop)
                gameData.updateNation(name, {"capital": capital.name})

    return results