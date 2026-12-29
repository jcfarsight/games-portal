import copy

import pytest
from samples import JPEG, NOW, Internet, epic_game, feed, giveaway_item, raw_details, raw_item

from portal import config, covers, pipeline, web

HOUR = 3600


@pytest.fixture
def internet(monkeypatch):
    fake = Internet()
    fake.newest = [raw_item(10, "Paper Trains")]
    fake.store_pages = {10: raw_details(10, "Paper Trains")}
    monkeypatch.setattr(web, "get_bytes", fake.get_bytes)
    return fake


@pytest.fixture
def run(storage):
    def run_(now=NOW, **options):
        pipeline.run(storage, now, pause=lambda seconds: None, **options)
        return storage.read_published("games")

    return run_


def test_a_clean_new_game_is_published_with_our_own_copy_of_its_cover(internet, run, storage):
    game = run()["newOnSteam"][0]
    assert game["title"] == "Paper Trains"
    assert game["cover"].startswith("covers/10-")
    assert game["tileReason"] == ""
    assert (game["singlePlayer"], game["achievements"]) == (True, True)
    assert game["tags"] == ["Casual", "Puzzle"]
    assert [(line["board"], line["rating"]) for line in game["ratings"]] == [
        ("New Zealand", "G"),
        ("Europe (PEGI)", "3"),
    ]
    saved = storage.client.get_object(Bucket="web", Key=game["cover"])
    assert (saved["Body"].read(), saved["ContentType"]) == (JPEG, "image/jpeg")


def test_nothing_published_ever_points_at_someone_elses_picture(internet, run):
    internet.epic = [epic_game("Paper Trains")]
    internet.search_results = [raw_item(10, "Paper Trains")]
    published = str(run())
    assert "steamstatic" not in published and ".jpg?" not in published


def test_a_mature_game_gets_a_name_and_ratings_but_no_picture_or_description(internet, run):
    internet.newest = [raw_item(10, content_descriptorids=[1])]
    game = run()["newOnSteam"][0]
    assert (game["cover"], game["tileReason"]) == (None, "mature")
    assert (game["description"], game["tags"]) == ("", [])
    assert game["ratings"]
    assert not any("steamstatic" in url for url in internet.asked)


def test_an_adult_game_is_not_listed_anywhere(internet, run):
    internet.newest = [raw_item(10, content_descriptorids=[3])]
    internet.on_sale = [giveaway_item(11, content_descriptorids=[4])]
    internet.epic = [epic_game("Adult Thing")]
    internet.search_results = [raw_item(12, "Adult Thing", content_descriptorids=[3])]
    published = run()
    assert (published["newOnSteam"], published["giveaways"]) == ([], [])


@pytest.mark.parametrize("part", ["GetItems", "appdetails", "steamstatic"])
def test_when_a_check_cannot_be_made_there_is_no_picture(internet, run, part):
    internet.down = {part}
    game = run()["newOnSteam"][0]
    assert game["title"] == "Paper Trains" and game["cover"] is None
    assert game["tileReason"] in ("unknown", "error")


def test_a_cover_is_taken_down_when_the_labels_change(internet, run, storage):
    assert run()["newOnSteam"][0]["cover"]
    internet.newest[0]["content_descriptorids"] = [1]
    assert run(NOW + 6 * HOUR)["newOnSteam"][0]["cover"] is None
    assert not storage.covers()


def test_store_pages_that_stop_answering_lose_their_pictures_in_the_end(internet, run):
    run()
    internet.down = {"appdetails"}
    internet.newest[0]["release"]["steam_release_date"] = NOW + 5 * 86400
    day = 24 * HOUR
    assert run(NOW + 6 * day)["newOnSteam"][0]["cover"]
    assert run(NOW + 8 * day)["newOnSteam"][0]["cover"] is None


def test_a_hidden_picture_stays_hidden(internet, run, storage):
    run()
    storage.client.put_object(Bucket="state", Key="hidden/steam-10", Body=b"")
    game = run(NOW + 6 * HOUR)["newOnSteam"][0]
    assert (game["cover"], game["tileReason"]) == (None, "hidden")
    assert not storage.covers()


def test_hiding_a_picture_while_a_run_is_going_still_counts(internet, run, storage, monkeypatch):
    save = storage.save_cover

    def save_then_hide(*args):
        save(*args)
        storage.client.put_object(Bucket="state", Key="hidden/steam-10", Body=b"")

    monkeypatch.setattr(storage, "save_cover", save_then_hide)
    game = run()["newOnSteam"][0]
    assert (game["cover"], game["tileReason"]) == (None, "hidden")
    assert not storage.covers()


def test_a_picture_is_fetched_once(internet, run):
    first = run()["newOnSteam"][0]["cover"]
    assert run(NOW + 6 * HOUR)["newOnSteam"][0]["cover"] == first
    assert sum("steamstatic" in url for url in internet.asked) == 1


