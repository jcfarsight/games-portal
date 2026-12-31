import json

import pytest
from samples import NOW, Internet, guide, item, raw_item

from portal import config, left, pipeline, steam, web

DAY = 86400


@pytest.fixture
def internet(monkeypatch):
    fake = Internet()
    fake.unlocked = {1: (1, 4), 2: (4, 5)}
    fake.shares = {1: {0: 90.0, 1: 40.5, 2: 2.1, 3: 0.0}, 2: {4: 12.0}}
    fake.guides = [guide(70), guide(71, appid=2)]
    monkeypatch.setattr(web, "get_bytes", fake.get_bytes)
    return fake


def listed(appid, title, unlocked, total):
    return {"id": f"steam-{appid}", "title": title, "unlocked": unlocked, "total": total}


@pytest.fixture
def run(storage):
    storage.publish("library", {"games": [listed(1, "Paper Trains", 1, 4), listed(2, "Harbour Lights", 4, 5)]})

    def run_(now=NOW, key="KEY", **options):
        result = left.run(storage, now, steam_key=key, steam_id="1", **options)
        return result, storage.read_published("left"), storage.read_published("left/1")

    return run_


def asked(internet, appid):
    return sum("GetPlayerAchievements" in url and f"appid={appid}&" in url for url in internet.asked)


def test_each_game_gets_its_own_file_with_the_easiest_first(internet, run, storage):
    result, summary, game = run()
    assert result == {"games": 2, "withGuides": 2, "pending": 0}
    assert [(one["id"], one["name"], one["share"], one["nobody"]) for one in game["left"]] == [
        ("1", "Number 1", 40.5, False),
        ("2", "Number 2", 2.1, False),
        ("3", "Number 3", 0.0, True),
    ]
    assert game["guides"] == [{"id": "70", "title": "Every achievement"}]
    assert storage.read_published("left/2")["left"][0]["description"] == "Do thing 4."
    assert summary["games"]["1"] == {"left": ["1", "2", "3"], "nobody": ["3"], "addon": []}


def test_rare_is_not_broken(internet, run):
    internet.shares[1] = {0: 90.0, 1: 0.1, 2: 0.1, 3: 0.1}
    assert run()[1]["games"]["1"]["nobody"] == []


def test_a_game_nobody_plays_says_nothing_about_its_achievements(internet, run):
    internet.shares[1] = {0: 0.0, 1: 0.0, 2: 0.0, 3: 0.0}
    assert run()[1]["games"]["1"]["nobody"] == []


@pytest.mark.parametrize("most, nobody", [(0.9, []), (1.0, ["3"])])
def test_somebody_has_to_be_playing_before_nobody_means_anything(internet, run, most, nobody):
    internet.shares[1] = {0: most, 1: 0.5, 2: 0.5, 3: 0.0}
    assert run()[1]["games"]["1"]["nobody"] == nobody


def test_a_missing_percentage_stays_unknown(internet, run):
    internet.shares[1] = {0: 90.0, 1: 40.0}
    shown = [(one["share"], one["nobody"]) for one in run()[2]["left"]]
    assert shown == [(40.0, False), (None, False), (None, False)]


def test_sexual_words_never_reach_the_page(internet, run):
    internet.names[1] = {1: ("Pin-up", "Find the nude painting."), 2: ("Gore", "Kill everyone.")}
    internet.guides = [guide(70, "Nude mod and achievements"), guide(71, maybe_inappropriate_sex=True)]
    internet.shares[1][1] = 0.0
    result, summary, game = run()
    assert "nude" not in json.dumps(game).lower() and "Pin-up" not in json.dumps(game)
    shown = {one["id"]: (one["name"], one["covered"], one["nobody"]) for one in game["left"]}
    assert shown["1"] == ("", True, True) and shown["2"] == ("Gore", False, False)
    # It still counts as one that hardly anyone has, but nobody can look it up.
    assert summary["games"]["1"] == {"left": ["2", "3"], "nobody": ["1", "3"], "addon": []}
    assert game["guides"] == []


def test_guides_that_are_something_else_are_left_out(internet, run, monkeypatch):
    # Steam ignoring the filters is what this is about, so nothing is filtered here.
    monkeypatch.setattr(Internet, "guides_for", lambda self, appid: self.guides)
    internet.guides = [
        guide(1, file_type=0),
        guide(2, banned=True),
        guide(3, result=9),
        guide(4, appid=2),
        guide("4&x=1"),
        guide(5, "  Two \n lines &amp; more "),
        *(guide(n) for n in range(6, 12)),
    ]
    assert [(one["id"], one["title"]) for one in run()[2]["guides"]][:2] == [
        ("5", "Two lines & more"),
        ("6", "Every achievement"),
    ]


def details(storage, appid, addons):
    notes = {"version": pipeline.STATE_VERSION, "details": {str(appid): {"addons": addons}}}
    storage.write_state("library", notes)


