import importlib
from copy import deepcopy
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace

import pytest
from fastapi import HTTPException

from api.models import Nation, User


class FakeSupabase:
    def __init__(self, tables):
        self.tables = tables
        self.rpc_calls = []
        self.writes = []

    def table(self, name):
        return FakeQuery(self, name)

    def rpc(self, name, params):
        self.rpc_calls.append((name, params))
        return FakeRPC()


class FakeRPC:
    def execute(self):
        return SimpleNamespace(data=[])


class FakeQuery:
    def __init__(self, supabase, table_name):
        self.supabase = supabase
        self.table_name = table_name
        self.operation = "select"
        self.selected_columns = None
        self.filters = []
        self.changes = None

    def select(self, columns):
        self.operation = "select"
        self.selected_columns = columns
        return self

    def delete(self):
        self.operation = "delete"
        return self

    def update(self, changes):
        self.operation = "update"
        self.changes = changes
        return self

    def eq(self, field, value):
        self.filters.append((field, value))
        return self

    def execute(self):
        rows = self.supabase.tables.setdefault(self.table_name, [])
        matches = [
            row for row in rows
            if all(row.get(field) == value for field, value in self.filters)
        ]

        if self.operation == "delete":
            rows[:] = [row for row in rows if row not in matches]
        elif self.operation == "update":
            for row in matches:
                row.update(deepcopy(self.changes))
            self.supabase.writes.append(
                (self.table_name, self.operation, deepcopy(self.filters), deepcopy(self.changes))
            )

        return SimpleNamespace(data=matches)


@pytest.fixture
def profile_api(monkeypatch):
    monkeypatch.setenv("SUPABASE_URL", "https://example.supabase.co")
    monkeypatch.setenv("SUPABASE_KEY", "test-key")
    monkeypatch.setenv("BOT_TOKEN", "test-bot-token")
    profiles = importlib.import_module("api.controllers.profiles")

    now = datetime.now(timezone.utc)
    supabase = FakeSupabase({
        "discord_link_codes": [{
            "code": "ABCD1234",
            "player_id": "web-player",
            "expires_at": (now + timedelta(minutes=5)).isoformat()
        }],
        "players": [
            {
                "id": "discord-player",
                "auth_user_id": None,
                "discord_id": "discord-1",
                "username": "discord-name"
            },
            {
                "id": "web-player",
                "auth_user_id": "auth-1",
                "discord_id": None,
                "username": "web-name"
            }
        ],
        "nations": []
    })
    monkeypatch.setattr(profiles, "supabase", supabase)
    return profiles, supabase


def make_nation(name, ruler):
    return Nation({
        "name": name,
        "balance": 0,
        "stability": 1,
        "inventory": {},
        "channel": "channel",
        "flag": "flag",
        "tax_rate": 0,
        "political_power": 0,
        "demonym": name,
        "ideology": "test",
        "color": "#000000",
        "capital": "capital",
        "diplomacy": {},
        "ruler": ruler,
        "centralized": True,
        "last": {},
        "theaters": {}
    })


def make_discord_user(*, auth_user_id=None, username="discord-name", nation=None):
    return User(
        id="discord-player",
        auth_user_id=auth_user_id,
        discord_id="discord-1",
        username=username,
        nation=nation,
        source="bot"
    )


def confirm_link(profiles, user):
    return profiles.confirmDiscordLink(
        profiles.DiscordLinkRequest(code="abcd1234", discord_id="discord-1"),
        user
    )


def test_link_rejects_discord_player_already_linked_to_auth_account(profile_api):
    profiles, supabase = profile_api
    supabase.tables["players"][0]["auth_user_id"] = "existing-auth"
    user = make_discord_user(auth_user_id="existing-auth")

    with pytest.raises(HTTPException) as error:
        confirm_link(profiles, user)

    assert error.value.status_code == 400
    assert "already linked to a web account" in error.value.detail
    assert supabase.rpc_calls == []


def test_link_rejects_accounts_with_different_nations(profile_api):
    profiles, supabase = profile_api
    supabase.tables["nations"] = [{
        "name": "Web Nation",
        "ruler": "web-player"
    }]
    user = make_discord_user(nation=make_nation("Discord Nation", "discord-player"))

    with pytest.raises(HTTPException) as error:
        confirm_link(profiles, user)

    assert error.value.status_code == 400
    assert "different nations" in error.value.detail
    assert supabase.rpc_calls == []


@pytest.mark.parametrize(
    ("discord_nation", "web_nation", "discord_username", "web_username", "keep_id", "delete_id", "username"),
    [
        ("Discord Nation", None, None, "web-name", "discord-player", "web-player", "web-name"),
        (None, "Web Nation", "discord-name", None, "web-player", "discord-player", "discord-name"),
        (None, None, "discord-name", "web-name", "web-player", "discord-player", "web-name"),
    ]
)
def test_link_keeps_nation_player_and_preserves_non_null_username(
    profile_api,
    discord_nation,
    web_nation,
    discord_username,
    web_username,
    keep_id,
    delete_id,
    username
):
    profiles, supabase = profile_api
    if web_nation:
        supabase.tables["nations"] = [{
            "name": web_nation,
            "ruler": "web-player"
        }]
    user_nation = (
        make_nation(discord_nation, "discord-player")
        if discord_nation else None
    )
    user = make_discord_user(username=discord_username, nation=user_nation)
    web_player = next(
        player for player in supabase.tables["players"]
        if player["id"] == "web-player"
    )
    web_player["username"] = web_username

    result = confirm_link(profiles, user)

    assert result["success"] is True
    assert supabase.rpc_calls == [(
        "merge_players",
        {
            "p_keep_player_id": keep_id,
            "p_delete_player_id": delete_id
        }
    )]
    keep_player = next(
        player for player in supabase.tables["players"]
        if player["id"] == keep_id
    )
    assert keep_player["username"] == username
    assert supabase.tables["discord_link_codes"] == []


def test_link_attaches_discord_id_when_no_discord_player_exists(profile_api):
    profiles, supabase = profile_api
    supabase.tables["players"] = [supabase.tables["players"][1]]
    user = User(discord_id="discord-1", source="bot")

    result = confirm_link(profiles, user)

    assert result["success"] is True
    assert supabase.tables["players"][0]["discord_id"] == "discord-1"
    assert supabase.rpc_calls == []
