import copy

import pytest
from samples import NOW, epic_game, feed

from portal import stores, web

RECENT = "Mon, 28 Dec 2026 12:00:00 +0000"


@pytest.fixture
def epic(monkeypatch):
    def set_(*elements):
        answer = {"data": {"Catalog": {"searchStore": {"elements": list(elements)}}}}
        monkeypatch.setattr(web, "get_json", lambda *args, **options: answer)
        return stores.epic(NOW)

    return set_


def test_epic_lists_what_is_free_now(epic):
    found = epic(epic_game("Paper Trains"))
    assert [(offer["title"], offer["url"]) for offer in found] == [
        ("Paper Trains", "https://store.epicgames.com/en-US/p/paper-trains")
    ]
    assert found[0]["starts"] < NOW < found[0]["ends"]


def test_epic_leaves_out_what_is_not_free_now(epic):
    later = epic_game("Later", start="2027-01-01T00:00:00Z", end="2027-01-02T00:00:00Z")
    over = epic_game("Over", start="2026-12-01T00:00:00Z", end="2026-12-02T00:00:00Z")
    sale = epic_game("Half price")
    sale["promotions"]["promotionalOffers"][0]["promotionalOffers"][0]["discountSetting"][
        "discountPercentage"
    ] = 50
    coming = epic_game("Mystery Game 14")
    coming["promotions"] = {
        "promotionalOffers": [],
        "upcomingPromotionalOffers": coming["promotions"]["promotionalOffers"],
    }
    nothing = {**epic_game("No promotion"), "promotions": None}
    assert epic(later, over, sale, coming, nothing) == []


def test_epic_addresses(epic):
    bundle = epic_game("Bundle", slug="big-box")
    bundle["categories"].append({"path": "bundles"})
    old_style = {**epic_game("Old"), "productSlug": "old-game/home"}
    odd = epic_game("Odd", slug="../../evil?x=1")
    empty = {**epic_game("Empty"), "productSlug": "[]", "offerMappings": [], "catalogNs": {"mappings": None}}
    assert [offer["url"] for offer in epic(bundle, old_style, odd, empty)] == [
        "https://store.epicgames.com/en-US/bundles/big-box",
        "https://store.epicgames.com/en-US/p/old-game",
        "https://store.epicgames.com/en-US/free-games",
        "https://store.epicgames.com/en-US/free-games",
    ]


@pytest.mark.parametrize("answer", [{}, [], {"data": None}, {"data": {"Catalog": {"searchStore": {"elements": []}}}}])
def test_an_epic_answer_that_changed_shape_is_a_failure(monkeypatch, answer):
    monkeypatch.setattr(web, "get_json", lambda *args, **options: answer)
    with pytest.raises(web.FetchError):
        stores.epic(NOW)


def link(address, wrapped=True):
    if wrapped:
        address = f"https://steamcommunity.com/linkfilter/?u={address}"
    return f'<a href="{address}">Get it</a>'


def test_gog_links_are_found_in_group_posts():
    body = feed(
        (
            RECENT,
            link("https%3A%2F%2Fwww.gog.com%2Fen%2Fgame%2Fpaper_trains")
            + link("https://store.steampowered.com/app/10/Paper_Trains/", wrapped=False)
            + link("https://www.gog.com/game/paper_trains#giveaway", wrapped=False),
        )
    )
    found = stores.parse_posts(body, NOW)
    assert [(offer["title"], offer["url"], offer["linked"]) for offer in found] == [
        ("Paper Trains", "https://www.gog.com/en/game/paper_trains", [10])
    ]
    assert found[0]["ends"] == 0 and found[0]["posted"] < NOW


def test_other_links_in_group_posts_are_ignored():
    body = feed(
        (
            RECENT,
            link("https://www.gog.com.example.com/en/game/fake", wrapped=False)
            + link("http://www.gog.com/en/game/plain_http", wrapped=False)
            + link("https://www.gog.com/en/games", wrapped=False)
            + link("https://example.com/?u=https://www.gog.com/en/game/fake", wrapped=False)
            + link("javascript:alert(1)", wrapped=False)
            + link("https://[broken", wrapped=False),
        )
    )
    assert stores.parse_posts(body, NOW) == []