def test_a_dlc_named_in_the_description_is_pointed_out(internet, run, storage):
    details(storage, 1, [900, 901])
    internet.owned_items = [
        raw_item(900, "Paper Trains: Night Mail", type=4),
        raw_item(901, "Paper Trains - Soundtrack", type=4),
    ]
    internet.names[1] = {
        1: ("Late", "Finish Night Mail."),
        2: ("Early", "Send the night mail."),
        3: ("Loud", "Play the Soundtrack."),
    }
    result, summary, game = run()
    assert [one["addon"] for one in game["left"]] == [
        {"appid": 900, "name": "Paper Trains: Night Mail"},
        None,
        None,
    ]
    assert summary["games"]["1"]["addon"] == ["1"]


@pytest.mark.parametrize(
    "title, addon, text, found",
    [
        ("Rain™", "Rain: Downpour", "Survive in Downpour", True),
        ("Rain", "Rainfall", "See the Rainfall", True),
        ("Rain", "Rainfall", "See the fall", False),
        ("Rain", "Rain DLC", "Buy the DLC", False),
        ("Rain", "Rain", "It rains. Rain", False),
        ("C++ (2020)", "C++ (2020) Night+", "Win at Night+ now", True),
        ("Rain", "Rain - Winter", "Winters are long", False),
        ("Rain", "Rain: Downpour Expansion Pack", "Survive in Downpour", True),
        ("Rain’s End", "Rain's End: Miner's Way", "Walk the Miner’s Way", True),
        ("Rain", "Rain: Downpour DLC", "Survive in Downpour", True),
        ("Rain", "Rain: Naked Night", "Survive the Naked Night", False),
    ],
)
def test_when_a_dlc_counts_as_named(title, addon, text, found):
    assert bool(left.addon_named_in(text, title, [item(9, addon, type=4)])) is found


def test_a_dlc_noted_later_is_looked_for_the_next_night(internet, run, storage):
    run()
    details(storage, 1, [900])
    internet.owned_items = [raw_item(900, "Paper Trains: Night Mail", type=4)]
    internet.names[1] = {1: ("Late", "Finish Night Mail.")}
    assert run(NOW + DAY)[2]["left"][0]["addon"]
    run(NOW + 2 * DAY)
    assert asked(internet, 1) == 2


def test_a_long_list_of_dlc_is_cut_short(internet, run, storage):
    details(storage, 1, list(range(900, 1300)))
    run()
    assert sum("GetItems" in url for url in internet.asked) == 2


def test_a_game_is_asked_about_again_only_when_it_could_have_changed(internet, run, storage):
    run()
    run(NOW + DAY)
    assert (asked(internet, 1), asked(internet, 2)) == (1, 1)
    storage.publish("library", {"games": [listed(1, "Paper Trains", 2, 4), listed(2, "Harbour Lights", 4, 5)]})
    internet.unlocked[1] = (2, 4)
    assert [one["id"] for one in run(NOW + 2 * DAY)[2]["left"]] == ["2", "3"]
    assert (asked(internet, 1), asked(internet, 2)) == (2, 1)
    run(NOW + (config.LEFT_REFRESH_DAYS + 3) * DAY)
    assert (asked(internet, 1), asked(internet, 2)) == (3, 2)


@pytest.mark.parametrize("part", ["GetGlobalAchievementPercentages", "QueryFiles"])
def test_a_missing_part_does_not_cost_the_list_and_is_tried_again_in_a_week(internet, run, part):
    internet.down = {part}
    assert len(run()[2]["left"]) == 3
    internet.down = set()
    run(NOW + 6 * DAY)
    assert asked(internet, 1) == 1
    game = run(NOW + 7 * DAY)[2]
    assert game["guides"] and game["left"][0]["share"]


def test_a_part_that_goes_missing_later_is_kept_from_last_time(internet, run, storage):
    details(storage, 1, [900])
    internet.owned_items = [raw_item(900, "Paper Trains: Night Mail", type=4)]
    internet.names[1] = {1: ("Late", "Finish Night Mail.")}
    before = run()[2]
    internet.down = {"GetGlobalAchievementPercentages", "QueryFiles", "GetItems"}
    result, summary, game = run(NOW + (config.LEFT_REFRESH_DAYS + 1) * DAY)
    assert game["checked"] != before["checked"]
    assert (game["left"], game["guides"]) == (before["left"], before["guides"])
    assert summary["games"]["1"] == {"left": ["1", "2", "3"], "nobody": ["3"], "addon": ["1"]}


def test_a_dlc_stays_known_when_the_store_page_goes(internet, run, storage):
    details(storage, 1, [900])
    internet.owned_items = [raw_item(900, "Paper Trains: Night Mail", type=4)]
    internet.names[1] = {1: ("Late", "Finish Night Mail.")}
    run()
    storage.write_state("library", {"version": pipeline.STATE_VERSION, "details": {"1": {"missing": True}}})
    later = NOW + (config.LEFT_REFRESH_DAYS + 1) * DAY
    assert run(later)[1]["games"]["1"]["addon"] == ["1"]
    # The words are read again each time, not copied.
    internet.names[1] = {2: ("Later", "Finish Night Mail.")}
    assert run(later * 2 - NOW)[1]["games"]["1"]["addon"] == ["2"]


