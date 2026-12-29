import pytest
from samples import raw_item

from portal import matching, steam


def games(*names, **changes):
    return [steam.parse_item(raw_item(n, name, **changes)) for n, name in enumerate(names, 1)]


@pytest.mark.parametrize(
    "title, on_steam",
    [
        ("Alien: Isolation", "Alien: Isolation"),
        ("Alien Isolation", "Alien: Isolation"),
        ("ALIEN: ISOLATION™", "Alien: Isolation"),
        ("Tom Clancy's Something®", "Tom Clancy’s Something"),
        ("Salt & Sanctuary", "Salt and Sanctuary"),
        ("Pokémon-like", "Pokemon Like"),
        ("Half‐Life 2", "Half-Life 2"),
    ],
)
def test_the_same_name_written_differently_matches(title, on_steam):
    assert matching.pick(title, games(on_steam)).appid == 1


@pytest.mark.parametrize(
    "title, on_steam",
    [
        ("Alien: Isolation", ["Alien: Isolation 2"]),
        ("Alien: Isolation", ["Alien: Isolation - The Collection"]),
        ("Prey", ["Prey Demo", "Birds of Prey"]),
        ("Control", ["Control", "CONTROL"]),  # two games with one name
        ("Go", ["Go"]),  # too short to be sure
        ("", [""]),
        ("???", ["!!!"]),
        ("Portal", []),
    ],
)
def test_anything_less_than_certain_does_not_match(title, on_steam):
    assert matching.pick(title, games(*[name or "x" for name in on_steam])) is None


def test_an_add_on_never_matches_a_game():
    assert matching.pick("Paper Trains", games("Paper Trains", type=4)) is None


def test_a_linked_steam_page_counts_only_if_the_name_agrees(monkeypatch):
    linked = {5: steam.parse_item(raw_item(5, "Paper Trains"))}
    monkeypatch.setattr(steam, "items", lambda ids, key: linked)
    monkeypatch.setattr(steam, "search", lambda title, key: [])
    assert matching.find("Paper Trains", [5]).appid == 5
    assert matching.find("Something Else", [5]) is None
