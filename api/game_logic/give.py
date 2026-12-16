from api.models import Nation

def giveMoney(gameData, nation: Nation, recipient: Nation, amount, message=""):
    if nation.name == recipient.name:
        raise ValueError("You can't give money to yourself")

    if amount <= 0:
        raise ValueError("Amount must be greater than 0")

    if nation.balance < amount:
        raise ValueError(f"You require ${amount - nation.balance} more to give that much money")

    if "Blocked" in recipient.diplomacy:
      
      if nation.name in recipient.diplomacy["Blocked"]:
          raise ValueError(f"{recipient.name} has blocked you, and you are not allowed to send messages or money to them")

    gameData.updateNation(nation.name, {
        "balance": nation.balance - amount
    })

    gameData.updateNation(recipient.name, {
        "balance": recipient.balance + amount
    })

    if len(message) > 0:
        gameData.createMessage(nation.name, recipient.name, "message", message, {"money": amount})
    else:
        gameData.createMessage(None, recipient.name, "notification", f"{nation.name} sent you ${amount}")

    return {
        "recipient": recipient.name,
        "amount": amount,
        "message": message
    }

from api.game_logic.military.shared import calcIntegrationTime


def cedeTerritory(gameData, nation: Nation, territoryName: str, recipientName: str):
    territory = gameData.getTerritory(territoryName)
    recipient = gameData.getNation(recipientName)

    if territory.nation != nation.name:
        raise ValueError("You don't own that territory")

    if any(unit.location == territory.name for unit in gameData.getUnits()):
        raise ValueError("You can't cede a territory that has units on it")

    if gameData.atWar(nation.name, recipient.name):
        raise ValueError("You can't cede territory to a nation you're at war with")

    if territory.name == nation.capital:
        raise ValueError("You can't cede your capital")

    if len(gameData.getNationTerr(nation.name)) == 1:
        raise ValueError("You can't cede your final territory")

    if recipient.atWar():
        raise ValueError(f"{recipient.name} must not be at war")

    currentTime = gameData.gameTime()
    integrated = max(territory.integrated, currentTime) + calcIntegrationTime(recipient)

    gameData.updateTerritory(territory.name, {
        "nation": recipient.name,
        "integrated": integrated
    })

    return {
        "territory": territory.name,
        "nation": recipient.name,
        "integrated": integrated
    }