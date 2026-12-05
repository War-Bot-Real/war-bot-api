from api.models import Territory, Nation

def formatList(l: list, conjunction: str = "and"):
  l = l.copy()
  if len(l) < 2:
    return " ".join(l)
  elif len(l) == 2:
    return "{} {} {}".format(l[0], conjunction, l[1])
  else:
    last = l.pop()
    return "{}, {} {}".format(", ".join(l), conjunction, last)

def formatTime(seconds: int | float):
  hours = int(seconds/3600)
  mins = int(seconds%3600/60)
  sec = int(seconds%60)
  print(seconds)
  print(hours, mins, sec)
  msg = ""
  if hours > 0:
    msg += "{} hour".format(hours)
    if hours > 1:
      msg += "s"
    if mins > 0 or sec > 0:
      msg += ", "
  if mins > 0:
    msg += "{} minute".format(mins)
    if mins > 1:
      msg += "s"
    if sec > 0:
      msg += ", "
  if sec > 0:
    msg += "{} second".format(sec)
    if sec > 1:
      msg += "s"
  return "0 seconds" if len(msg) == 0 else msg

def findItem(item, items, key) -> list:
  item = " ".join(item.strip().split("_")).lower()
  matches = []
  
  for i in items:
    value = getattr(i, key) if not isinstance(i, dict) else i[key]
    
    if value.lower() == item:
      return [i]
    if item in value.lower():
      matches.append(i)
  
  return matches

def quadify(arg):
  if type(arg) == type(str()):
    if not arg.isdigit():
      return (arg)
  z = ""
  arg = str(arg)
  if len(arg) < 4:
    for i in range(4 - len(arg)):
      z += "0"
  z += arg
  return (z)
  
def pxToKm(gameData, distance):
    return distance * gameData.getMapData(gameData.getMapName())["pxToKm"]

def calcDistance(tile1, tile2):
    loc1 = tile1.location
    loc2 = tile2.location

    if isinstance(tile1, Territory):
        loc1 = loc1[0]

    if isinstance(tile2, Territory):
        loc2 = loc2[0]

    x1, y1 = float(loc1[0]), float(loc1[1])
    x2, y2 = float(loc2[0]), float(loc2[1])
    return ((x2 - x1) ** 2 + (y2 - y1) ** 2) ** 0.5

def findquan(units):
  quan = 0
  for i in units:
    quan += i.quantity
  return quan

def addToDict(dict1: dict[any, int], toAdd: dict[any, int]):
  for i in toAdd:
    if i in dict1:
      dict1[i] += toAdd[i]
    else:
      dict1[i] = toAdd[i]

def formatNum(number: int | float):
  return "{:,}".format(number)

def getSettings(gameData, nation) -> dict:
    sett = nation.settings
    for i, data in gameData.getDefaultGameData()["Settings"]["Player"].items():
        if i not in sett:
            sett[i] = data["Default"]
    return sett

def estimate(num):
  if num > 100000000:
      return "hundreds of millions of"
  if num > 10000000:
      return "tens of millions of"
  elif num > 1000000:
      return "millions of"
  elif num > 100000:
      return "hundreds of thousands of"
  elif num > 10000:
      return "tens of thousands of"
  elif num > 1000:
      return "thousands of"
  elif num > 100:
      return "hundreds of"
  else:
      return "several"

def calcDensity(terr: Territory) -> float:
    return terr.pop / terr.area

def romanize(number: int) -> str:
    num = [1000, 900, 500, 400, 100, 90, 50, 40, 10, 9, 5, 4, 1]
    sym = ["M", "CM", "D", "CD", "C", "XC", "L", "XL", "X", "IX", "V", "IV", "I"]
    result = ""

    for i in range(len(num)):
        while number >= num[i]:
            result += sym[i]
            number -= num[i]

    return result
  
def findpop(gameData, niq: Nation) -> int:
    return sum(t.pop for t in gameData.getNationTerr(niq.name))