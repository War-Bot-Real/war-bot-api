import ast
import csv
import io
import math

from api.models import Nation
from api.repositories.gameData import GameData

def registerNation(gameData: GameData, nation: Nation, ruler, channel):
    print(nation.ruler)
    if nation.ruler:
        raise ValueError("That nation already has a ruler!")
    
    for i in gameData.getAllNations():
      if i.ruler == ruler:
        raise ValueError("That user already leads a nation!")

    gameData.updateNation(nation.name, {"ruler": ruler, "channel": channel})

    return {
        "nation": nation.name,
        "ruler": ruler,
        "channel": channel
    }

def readTSV(gameData, filename, headers):
    path = f"expanded_europe/original/{filename}"
    content = gameData.supabase.storage.from_("maps").download(path)
    reader = csv.DictReader(
        io.StringIO(content.decode("utf-8-sig")),
        delimiter="\t"
    )

    if reader.fieldnames != headers:
        raise ValueError(f"Invalid headers in {filename}.")

    rows = []
    for row in reader:
        if None in row:
            raise ValueError(f"Invalid row in {filename}.")

        row = {k: (v or "").strip() for k, v in row.items()}
        if any(not v for v in row.values()):
            raise ValueError(f"Missing value in {filename}.")

        rows.append(row)

    if not rows:
        raise ValueError(f"{filename} is empty.")

    return rows

def resetGame(gameData):
    nations = readTSV(gameData, "nations.tsv", [
        "name", "balance", "stability", "ideology",
        "flag", "demonym", "color", "capital"
    ])

    territories = readTSV(gameData, "territories.tsv", [
        "name", "nation", "population"
    ])

    try:
        for nation in nations:
            nation["balance"] = float(nation["balance"])
            nation["stability"] = float(nation["stability"])
            nation["color"] = list(ast.literal_eval(nation["color"]))

            if len(nation["color"]) != 3 or any(
                type(c) is not int for c in nation["color"]
            ):
                raise ValueError()

            if not math.isfinite(nation["balance"]) or not math.isfinite(nation["stability"]):
                raise ValueError()

        for territory in territories:
            territory["population"] = int(territory["population"])

    except (ValueError, SyntaxError, TypeError):
        raise ValueError("Invalid numeric or color value in reset data.")

    nationNames = [n["name"] for n in nations]
    territoryNames = [t["name"] for t in territories]

    if len(nationNames) != len(set(nationNames)):
        raise ValueError("Duplicate nation names in reset data.")

    if len(territoryNames) != len(set(territoryNames)):
        raise ValueError("Duplicate territory names in reset data.")

    if any(t["nation"] not in nationNames for t in territories):
        raise ValueError("A territory references an unknown nation.")

    gameData.supabase.rpc("reset_game", {
        "p_nations": nations,
        "p_territories": territories
    }).execute()

    return {
        "success": True,
        "nations": len(nations),
        "territories": len(territories)
    }
