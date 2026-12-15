import pytest

from api.game_logic.diplomacy import makeEnemy, trustNation
from military_test_support import InMemoryGameData, make_nation


def make_diplomatic_nation(name, trusted=(), enemies=(), allies=(), naps=()):
    nation = make_nation(name, trusted=trusted, enemies=enemies)
    nation.diplomacy.update({
        "Allies": list(allies),
        "Non-Aggression Pacts": list(naps),
    })
    return nation


def test_trust_nation_updates_diplomacy_and_message():
    france = make_diplomatic_nation("France")
    spain = make_diplomatic_nation("Spain")
    game_data = InMemoryGameData(nations=[france, spain])

    result = trustNation(game_data, france, spain)

    assert result == {"nation": "Spain", "trusted": True}
    nation_writes = [
        write for write in game_data.memory_supabase.writes
        if write[0] == "nations" and write[1] == "update"
    ]
    assert nation_writes
    assert nation_writes[-1][3]["diplomacy"]["Trusted"] == ["Spain"]
    assert any(
        table == "messages" and operation == "insert"
        for table, operation, *_rest in game_data.memory_supabase.writes
    )


def test_trust_nation_rejects_existing_enemy_without_writing():
    france = make_diplomatic_nation("France", enemies=("Spain",))
    spain = make_diplomatic_nation("Spain")
    game_data = InMemoryGameData(nations=[france, spain])

    with pytest.raises(ValueError, match="designated an enemy"):
        trustNation(game_data, france, spain)

    assert game_data.memory_supabase.writes == []


def test_trust_nation_rejects_self_and_existing_trust_without_writing():
    france = make_diplomatic_nation("France")
    game_data = InMemoryGameData(nations=[france])

    with pytest.raises(ValueError, match="trust yourself"):
        trustNation(game_data, france, france)

    trusted = make_diplomatic_nation("France", trusted=("Spain",))
    spain = make_diplomatic_nation("Spain")
    game_data = InMemoryGameData(nations=[trusted, spain])

    with pytest.raises(ValueError, match="already trusted"):
        trustNation(game_data, trusted, spain)

    assert game_data.memory_supabase.writes == []


def test_make_enemy_updates_diplomacy_and_message():
    france = make_diplomatic_nation("France")
    spain = make_diplomatic_nation("Spain")
    game_data = InMemoryGameData(nations=[france, spain])

    result = makeEnemy(game_data, france, spain)

    assert result == {"nation": "Spain", "enemy": True}
    assert any(
        table == "nations" and operation == "update"
        for table, operation, *_rest in game_data.memory_supabase.writes
    )
    assert any(
        table == "messages" and operation == "insert"
        for table, operation, *_rest in game_data.memory_supabase.writes
    )


@pytest.mark.parametrize(
    ("france_kwargs", "other_name", "message"),
    [
        ({"trusted": ("Spain",)}, "Spain", "trust"),
        ({"allies": ("Spain",)}, "Spain", "allied"),
        ({"enemies": ("Spain",)}, "Spain", "already designated"),
    ],
)
def test_make_enemy_rejects_incompatible_status(france_kwargs, other_name, message):
    france = make_diplomatic_nation("France", **france_kwargs)
    spain = make_diplomatic_nation(other_name)
    game_data = InMemoryGameData(nations=[france, spain])

    with pytest.raises(ValueError, match=message):
        makeEnemy(game_data, france, spain)

    assert game_data.memory_supabase.writes == []