# Either the game has gone as well, or its page has stopped listing the DLC.
@pytest.mark.parametrize("page", [{"missing": True}, {"addons": [901]}])
def test_a_dlc_stays_known_when_steam_drops_it_too(internet, run, storage, page):
    details(storage, 1, [900, 901])
    night, day = (raw_item(n, f"Paper Trains: {name}", type=4) for n, name in ((900, "Night Mail"), (901, "Day Trip")))
    internet.owned_items = [night, day]
    internet.names[1] = {1: ("Late", "Finish Night Mail."), 2: ("Early", "Finish Day Trip.")}
    before = {one["id"]: one["addon"] for one in run()[2]["left"]}
    storage.write_state("library", {"version": pipeline.STATE_VERSION, "details": {"1": page}})
    internet.owned_items = [day]
    # Twice, because the second time can only go by what the first one kept.
    for month in (1, 2):
        result, summary, game = run(NOW + month * (config.LEFT_REFRESH_DAYS + 1) * DAY)
        assert {one["id"]: one["addon"] for one in game["left"]} == before
        assert summary["games"]["1"]["addon"] == ["1", "2"]
    # It's still the words that decide.
    internet.names[1] = {2: ("Early", "Finish Day Trip."), 3: ("Last", "Finish Night Mail.")}
    assert run(NOW + 4 * config.LEFT_REFRESH_DAYS * DAY)[1]["games"]["1"]["addon"] == ["2", "3"]


def test_a_fix_reaches_every_game_the_next_night(internet, run, monkeypatch):
    run()
    monkeypatch.setattr(left, "LOOK_UP_VERSION", left.LOOK_UP_VERSION + 1)
    assert run(NOW + DAY)[0]["games"] == 2
    assert run(NOW + 2 * DAY)[0]["games"] == 0


def test_a_failure_keeps_the_last_file(internet, run):
    run()
    internet.down = {"GetPlayerAchievements"}
    result, summary, game = run(NOW + 40 * DAY)
    assert result["games"] == 0 and game["checked"] == NOW and summary["games"]["1"]["nobody"] == ["3"]


@pytest.mark.parametrize("trouble", [steam.LibraryError("private"), TypeError("SECRET"), web.FetchError("503")])
def test_one_troublesome_game_goes_to_the_back(internet, run, monkeypatch, capsys, trouble):
    real = steam.achievements_left

    def achievements_left(key, steam_id, appid):
        order.append(appid)
        if appid == 2:
            raise trouble
        return real(key, steam_id, appid)

    monkeypatch.setattr(steam, "achievements_left", achievements_left)
    order = []
    result, summary, game = run()
    # The closest to finished came first. It isn't waiting any more, because it was tried.
    assert (order, result["games"], summary["pending"], len(game["left"])) == ([2, 1], 1, 0, 3)
    assert "SECRET" not in capsys.readouterr().out
    order.clear()
    run(NOW + (config.LEFT_REFRESH_DAYS + 1) * DAY)
    assert order == [1, 2]


def test_ten_failures_in_a_row_stop_the_run(internet, run, storage):
    storage.publish("library", {"games": [listed(n, f"Game {n}", 1, 2) for n in range(1, 31)]})
    internet.down = {"GetPlayerAchievements"}
    assert run()[1]["pending"] == 20
    assert sum("GetPlayerAchievements" in url for url in internet.asked) == 10


def test_the_closest_to_finished_come_first_and_the_rest_wait(internet, run, monkeypatch):
    monkeypatch.setattr(config, "LEFT_PER_RUN", 1)
    result, summary, game = run()
    assert (result["pending"], summary["pending"], game) == (1, 1, None)
    assert run(NOW + DAY)[0]["pending"] == 0


def test_the_job_stops_before_its_time_runs_out(internet, run):
    ticks = iter([0, 0, config.LEFT_SECONDS + 1])
    assert run(clock=lambda: next(ticks))[0]["pending"] == 1


def test_a_finished_game_loses_its_file(internet, run, storage):
    run()
    storage.publish("library", {"games": [listed(2, "Harbour Lights", 4, 5)]})
    result, summary, game = run(NOW + DAY)
    assert game is None and list(summary["games"]) == ["2"]
    assert storage.left() == {2}


def test_nothing_is_deleted_when_the_library_is_empty(internet, run, storage):
    run()
    storage.publish("library", {"games": []})
    assert run(NOW + DAY)[2] is not None
    assert run(NOW + DAY, key=None)[0] == {"games": 0}


def test_the_steam_key_never_reaches_the_website(internet, run, storage):
    result, summary, game = run(key="SECRETKEY")
    assert "SECRETKEY" not in str([summary, game, storage.read_state("left")])
