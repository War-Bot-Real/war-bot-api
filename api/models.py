from dataclasses import dataclass
from typing import Literal


class Tile:
  def __init__(self, data):
    self.name = data["name"]
    self.location = data["location"]
    self.bordering = data["bordering"]

class Territory(Tile):
  def __init__(self, data):
    super().__init__(data)
    self.nation = data["nation"]
    self.pop = data["population"]
    self.buildings = data["buildings"]
    self.coast = data["coast"]
    self.integrated = data["integrated"]
    self.area = data["area"]
    self.terrain = data["terrain"]
    self.rails = data["rails"]
    self.resources = data["resources"]
    self.devastation = data["devastation"]

class Sea(Tile):
  def __init__(self, data):
    super().__init__(data)

class Nation:
  def __eq__(self, other):
    if isinstance(other, Nation):
      return self.name == other.name
    return False
    
  def __init__(self, data):
    self.name = data["name"]
    self.balance = data["balance"]
    self.stability = data["stability"]
    self.inventory = data["inventory"]
    self.channel = data["channel"]
    self.flag = data["flag"]
    self.tax_rate = data["tax_rate"]
    self.political_power = data["political_power"]
    self.demonym = data["demonym"]
    self.ideology = data["ideology"]
    self.color = data["color"]
    self.capital = data["capital"]
    self.diplomacy = data["diplomacy"]
    for i in ["Allies", "Non-Aggression Pacts", "Trusted", "Enemies"]:
      if i not in self.diplomacy:
        self.diplomacy[i] = []
    self.ruler = data["ruler"]
    self.centralized = data["centralized"]
    self.last = data["last"]
    self.theaters = data["theaters"]
    self.settings = data.get("settings", {})

  def canEnter(self) -> set[str]:
    return {self.name, *self.diplomacy["Trusted"]}

class Unit:
  def __init__(self, data):
    self.name = data["name"]
    self.type = data["type"]
    self.quantity = data["quantity"]
    self.nation = data["nation"]
    self.location = data["location"]
    self.tiredUntil = data["tiredUntil"]
    self.active = data["active"]

class LandBattleResponse:
    def __init__(self, battleId: str, attWin: bool, attCas: dict[Unit, int], attSaved: int, defCasByNation: dict[str, dict[Unit, int]], defSaved: int, undefended: bool, defFuelShortages: list[str]):
        self.battleId = battleId
        self.attWin = attWin
        self.attCas = attCas
        self.attSaved = attSaved
        self.defCas = defCasByNation
        self.defSaved = defSaved
        self.undefended = undefended
        self.defFuelShortages = defFuelShortages

class NavalBattleResponse:
    def __init__(self, attWin: bool, destroyedShips: set[Unit], navalLogs: list[str]):
        self.attWin = attWin
        self.destroyedShips = destroyedShips
        self.logs = navalLogs

class Treaty:
    def __init__(self, data):
        self.name = data["name"]
        self.author = data["author"]
        self.draft = data["draft"]
        self.truce = data["truce"]
        self.reparations = data["reparations"]
        self.borders = data["borders"]
        self.ratifiers = data["ratifiers"]

class War:
   def __init__(self, data):
      self.id = data['id']
      self.aggressors = data['details']['aggressors']
      self.defenders = data['details']['defenders']
      self.treaties = data['details']['treaties']
      self.name = data['details']['name']

@dataclass
class User:
  id: int | str | None = None
  auth_user_id: str | None = None
  discord_id: str | None = None
  admin: bool = False
  username: str | None = None
  nation: Nation | None = None
  source: Literal["bot", "website"] = "website"
  linking_skipped: bool = False