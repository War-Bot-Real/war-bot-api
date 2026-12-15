from api.models import Nation

def allianceRequest(nation: Nation):
  return f'<b>{nation.name}</b> has requested an alliance with you. If you accept, you will be called into all defensive wars <b>{nation.name}</b> takes part in.'

def allianceAccept(nation: Nation):
  return f"<b>{nation.name}</b> has accepted your offer of an alliance. Good luck to you both, and may this alliance last."

def allianceNews(nation1: Nation, nation2: Nation):
  return f"<b>{nation1.name}</b> and <b>{nation2.name}</b> have formed a military alliance."

def napRequest(nation: Nation):
  return f'{nation.name} has requested a non-aggression pact with you. If you accept, you will not be able to attack <b>{nation.name}</b> until 6 hours after the pact is broken.'

def napAccept(nation: Nation):
  return f'<b>{nation.name}</b> has accepted your offer of a non-aggression pact. Good luck to you both, and may this pact last.'

def napNews(nation1: Nation, nation2: Nation):
  return f"<b>{nation1.name}</b> and <b>{nation2.name}</b> have agreed to a non-aggression pact."

def trustedMessage(nation: Nation):
  return f"<b>{nation.name}</b> now trusts you. You are allowed to move troops through their country and use their rails."

def enemyMessage(nation: Nation):
  return f"<b>{nation.name}</b> has declared you an enemy. This means if you try to enter their airspace, they will attempt to repel your forces."