def test_old_undated_and_future_posts_are_ignored():
    post = link("https://www.gog.com/en/game/paper_trains", wrapped=False)
    body = feed(
        ("Mon, 21 Dec 2026 12:00:00 +0000", post),
        ("Thu, 31 Dec 2026 12:00:00 +0000", post),
        ("soon", post),
        ("", post),
    )
    assert stores.parse_posts(body, NOW) == []


@pytest.mark.parametrize("body", [b"", b"<html>", b"<rss></rss>", b'<!DOCTYPE x [<!ENTITY a "b">]><rss/>'])
def test_a_feed_that_cannot_be_read_is_a_failure(body):
    with pytest.raises(web.FetchError):
        stores.parse_posts(body, NOW)


def test_one_group_is_enough_for_gog(monkeypatch):
    post = feed((RECENT, link("https://www.gog.com/en/game/paper_trains", wrapped=False)))

    def get_bytes(url, **options):
        if "GrabFreeGames" in url:
            raise web.FetchError("down")
        return post

    monkeypatch.setattr(web, "get_bytes", get_bytes)
    assert len(stores.gog(NOW)) == 1

    def all_down(url, **options):
        raise web.FetchError("down")

    monkeypatch.setattr(web, "get_bytes", all_down)
    with pytest.raises(web.FetchError):
        stores.gog(NOW)


GIVEAWAY = {
    "id": 1,
    "title": "Paper Trains is free",
    "shop": {"id": 35, "name": "GOG"},
    "url": "https://itad.link/abc/",
    "isMature": False,
    "publish": "2026-12-28T10:00:00+00:00",
    "expiry": "2026-12-31T10:00:00+00:00",
    "games": [{"id": "g1", "title": "Paper Trains", "mature": False}],
}


@pytest.fixture
def itad(monkeypatch):
    sent = []

    def set_(*giveaways, ids=None):
        def get_json(url, params=None, *, data=None, headers=None):
            sent.append((url, params, headers))
            return copy.deepcopy((ids or {}) if "lookup" in url else list(giveaways))

        monkeypatch.setattr(web, "get_json", get_json)
        return stores.itad(NOW, "KEY")

    set_.sent = sent
    return set_


def test_isthereanydeal_gives_gog_and_amazon(itad):
    amazon = {
        **GIVEAWAY,
        "shop": {"id": 99, "name": "Amazon Games"},
        "games": [{"id": "g2", "title": "Harbour Lights", "mature": False}],
    }
    found = itad(GIVEAWAY, amazon, ids={"g1": ["app/10"], "g2": None})
    assert [(o["store"], o["title"], o["linked"], o["prime"], o["adult"]) for o in found] == [
        ("gog", "Paper Trains", [10], False, False),
        ("amazon", "Harbour Lights", [], True, False),
    ]
    assert all("KEY" not in url and "KEY" not in str(params) for url, params, _ in itad.sent)


def test_isthereanydeal_leaves_out_other_shops_and_finished_offers(itad):
    assert (
        itad(
            {**GIVEAWAY, "shop": {"id": 61, "name": "Steam"}},
            {**GIVEAWAY, "shop": None},
            {**GIVEAWAY, "expiry": "2026-12-01T00:00:00+00:00"},
            {**GIVEAWAY, "url": "javascript:alert(1)"},
        )
        == []
    )


def test_isthereanydeal_marks_anything_it_does_not_call_clean(itad):
    unmarked = {key: value for key, value in GIVEAWAY.items() if key != "isMature"}
    mature = {**GIVEAWAY, "games": [{"id": "g1", "title": "Paper Trains", "mature": True}]}
    assert [offer["adult"] for offer in itad(unmarked, mature)] == [True, True]
