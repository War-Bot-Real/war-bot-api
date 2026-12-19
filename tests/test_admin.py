import importlib
from copy import deepcopy
from types import SimpleNamespace

import pytest
from fastapi import HTTPException

from tests.military_test_support import make_nation


class FakeSupabase:
    def __init__(self, players=()):
        self.players = deepcopy(list(players))

    def table(self, name):
        assert name == "players"
        return FakePlayersQuery(self)


class FakePlayersQuery:
    def __init__(self, supabase):
        self.supabase = supabase
        self.operation = "select"
        self.selected_columns = None
        self.filters = []
        self.row = None

    def select(self, columns):
        self.operation = "select"
        self.selected_columns = columns
        return self

    def insert(self, row):
        self.operation = "insert"
        self.row = deepcopy(row)
        return self

    def eq(self, field, value):
        self.filters.append((field, value))
        return self

    def execute(self):
        if self.operation == "insert":
            player = deepcopy(self.row)
            player["id"] = f"player-{len(self.supabase.players) + 1}"
            self.supabase.players.append(player)
            return SimpleNamespace(data=[player])

        matching = [
            player for player in self.supabase.players
            if all(player.get(field) == value for field, value in self.filters)
        ]
        return SimpleNamespace(data=matching)


class FakeGameData:
    def __init__(self, nations):
        self.nations = nations
        self.updates = []

    def getNation(self, name):
        for nation in self.nations:
            if nation.name == name:
                return nation
        raise ValueError(f"Nation '{name}' not found")

    def getAllNations(self):
        return self.nations

    def updateNation(self, name, changes):
        self.updates.append((name, deepcopy(changes)))
        nation = self.getNation(name)
        for key, value in changes.items():
            setattr(nation, key, value)


@pytest.fixture
def admin_api(monkeypatch):
    monkeypatch.setenv("SUPABASE_URL", "https://example.supabase.co")
    monkeypatch.setenv("SUPABASE_KEY", "test-key")
    monkeypatch.setenv("BOT_TOKEN", "test-bot-token")
    return importlib.import_module("api.controllers.admin")


def register(admin_api, monkeypatch, *, nations, players, ruler, channel=None):
    game_data = FakeGameData(nations)
    supabase = FakeSupabase(players)
    monkeypatch.setattr(admin_api, "gameData", game_data)
    monkeypatch.setattr(admin_api, "supabase", supabase)

    result = admin_api.register(
        admin_api.RegisterRequest(
            nation=nations[0].name,
            ruler=ruler,
            channel=channel
        ),
        user=SimpleNamespace(discord_id=999)
    )
    return result, game_data, supabase


def test_register_creates_player_from_requested_discord_id(admin_api, monkeypatch):
    nation = make_nation("France")

    result, game_data, supabase = register(
        admin_api,
        monkeypatch,
        nations=[nation],
        players=[],
        ruler=123,
        channel=None
    )

    assert supabase.players == [{"discord_id": 123, "id": "player-1"}]
    assert game_data.updates == [(
        "France",
        {"ruler": "player-1", "channel": None}
    )]
    assert result == {
        "nation": "France",
        "ruler": "player-1",
        "channel": None
    }


def test_register_reuses_player_for_requested_discord_id(admin_api, monkeypatch):
    nation = make_nation("France")
    player = {"id": "existing-player", "discord_id": 123}

    result, game_data, supabase = register(
        admin_api,
        monkeypatch,
        nations=[nation],
        players=[player],
        ruler=123,
        channel=456
    )

    assert supabase.players == [player]
    assert game_data.updates == [(
        "France",
        {"ruler": "existing-player", "channel": 456}
    )]
    assert result["ruler"] == "existing-player"


def test_register_rejects_a_player_who_already_rules_another_nation(
    admin_api,
    monkeypatch
):
    target_nation = make_nation("France")
    other_nation = make_nation("Germany")
    other_nation.ruler = "existing-player"

    with pytest.raises(HTTPException) as error:
        register(
            admin_api,
            monkeypatch,
            nations=[target_nation, other_nation],
            players=[{"id": "existing-player", "discord_id": 123}],
            ruler=123,
            channel=456
        )

    assert error.value.status_code == 400
    assert error.value.detail == "That user already leads a nation!"
    assert target_nation.ruler is None


def test_register_rejects_a_nation_that_already_has_a_ruler(
    admin_api,
    monkeypatch
):
    nation = make_nation("France")
    nation.ruler = "current-ruler"

    with pytest.raises(HTTPException) as error:
        register(
            admin_api,
            monkeypatch,
            nations=[nation],
            players=[{"id": "new-player", "discord_id": 123}],
            ruler=123,
            channel=456
        )

    assert error.value.status_code == 400
    assert error.value.detail == "That nation already has a ruler!"
    assert nation.ruler == "current-ruler"
