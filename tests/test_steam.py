import json

import pytest
from samples import NOW, Internet, details, giveaway_item, raw_item

from portal import steam, web


@pytest.fixture
def internet(monkeypatch):
    fake = Internet()
    monkeypatch.setattr(web, "get_bytes", fake.get_bytes)
    return fake


def test_new_free_games_come_newest_first(internet):
    def released(appid, days, **changes):
        return raw_item(appid, release={"steam_release_date": NOW - days * 86400}, **changes)

    internet.newest = [
        released(1, 5),
        released(2, 1),
        released(3, 60),  # too old: Steam ignored the date filter
        released(4, -2),  # not out yet
        released(5, 2, is_free=False),  # a paid game with a free weekend
        released(6, 2, is_free_temporarily=True),
        released(7, 2, type=4),
        released(8, 2, visible=False),
    ]
    assert [item.appid for item in steam.newest_free(NOW)] == [2, 1]


def test_only_games_that_can_be_kept_count_as_giveaways(internet):
    weekend = giveaway_item(2)
    weekend["best_purchase_option"]["is_free_to_keep"] = False
    cheap = giveaway_item(3)
    cheap["best_purchase_option"]["final_price_in_cents"] = "9"
    over = giveaway_item(4)
    over["best_purchase_option"]["free_to_keep_ends"] = NOW - 1
    internet.on_sale = [giveaway_item(1), weekend, cheap, over, raw_item(5)]
    found = steam.giveaways(NOW)
    assert [(item.appid, item.worth, item.free_ends) for item in found] == [
        (1, "NZ$ 19.99", NOW + 86400)
    ]


def test_a_changed_answer_is_a_failure_not_an_empty_list(monkeypatch):
    for answer in ({}, {"response": None}, {"response": {}}, []):
        monkeypatch.setattr(web, "get_json", lambda *args, answer=answer, **options: answer)
        with pytest.raises(web.FetchError):
            steam.newest_free(NOW)


def test_games_are_looked_up_in_batches(internet):
    internet.newest = [raw_item(n, f"Game {n}") for n in range(1, 121)]
    found = steam.items([*range(1, 121), 1, 999])
    assert len(found) == 120
    assert sum("GetItems" in url for url in internet.asked) == 3


def test_a_long_list_is_read_to_the_end(monkeypatch):
    everything = [raw_item(n, f"Game {n}") for n in range(1, 451)]

    def get_json(url, params):
        query = json.loads(params["input_json"])["query"]
        part = everything[query["start"] : query["start"] + query["count"]]
        return {"response": {"metadata": {"total_matching_records": 450}, "store_items": part}}

    monkeypatch.setattr(web, "get_json", get_json)
    assert len(steam.newest_free(NOW)) == 450


def test_an_offer_in_the_second_purchase_option_counts():
    raw = giveaway_item(1)
    raw["purchase_options"] = [{"final_price_in_cents": "999"}, raw.pop("best_purchase_option")]
    assert steam.parse_item(raw).is_giveaway


@pytest.mark.parametrize(
    "odd",
    [
        {"categories": [1]},
        {"basic_info": "x"},
        {"release": [1]},
        {"purchase_options": [1]},
        {"purchase_options": 1},
        {"release": {"steam_release_date": []}},
    ],
)
def test_one_oddly_shaped_game_does_not_stop_the_rest(internet, odd):
    internet.search_results = [raw_item(1, **odd), raw_item(2)]
    assert 2 in [item.appid for item in steam.search("Paper Trains")]


def test_a_store_page_for_another_game_is_refused(internet):
    internet.store_pages = {10: {"steam_appid": 11, "name": "Another"}}
    with pytest.raises(steam.NoStorePage):
        steam.details(10)


@pytest.mark.parametrize("sent, noted", [([5, 6], (5, 6)), (None, ()), ("x", ()), ([5, "6"], ())])
def test_the_dlc_on_a_store_page_is_noted(sent, noted):
    assert details(dlc=sent).addons == noted


def test_odd_percentages_are_a_failure_not_a_label(monkeypatch):
    for answer in ({}, {"achievementpercentages": {"achievements": [{"name": "A", "percent": "x"}]}}):
        monkeypatch.setattr(web, "get_json", lambda *args, answer=answer, **options: answer)
        with pytest.raises(web.FetchError):
            steam.shares(10)


def test_achievements(internet):
    internet.unlocked = {10: (3, 12)}
    assert steam.achievements("KEY", "1", 10) == (3, 12)
    assert steam.achievements("KEY", "1", 11) == (0, 0)


def fail_with(monkeypatch, status, body):
    def get_json(*args, **options):
        raise web.FetchError("answered", status, body)

    monkeypatch.setattr(web, "get_json", get_json)


def test_problems_with_the_steam_account_are_explained(monkeypatch, internet):
    with pytest.raises(steam.LibraryError, match="private"):
        steam.owned_games("KEY", "1")
    fail_with(monkeypatch, 403, b'{"playerstats": {"error": "Profile is not public"}}')
    with pytest.raises(steam.LibraryError, match="private"):
        steam.achievements("KEY", "1", 10)
    with pytest.raises(steam.LibraryError, match="key"):
        steam.owned_games("KEY", "1")


def test_other_achievement_failures_stay_failures(monkeypatch):
    for body in (None, b"", b"<html>", b"[]", b'{"playerstats": null}', b'{"playerstats": {}}'):
        fail_with(monkeypatch, 500, body)
        with pytest.raises(web.FetchError):
            steam.achievements("KEY", "1", 10)
