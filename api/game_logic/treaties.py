from copy import deepcopy

from api.models import Treaty, War, Territory, Nation
from api.repositories.gameData import GameData
from api.game_logic.shared import findItem, romanize


def proposedOwner(gameData: GameData, treaty: Treaty, territory: Territory) -> Nation:
    for nation, territories in treaty.borders.items():
        if territory.name in territories:
            return gameData.getNation(nation)
    return gameData.getNation(territory.nation)


def createTreatyDraft(gameData: GameData, nation: Nation, name: str | None, warId: str, partial: bool, baseline: str):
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