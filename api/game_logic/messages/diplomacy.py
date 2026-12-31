from api.models import Nation

def allianceRequest(nation: Nation):
  return f'<f={nation.flag}> <b>{nation.name}</b> has requested an alliance with you. If you accept, you will be called into all defensive wars <b>{nation.name}</b> takes part in.'

def allianceAccept(nation: Nation):
  return f"<f={nation.flag}> <b>{nation.name}</b> has accepted your offer of an alliance. Good luck to you both, and may this alliance last."

def allianceNews(nation1: Nation, nation2: Nation):
  return f"<f={nation1.flag}> <b>{nation1.name}</b> and <f={nation1.flag}> <b>{nation2.name}</b> have formed a military alliance."

def napRequest(nation: Nation):
  return f'<f={nation.flag}> {nation.name} has requested a non-aggression pact with you. If you accept, you will not be able to attack <b>{nation.name}</b> until 6 hours after the pact is broken.'

def napAccept(nation: Nation):
  return f'<f={nation.flag}> <b>{nation.name}</b> has accepted your offer of a non-aggression pact. Good luck to you both, and may this pact last.'

def napNews(nation1: Nation, nation2: Nation):
  return f"<f={nation1.flag}> <b>{nation1.name}</b> and <f={nation2.flag}> <b>{nation2.name}</b> have agreed to a non-aggression pact."

def trustedMessage(nation: Nation):
  return f"<f={nation.flag}> <b>{nation.name}</b> now trusts you. You are allowed to move troops through their country and use their rails."

def enemyMessage(nation: Nation):
  return f"<f={nation.flag}> <b>{nation.name}</b> has declared you an enemy. This means if you try to enter their airspace, they will attempt to repel your forces."

def cancelEnemyMessage(nation: Nation):
  return f"<f={nation.flag}> <b>{nation.name}</b> has removed you as an enemy. This means you are free to enter their airspace."

def declareWarMessage(nation, target):
  return f"Alert!\n<f={nation.flag}><b>{nation.name}</b> has declared war on <b>{target.name}</b>!"

def declareWarAllyMessage(warName, target):
  return f"You have been called into the <b>{warName}</b> on the side of <b>{target.name}</b>!"

def declareWarNews(nation: Nation, target: Nation):
  return f"<b>BREAKING NEWS!</b>\n<f={nation.flag}> <b>{nation.name}</b> has declared war on <f={target.flag}> <b>{target.name}</b>!"

def callInMessage(nation: Nation, warName: str):
  return f"<f={nation.flag}> <b>{nation.name}</b> has asked you to join their side of the <b>{warName}</b>!"