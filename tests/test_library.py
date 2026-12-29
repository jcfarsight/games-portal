import pytest
from samples import NOW, Internet, raw_details, raw_item

from portal import config, library, pipeline, steam, web

DAY = 86400


def owned(appid, name, played=0):
    return {
        "appid": appid,
        "name": name,
        "playtime_forever": 90,
        "rtime_last_played": played,
        "has_community_visible_stats": True,
    }


@pytest.fixture
def internet(monkeypatch):
    fake = Internet()
    fake.owned = [owned(1, "Almost There"), owned(2, "All Done"), owned(3, "No Achievements")]
    fake.unlocked = {1: (9, 10), 2: (5, 5)}
    fake.owned_items = [raw_item(1, "Almost There"), raw_item(2, "All Done")]
    fake.store_pages = {1: raw_details(1, "Almost There")}
    monkeypatch.setattr(web, "get_bytes", fake.get_bytes)
    return fake


@pytest.fixture
def run(storage):
    def run_(now=NOW, steam_key="KEY", steam_id="1"):
        library.run(storage, now, steam_key=steam_key, steam_id=steam_id, pause=lambda seconds: None)
        return storage.read_published("library")

    return run_


def asked(internet):
    return sum("GetPlayerAchievements" in url for url in internet.asked)


def test_only_unfinished_games_are_listed(internet, run):
    published = run()
    assert [(g["title"], g["unlocked"], g["total"], g["hours"]) for g in published["games"]] == [
        ("Almost There", 9, 10, 1.5)
    ]
    assert published["games"][0]["cover"].startswith("covers/1-")
    assert (published["message"], published["pending"]) == ("", 0)


def test_the_steam_key_and_id_never_reach_the_website(internet, run, storage):
    published = str(run(steam_key="SECRETKEY", steam_id="76561190000000000"))
    notes = str(storage.read_state("library"))
    for private in ("SECRETKEY", "76561190000000000"):
        assert private not in published and private not in notes


def test_a_mature_owned_game_gets_a_tile(internet, run):
    internet.owned_items[0]["content_descriptorids"] = [2, 1]
    game = run()["games"][0]
    assert (game["cover"], game["tileReason"]) == (None, "mature")


def test_a_violent_owned_game_shows_its_cover(internet, run):
    internet.owned_items[0]["content_descriptorids"] = [2, 5]
    assert run()["games"][0]["cover"]


def test_an_owned_game_marked_mature_without_a_reason_loses_its_cover_everywhere(internet, run, storage):
    cover = run()["games"][0]["cover"]
    storage.publish("games", {"newOnSteam": [{"cover": cover, "pictureKey": "steam-1"}]})
    internet.owned_items[0]["content_descriptorids"] = [5]
    game = run(NOW + DAY)["games"][0]
    assert (game["cover"], game["tileReason"]) == (None, "unclear")
    assert not storage.covers()


def test_a_game_that_left_the_store_is_listed_by_name(internet, run):
    internet.owned_items = []
    game = run()["games"][0]
    assert (game["title"], game["cover"], game["tileReason"]) == ("Almost There", None, "unknown")


def test_an_adult_owned_game_is_not_listed(internet, run):
    internet.owned_items[0]["content_descriptorids"] = [3]
    assert run()["games"] == []


def test_a_game_is_asked_about_again_only_when_it_could_have_changed(internet, run):
    run()
    assert asked(internet) == 3
    run(NOW + 2 * DAY)
    assert asked(internet) == 3
    internet.owned[0]["rtime_last_played"] = NOW + 2 * DAY
    internet.unlocked[1] = (10, 10)
    assert run(NOW + 3 * DAY)["games"] == []
    assert asked(internet) == 4
    run(NOW + (config.ACHIEVEMENTS_REFRESH_DAYS + 1) * DAY)
    assert asked(internet) == 6


def test_a_big_library_takes_several_nights(internet, run, monkeypatch):
    monkeypatch.setattr(config, "ACHIEVEMENTS_PER_RUN", 2)
    assert run()["pending"] == 1
    assert run(NOW + DAY)["pending"] == 0


def test_the_job_stops_before_its_time_runs_out(internet):
    ticks = iter([0, 0, config.ACHIEVEMENTS_SECONDS + 1])
    progress = library.refresh_progress(internet.owned, {}, NOW, "KEY", "1", clock=lambda: next(ticks))
    assert len(progress) == 1


