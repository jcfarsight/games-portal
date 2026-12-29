import pytest
from samples import JPEG, cover_address

from portal import config, covers, web


@pytest.fixture
def picture(monkeypatch):
    def set_(data):
        monkeypatch.setattr(web, "get_bytes", lambda url, **options: data)

    set_(JPEG)
    return set_


@pytest.mark.parametrize(
    "address, fine",
    [
        (cover_address(10), True),
        ("https://cdn.akamai.steamstatic.com/steam/apps/10/header.jpg", True),
        ("https://shared.akamai.steamstatic.com/store_item_assets/steam/apps/10/" + "a" * 40 + "/header.jpg?t=2", True),
        ("https://shared.akamai.steamstatic.com/store_item_assets/steam/apps/10/header_schinese.jpg", True),
        (cover_address(11), False),
        (cover_address(100), False),
        ("https://shared.akamai.steamstatic.com/store_item_assets/steam/apps/10/ss_1.jpg", False),
        ("https://shared.akamai.steamstatic.com/store_item_assets/steam/apps/11/../10/header.jpg", False),
        ("https://example.com/steam/apps/10/header.jpg", False),
        ("https://store.steampowered.com/steam/apps/10/header.jpg", False),
        ("http://cdn.akamai.steamstatic.com/steam/apps/10/header.jpg", False),
        ("", False),
    ],
)
def test_only_this_games_own_store_cover_is_used(address, fine):
    assert covers.is_cover_address(address, 10) is fine


def test_a_cover_is_named_after_its_contents(picture):
    name, data, content_type = covers.fetch(cover_address(10), 10)
    assert name.startswith("10-") and name.endswith(".jpg") and len(name) == len("10-.jpg") + 16
    assert (data, content_type) == (JPEG, "image/jpeg")


@pytest.mark.parametrize("data", [b"", b"<svg onload='x'/>", b"<html>", b"GIF89a"])
def test_anything_but_a_plain_picture_is_refused(picture, data):
    picture(data)
    with pytest.raises(covers.CoverRefused):
        covers.fetch(cover_address(10), 10)


def test_a_huge_picture_is_refused(monkeypatch):
    limits = []
    monkeypatch.setattr(web, "get_bytes", lambda url, max_bytes: limits.append(max_bytes) or JPEG)
    covers.fetch(cover_address(10), 10)
    assert limits == [config.MAX_COVER_BYTES]


def test_a_later_picture_check_can_refuse(picture, monkeypatch):
    seen = []
    monkeypatch.setattr(covers, "PICTURE_CHECKS", [lambda data, appid: seen.append(appid) or True])
    covers.fetch(cover_address(10), 10)
    assert seen == [10]
    for answer in (False, None, "yes"):
        monkeypatch.setattr(covers, "PICTURE_CHECKS", [lambda data, appid: answer])
        with pytest.raises(covers.CoverRefused):
            covers.fetch(cover_address(10), 10)
