import copy

import pytest
from samples import JPEG, NOW, Internet, cover_address, epic_game, feed, giveaway_item, raw_details, raw_item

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


def test_a_board_that_was_overruled_does_not_bring_back_a_picture_you_hid(internet, run, storage):
    lone = {"rating": "14", "descriptors": "Violência\r\nConteúdo sexual"}
    internet.store_pages[10]["ratings"] = {"dejus": lone}
    game = run()["newOnSteam"][0]
    assert (game["cover"], game["tileReason"]) == (None, "mature")
    internet.store_pages[10]["ratings"]["esrb"] = {"rating": "t", "descriptors": "Violence"}
    assert run(NOW + 25 * HOUR)["newOnSteam"][0]["cover"]
    storage.client.put_object(Bucket="state", Key="hidden/steam-10", Body=b"")
    game = run(NOW + 50 * HOUR)["newOnSteam"][0]
    assert (game["cover"], game["tileReason"]) == (None, "hidden")


def test_notes_from_before_a_rule_changed_are_judged_by_the_new_one(internet, run, monkeypatch):
    """The store page isn't asked for again, so covers come back on the first run."""
    internet.store_pages[10]["ratings"] = {
        "dejus": {"rating": "14", "descriptors": "Violência\r\nConteúdo sexual"},
        "esrb": {"rating": "t", "descriptors": "Violence"},
    }
    with monkeypatch.context() as before:
        before.setattr(config, "BROAD_BOARDS", frozenset())
        assert run()["newOnSteam"][0]["cover"] is None
    internet.down = {"appdetails"}
    assert run(NOW + HOUR)["newOnSteam"][0]["cover"]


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


def test_games_that_always_fail_do_not_hold_up_the_others(internet, run):
    internet.newest = [raw_item(n, f"Game {n}") for n in range(1, 11)]
    internet.store_pages = {n: raw_details(n, f"Game {n}") for n in range(1, 11)}
    internet.down = {f"appids={n}&" for n in range(1, 6)}
    run()
    assert sum(bool(game["cover"]) for game in run(NOW + 6 * HOUR)["newOnSteam"]) == 5


def test_giving_up_on_covers_when_steams_picture_servers_are_down(internet, run):
    internet.newest = [raw_item(n, f"Game {n}") for n in range(1, 21)]
    internet.store_pages = {n: raw_details(n, f"Game {n}") for n in range(1, 21)}
    internet.down = {"steamstatic"}
    assert len(run()["newOnSteam"]) == 20
    assert sum("steamstatic" in url for url in internet.asked) == 5


def test_missing_covers_do_not_hold_up_the_others(internet, run, monkeypatch):
    internet.newest = [raw_item(n, f"Game {n}") for n in range(1, 11)]
    internet.store_pages = {n: raw_details(n, f"Game {n}") for n in range(1, 11)}
    fetch = covers.fetch

    def fetch_(address, appid):
        if appid <= 6:
            raise web.FetchError("answered 404", 404)
        return fetch(address, appid)

    monkeypatch.setattr(covers, "fetch", fetch_)
    assert sum(bool(game["cover"]) for game in run()["newOnSteam"]) == 4


def test_each_stage_stops_before_its_time_runs_out(internet, storage):
    internet.store_pages = {n: raw_details(n) for n in range(1, 4)}
    ticks = iter([0, 0, config.DETAILS_SECONDS + 1])
    found = pipeline.refresh_details(
        [1, 2, 3], {}, NOW, pause=lambda seconds: None, clock=lambda: next(ticks)
    )
    assert list(found) == ["1"]
    ticks = iter([0, 0, config.COVERS_SECONDS + 1])
    store = pipeline.Covers(storage, set(), {}, clock=lambda: next(ticks))
    assert store.get(1, cover_address(1))[0]
    assert store.get(2, cover_address(2)) == (None, "error")


def test_mature_games_stay_out_when_the_label_lookup_fails(internet, run):
    adult = raw_details(10, content_descriptors={"ids": [3], "notes": None})
    mature = raw_details(11, "Night Shift", content_descriptors={"ids": [1], "notes": None})
    internet.newest = [raw_item(10), raw_item(11, "Night Shift")]
    internet.store_pages = {10: adult, 11: mature}
    internet.down = {"GetItems"}
    games = run()["newOnSteam"]
    assert [(game["title"], game["tileReason"], game["description"]) for game in games] == [
        ("Night Shift", "mature", "")
    ]