def test_missing_keys_are_explained(internet, run):
    published = run(steam_key=None)
    assert "Steam key" in published["message"] and published["games"] == []
    assert internet.asked == []


def test_a_private_profile_is_explained_and_the_last_list_kept(internet, run):
    run()
    internet.owned = []
    published = run(NOW + DAY)
    assert "private" in published["message"]
    assert [game["title"] for game in published["games"]] == ["Almost There"]
    assert (published["generated"], published["checked"]) == (NOW, NOW + DAY)


def test_steam_being_down_keeps_the_last_list(internet, run):
    run()
    internet.down = {"GetOwnedGames"}
    published = run(NOW + DAY)
    assert published["message"] and len(published["games"]) == 1


def test_the_last_list_still_respects_a_newly_hidden_picture(internet, run, storage):
    run()
    storage.client.put_object(Bucket="state", Key="hidden/steam-1", Body=b"")
    internet.down = {"GetOwnedGames"}
    assert run(NOW + DAY)["games"][0]["cover"] is None
    assert not storage.covers()


def test_pictures_nobody_has_checked_for_a_week_are_dropped(internet, run, storage):
    run()
    assert run(NOW + 6 * DAY, steam_key=None)["games"][0]["cover"]
    game = run(NOW + 8 * DAY, steam_key=None)["games"][0]
    assert (game["cover"], game["tileReason"]) == (None, "unknown")
    assert not storage.covers()


def test_no_labels_means_no_new_list(internet, run):
    internet.down = {"GetItems"}
    published = run()
    assert published["games"] == [] and published["message"]


def test_one_private_game_does_not_stop_the_rest(internet, run, monkeypatch):
    real = steam.achievements

    def achievements(key, steam_id, appid):
        if appid == 2:
            raise steam.LibraryError(steam.PRIVATE)
        return real(key, steam_id, appid)

    monkeypatch.setattr(steam, "achievements", achievements)
    published = run()
    assert [game["title"] for game in published["games"]] == ["Almost There"]
    assert (published["message"], published["pending"]) == ("", 0)


def test_games_that_always_fail_do_not_hold_up_the_others(internet, run):
    # Games without this are asked about last.
    for game in internet.owned:
        game["has_community_visible_stats"] = False
    internet.owned += [owned(n, f"Broken {n}") for n in range(101, 112)]
    internet.down = {f"appid={n}" for n in range(101, 112)}
    assert run()["games"] == []
    assert asked(internet) == 10
    assert [game["title"] for game in run(NOW + DAY)["games"]] == ["Almost There"]


def test_recently_played_games_get_their_pictures_first(internet, run, monkeypatch):
    monkeypatch.setattr(config, "LIBRARY_DETAILS_PER_RUN", 1)
    internet.owned = [owned(1, "Almost There", NOW - 9 * DAY), owned(4, "Fresh", NOW - DAY)]
    internet.unlocked = {1: (9, 10), 4: (1, 10)}
    internet.owned_items.append(raw_item(4, "Fresh"))
    internet.store_pages[4] = raw_details(4, "Fresh")
    assert [(game["title"], bool(game["cover"])) for game in run()["games"]] == [
        ("Fresh", True),
        ("Almost There", False),
    ]


def test_ten_private_games_do_not_stop_the_rest(internet, run, monkeypatch):
    private = range(101, 113)
    internet.owned += [owned(n, f"Private {n}") for n in private]
    real = steam.achievements

    def achievements(key, steam_id, appid):
        if appid in private:
            raise steam.LibraryError(steam.PRIVATE)
        return real(key, steam_id, appid)

    monkeypatch.setattr(steam, "achievements", achievements)
    assert run()["pending"] == 0
    internet.owned[0]["rtime_last_played"] = NOW + DAY
    internet.unlocked[1] = (8, 10)
    assert run(NOW + 2 * DAY)["games"][0]["unlocked"] == 8


def test_a_warning_the_other_job_found_counts_here_too(internet, run, storage):
    assert run()["games"][0]["cover"]
    notes = storage.read_state("library")
    found = {**notes["details"]["1"], "checked": NOW + DAY // 2, "notes": "Contains nudity."}
    storage.write_state("games", {"version": pipeline.STATE_VERSION, "details": {"1": found}})
    game = run(NOW + DAY)["games"][0]
    assert (game["cover"], game["tileReason"]) == (None, "mature")