def test_a_game_from_another_store_borrows_steams_labels(internet, run):
    internet.epic = [epic_game("Paper Trains")]
    internet.search_results = [raw_item(10, "Paper Trains"), raw_item(12, "Paper Trains 2")]
    game = run()["giveaways"][0]
    assert (game["store"], game["url"]) == (
        "epic",
        "https://store.epicgames.com/en-US/p/paper-trains",
    )
    assert game["cover"].startswith("covers/10-")
    assert game["pictureKey"] == "steam-10"


def test_a_game_with_no_certain_match_gets_a_tile(internet, run):
    internet.epic = [epic_game("Paper Trains Deluxe Edition")]
    internet.search_results = [raw_item(10, "Paper Trains")]
    game = run()["giveaways"][0]
    assert (game["title"], game["cover"], game["tileReason"]) == (
        "Paper Trains Deluxe Edition",
        None,
        "unknown",
    )
    assert game["singlePlayer"] is None


def test_one_broken_store_keeps_its_last_list_for_a_while(internet, run):
    internet.epic = [epic_game("Paper Trains", end="2027-01-20T00:00:00Z")]
    run()
    internet.down = {"epicgames"}
    published = run(NOW + 6 * HOUR)
    assert [game["store"] for game in published["giveaways"]] == ["epic"]
    status = {source["id"]: source for source in published["sources"]}
    assert (status["epic"]["ok"], status["epic"]["updated"]) == (False, NOW)
    assert status["steam_new"]["ok"] is True
    late = run(NOW + (config.SOURCE_MAX_AGE_HOURS + 1) * HOUR)
    assert late["giveaways"] == []


def test_an_offer_that_has_ended_goes_even_if_its_store_is_down(internet, run):
    internet.on_sale = [giveaway_item(11)]
    internet.epic = [epic_game("Paper Trains")]
    assert len(run()["giveaways"]) == 2
    internet.down = {"/Query/", "epicgames"}
    assert run(NOW + 48 * HOUR)["giveaways"] == []


def test_everything_down_still_publishes_something_honest(internet, run):
    internet.down = {"https://"}
    published = run()
    assert (published["giveaways"], published["newOnSteam"]) == ([], [])
    assert {source["ok"] for source in published["sources"]} == {False}


def test_the_same_giveaway_from_two_places_is_listed_once(internet, run):
    internet.posts = feed(
        ("Mon, 28 Dec 2026 12:00:00 +0000", '<a href="https://www.gog.com/en/game/paper_trains">x</a>')
    )
    internet.itad = [
        {
            "shop": {"id": 35, "name": "GOG"},
            "url": "https://itad.link/abc/",
            "isMature": False,
            "publish": "2026-12-28T10:00:00+00:00",
            "expiry": "2026-12-31T10:00:00+00:00",
            "games": [{"id": "g1", "title": "Paper Trains", "mature": False}],
        }
    ]
    internet.itad_ids = {"g1": ["app/10"]}
    games = run(itad_key="KEY")["giveaways"]
    assert [(game["store"], game["ends"] > 0) for game in games] == [("gog", True)]
    assert len(run()["giveaways"]) == 1
    assert "itad" not in {source["id"] for source in run()["sources"]}


def test_store_pages_are_asked_for_a_few_at_a_time(internet, run, monkeypatch):
    monkeypatch.setattr(config, "DETAILS_PER_RUN", 2)
    internet.newest = [raw_item(n, f"Game {n}") for n in range(1, 6)]
    internet.store_pages = {n: raw_details(n, f"Game {n}") for n in range(1, 6)}
    shown = [
        sum(bool(game["cover"]) for game in run(NOW + run_ * HOUR)["newOnSteam"]) for run_ in range(3)
    ]
    assert shown == [2, 4, 5]


def test_giving_up_when_the_store_blocks_us(internet, run):
    internet.newest = [raw_item(n, f"Game {n}") for n in range(1, 21)]
    internet.down = {"appdetails"}
    run()
    assert sum("appdetails" in url for url in internet.asked) == 5


def test_notes_from_another_version_are_ignored(internet, run, storage):
    storage.write_state("games", {"version": 0, "details": "nonsense"})
    assert run()["newOnSteam"][0]["cover"]
    notes = copy.deepcopy(storage.read_state("games"))
    notes["details"]["10"]["surprise"] = 1
    storage.write_state("games", notes)
    assert run(NOW + HOUR)["newOnSteam"][0]["cover"] is None


def test_a_later_picture_check_applies_before_anything_is_saved(internet, run, storage, monkeypatch):
    monkeypatch.setattr(covers, "PICTURE_CHECKS", [lambda data, appid: False])
    game = run()["newOnSteam"][0]
    assert (game["cover"], game["tileReason"]) == (None, "error")
    assert not storage.covers()


def test_a_cover_the_other_job_has_just_saved_is_left_alone(internet, run, storage, monkeypatch):
    storage.save_cover("99-0123456789abcdef.jpg", JPEG, "image/jpeg")
    run()
    assert "99-0123456789abcdef.jpg" in storage.covers()
    day_later = pipeline.time.time() + 2 * 86400
    monkeypatch.setattr(pipeline.time, "time", lambda: day_later)
    game = run(NOW + 6 * HOUR)["newOnSteam"][0]
    assert list(storage.covers()) == [game["cover"].removeprefix("covers/")]