def test_an_earlier_warning_is_remembered_when_the_label_lookup_fails(internet, run):
    internet.newest = [raw_item(10, content_descriptorids=[5])]
    internet.down = {"GetItems"}
    assert run()["newOnSteam"][0]["tileReason"] == "unclear"


def test_a_description_needs_the_same_proof_as_a_picture(internet, run):
    internet.down = {"appdetails"}
    assert run()["newOnSteam"][0]["description"] == ""


def test_a_mature_game_loses_its_cover_even_if_the_other_list_still_names_it(internet, run, storage):
    cover = run()["newOnSteam"][0]["cover"]
    storage.publish("library", {"games": [{"cover": cover, "pictureKey": "steam-10"}]})
    internet.newest[0]["content_descriptorids"] = [1]
    run(NOW + 6 * HOUR)
    assert not storage.covers()


def test_a_game_newly_marked_mature_without_a_reason_loses_its_cover_everywhere(internet, run, storage):
    cover = run()["newOnSteam"][0]["cover"]
    storage.publish("library", {"games": [{"cover": cover, "pictureKey": "steam-10"}]})
    internet.newest[0]["content_descriptorids"] = [5]
    game = run(NOW + 6 * HOUR)["newOnSteam"][0]
    assert (game["cover"], game["tileReason"], game["description"]) == (None, "unclear", "")
    assert not storage.covers()


def test_a_cover_in_the_other_list_is_kept(internet, run, storage):
    cover = run()["newOnSteam"][0]["cover"]
    storage.publish("library", {"games": [{"cover": cover, "pictureKey": "steam-10"}]})
    internet.newest = []
    run(NOW + 6 * HOUR)
    assert list(storage.covers()) == [cover.removeprefix("covers/")]


def test_a_new_cover_on_steam_is_fetched_and_checked_again(internet, run):
    first = run()["newOnSteam"][0]["cover"]
    internet.store_pages[10]["header_image"] = cover_address(10) + "2"
    internet.cover = JPEG + b"new"
    second = run(NOW + 30 * HOUR)["newOnSteam"][0]["cover"]
    assert second and second != first


def test_adding_a_picture_check_sends_saved_covers_through_it(internet, run, storage, monkeypatch):
    assert run()["newOnSteam"][0]["cover"]
    monkeypatch.setattr(covers, "PICTURE_CHECKS", [lambda data, appid: False])
    assert run(NOW + 6 * HOUR)["newOnSteam"][0]["cover"] is None
    assert not storage.covers()


def test_an_adult_offer_from_another_store_is_not_listed(internet, run):
    internet.epic = [epic_game("Hentai Trains")]
    internet.itad = [
        {
            "shop": {"id": 35, "name": "GOG"},
            "url": "https://itad.link/abc/",
            "isMature": True,
            "publish": "2026-12-28T10:00:00+00:00",
            "expiry": "2026-12-31T10:00:00+00:00",
            "games": [{"id": "g1", "title": "Harbour Lights", "mature": False}],
        }
    ]
    assert run(itad_key="KEY")["giveaways"] == []


def test_a_post_without_an_end_date_is_dropped_after_three_days(internet, run):
    internet.posts = feed(
        ("Mon, 28 Dec 2026 12:00:00 +0000", '<a href="https://www.gog.com/en/game/paper_trains">x</a>')
    )
    assert len(run()["giveaways"]) == 1
    internet.down = {"/rss/"}
    assert run(NOW + 60 * HOUR)["giveaways"] == []


def test_tag_names_are_remembered_when_steam_will_not_give_them(internet, run):
    run()
    internet.down = {"GetTagList"}
    assert run(NOW + 6 * HOUR)["newOnSteam"][0]["cover"]


def test_a_fault_in_one_source_is_logged_without_its_message(internet, run, monkeypatch, capsys):
    def broken(now):
        raise ValueError("SECRET")

    monkeypatch.setattr(pipeline.stores, "epic", broken)
    run()
    printed = capsys.readouterr().out
    assert "epic: ValueError" in printed and "SECRET" not in printed


def test_browsers_do_not_keep_old_lists_or_share_covers(internet, run, storage):
    cover = run()["newOnSteam"][0]["cover"]
    kept = lambda key: storage.client.head_object(Bucket="web", Key=key)["CacheControl"]
    assert kept("data/games.json") == "no-store"
    assert kept(cover) == "private, max-age=3600"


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
