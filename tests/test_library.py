import pytest
from samples import NOW, Internet, raw_details, raw_item

from portal import config, library, web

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
    internet.owned_items[0]["content_descriptorids"] = [2, 5]
    game = run()["games"][0]
    assert (game["cover"], game["tileReason"]) == (None, "mature")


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
    assert storage.covers() == set()
