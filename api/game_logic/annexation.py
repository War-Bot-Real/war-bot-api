from api.game_logic.military.shared import getDomain

def seizeShips(gameData, defN, niq):
    seized = {}
    for unit in gameData.getUnits():
        if getDomain(gameData, unit.type) == "Naval" and unit.nation == defN.name:
            gameData.updateUnit(unit.name, {"nation": niq.name})
            location = seized.setdefault(unit.location, {})
            location[unit.type] = location.get(unit.type, 0) + unit.quantity

    return [
        {"location": location, "type": unitType, "quantity": quantity}
        for location, units in seized.items()
        for unitType, quantity in units.items()
    ]


def lootinv(gameData, defN, niq):
    # TODO: Also loot market listings

    transferred = {item: quantity for item, quantity in defN.inventory.items() if quantity > 0}
    inventory = niq.inventory.copy()
    for item, quantity in transferred.items():
        inventory[item] = inventory.get(item, 0) + quantity

    gameData.updateNation(niq.name, {"inventory": inventory})
    return transferred

def deleteUnits(gameData, defN):
    for unit in gameData.getUnits():
        if unit.nation == defN.name:
            gameData.deleteUnit(unit.name)

def cleanupNation(gameData, name):
    for nation in gameData.getAllNations():
        diplomacy = {category: members.copy() for category, members in nation.diplomacy.items()}
        changed = False

        for members in diplomacy.values():
            if name in members:
                members.remove(name)
                changed = True

        if changed:
            gameData.updateNation(nation.name, {"diplomacy": diplomacy})

    for interaction in gameData.getInteractions("rail"):
        details = interaction["details"] or {}
        if (
            interaction["from"] == name
            or interaction["to"] == name
            or name in details.get("payments", {})
            or name in details.get("approved", [])
        ):
            gameData.deleteInteraction(interaction["id"])

    # TODO: Remove war debts involving this nation.

class Seized:
  def __init__(self, money: dict[str, int], ships: list, inventory: dict[str, int]):
    self.money = money
    self.ships = ships
    self.inv = inventory

class AnnexationResponse:
  def __init__(self, success: bool, seized: Seized, stability: int):
    self.success = success
    self.seized = seized
    self.stability = stability

def annex(gameData, niq, defN) -> AnnexationResponse:
    wars = [war for war in gameData.getWars() if defN.name in war.aggressors or defN.name in war.defenders]
    if not wars:
        return AnnexationResponse(False, None, None)

    winners = {}
    prewar = []

    for war in wars:
        if war.aggressors == [defN.name]:
            names = war.defenders
        elif war.defenders == [defN.name]:
            names = war.aggressors
        else:
            return AnnexationResponse(False, None, None)

        for name in names:
            winners[name] = gameData.getNation(name)

        treaty = gameData.getTreaty(war.treaties[0])
        if len(treaty.borders[defN.name]) > len(prewar):
            prewar = treaty.borders[defN.name]

    if not prewar:
        return AnnexationResponse(False, None, None)

    share = {
        name: len({t.name for t in gameData.getNationTerr(name)}.intersection(prewar)) / len(prewar)
        for name in winners
    }

    seized = Seized({}, seizeShips(gameData, defN, niq), lootinv(gameData, defN, niq))

    for name, winner in winners.items():
        money = round(0.9 * defN.balance * share[name], 2)
        gameData.updateNation(name, {"balance": winner.balance + money})
        seized.money[name] = money

    deleteUnits(gameData, defN)
    cleanupNation(gameData, defN.name)

    for war in wars:
        for treaty in war.treaties:
            gameData.deleteTreaty(treaty)
        gameData.deleteInteraction(war.id)

    gameData.deleteNation(defN.name)

    return AnnexationResponse(True, seized, None)