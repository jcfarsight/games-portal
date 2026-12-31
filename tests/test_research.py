"""The file of answers that the page sends to be saved."""

import copy
import json

import pytest
from samples import call, names

GOOD = {
    "checked": "2027-01-31",
    "hint": "Take the last train on the coast line, then wait at the end of it.",
    "broken": "maybe",
    "why": "Several players say it stopped working after the March 2024 update.",
    "addon": {"name": "Night Mail", "appid": 900},
    "sources": [{"title": "Every achievement", "url": "https://steamcommunity.com/sharedfiles/filedetails/?id=70"}],
}


def send(api, found):
    return call(api, "POST", "/api/research", {"games": {"10": {"ACH_1": found}}})


def saved(aws):
    return json.loads(aws.get_object(Bucket="web", Key="data/research.json")["Body"].read())


def test_answers_are_saved_as_they_were_sent(api, aws):
    assert send(api, GOOD) == (200, {"games": 1})
    assert saved(aws) == {"version": 1, "games": {"10": {"ACH_1": GOOD}}}


def test_looked_up_and_nothing_wrong_needs_no_source(api, aws):
    found = {"checked": "2027-01-31", "broken": "no", "addon": None}
    assert send(api, found)[0] == 200
    assert saved(aws)["games"]["10"]["ACH_1"] == found


def test_anything_else_in_the_file_is_left_out(api, aws):
    assert send(api, {**GOOD, "picture": "https://example.com/x.png", "html": "<b>"})[0] == 200
    assert saved(aws)["games"]["10"]["ACH_1"] == GOOD


def test_an_achievement_id_is_kept_exactly_as_steam_has_it(api, aws):
    assert call(api, "POST", "/api/research", {"games": {"10": {"ACH  LAST ": GOOD}}})[0] == 200
    assert list(saved(aws)["games"]["10"]) == ["ACH  LAST "]


def test_a_game_with_thousands_of_achievements_fits(api, aws):
    found = {str(n): {"checked": "2027-01-31", "broken": "no"} for n in range(5000)}
    assert call(api, "POST", "/api/research", {"games": {"10": found}}) == (200, {"games": 1})


def without(*names):
    return {name: value for name, value in GOOD.items() if name not in names}


def with_source(url):
    found = copy.deepcopy(GOOD)
    found["sources"][0]["url"] = url
    return found


@pytest.mark.parametrize(
    "found, complaint",
    [
        (without("checked"), "day"),
        ({**GOOD, "checked": "2027-02-31"}, "day"),
        ({**GOOD, "checked": 20270131}, "day"),
        ({**GOOD, "broken": "probably"}, "yes, maybe or no"),
        ({**GOOD, "broken": ["yes"]}, "yes, maybe or no"),
        (without("why"), "reason"),
        ({**without("why"), "broken": "yes"}, "reason"),
        ({"checked": "2027-01-31", "broken": "yes", "why": "It stopped working."}, "sources"),
        ({"checked": "2027-01-31", "broken": "maybe", "why": "It stopped working."}, "sources"),
        ({"checked": "2027-01-31", "why": "It stopped working."}, "whether it's broken"),
        (without("sources"), "sources"),
        ({"checked": "2027-01-31", "hint": "Wait."}, "sources"),
        ({"checked": "2027-01-31", "addon": {"name": "Night Mail"}}, "sources"),
        ({**GOOD, "sources": []}, "sources"),
        ({**GOOD, "sources": ["https://example.com/"]}, "source"),
        ({**GOOD, "hint": "x" * 601}, "600"),
        ({**GOOD, "hint": " "}, "text"),
        ({**GOOD, "hint": "\ud800"}, "character"),
        ({**GOOD, "addon": "Night Mail"}, "DLC"),
        ({**GOOD, "addon": {"name": "Night Mail", "appid": "900"}}, "DLC"),
        ({**GOOD, "addon": {"name": "Night Mail", "appid": True}}, "DLC"),
        (with_source("http://example.com/"), "https"),
        (with_source("javascript:alert(1)"), "https"),
        (with_source("https://user@example.com/"), "https"),
        (with_source("https://example.com:99999/"), "https"),
        (with_source("https://exam\nple.com/"), "https"),
        (with_source("https://[/"), "https"),
        (with_source("https://ex%zz.com/a"), "https"),
        (with_source("https://1.2.3.999/"), "https"),
        (with_source("https://example.com/\ud800"), "https"),
        (with_source(None), "https"),
        ("broken", "shape"),
        (None, "shape"),
    ],
)
def test_a_claim_without_its_grounds_is_refused_and_nothing_is_saved(api, aws, found, complaint):
    status, answer = send(api, found)
    assert status == 400 and complaint in answer["error"] and "ACH_1" in answer["error"]
    assert names(aws, "web") == []


@pytest.mark.parametrize(
    "body",
    ["", "[]", {}, {"games": None}, {"games": []}, {"games": {}}, {"games": {"0": {}}}, {"games": {"../x": {}}},
     {"games": {"10": []}}, {"games": {"10": {"": GOOD}}}, {"games": {"10": {"\ud800": GOOD}}},
     {"games": {"10": {str(n): GOOD for n in range(10001)}}}],
)  # fmt: skip
def test_an_odd_file_is_refused(api, aws, body):
    assert call(api, "POST", "/api/research", body)[0] == 400
    assert names(aws, "web") == []


def test_a_form_from_another_site_cannot_save_anything(api, aws):
    body = {"games": {"10": {"ACH_1": GOOD}}}
    assert call(api, "POST", "/api/research", body, content_type="text/plain")[0] == 400
    assert names(aws, "web") == []
