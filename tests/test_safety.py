import dataclasses

import pytest
from samples import details, item

from portal import config, safety
from portal.safety import DROP, MATURE, PICTURE, TILE, UNKNOWN, Decision

TAG_NAMES = {597: "Casual", 1664: "Puzzle"}


def judge(found_item, found_details, tag_names=TAG_NAMES):
    return safety.judge(found_item, found_details, tag_names)


def test_a_clean_game_shows_its_picture():
    assert judge(item(), details()) == Decision(PICTURE)


@pytest.mark.parametrize("label", [3, 4])
def test_adult_games_are_never_listed(label):
    assert judge(item(content_descriptorids=[label]), details()).verdict == DROP
    assert (
        judge(item(), details(content_descriptors={"ids": [label], "notes": None})).verdict == DROP
    )


# 77 stands for a label Steam might add one day.
@pytest.mark.parametrize("label", [1, 2, 5, 77])
def test_any_other_mature_label_means_a_tile(label):
    assert judge(item(content_descriptorids=[label]), details()) == Decision(TILE, MATURE)
    assert judge(
        item(), details(content_descriptors={"ids": [label], "notes": None})
    ) == Decision(TILE, MATURE)


def test_labels_can_be_loosened_one_at_a_time(monkeypatch):
    monkeypatch.setattr(config, "PICTURE_LABELS", frozenset({config.VIOLENCE}))
    assert judge(item(content_descriptorids=[2]), details()).verdict == PICTURE
    assert judge(item(content_descriptorids=[2, 1]), details()).verdict == TILE
    assert judge(item(content_descriptorids=[77]), details()).verdict == TILE


def test_a_hentai_tag_is_never_listed():
    assert judge(item(tagids=[597, 9130]), details()).verdict == DROP


# Written out here, so that losing one from the settings is noticed.
@pytest.mark.parametrize(
    "tag", [6650, 12095, 40500, 4085, 24904, 5611, 65443, 9551, 31579, 4345, 5228, 4667]
)
def test_these_tags_mean_a_tile(tag):
    assert judge(item(tagids=[597, tag]), details()) == Decision(TILE, MATURE)


@pytest.mark.parametrize("name", ["NSFW", "Mature", "Sexual Content", "Nudity", "Hentai", "Adult Content"])
def test_a_tag_with_an_adult_name_means_a_tile_whatever_its_number(name):
    assert judge(item(tagids=[597, 1]), details(), {597: "Casual", 1: name}) == Decision(TILE, MATURE)


def test_no_picture_when_the_tag_names_are_unknown():
    assert judge(item(), details(), {}) == Decision(TILE, UNKNOWN)


@pytest.mark.parametrize(
    "title",
    [
        "HENTAI Puzzle",
        "Hentai: Puzzle",
        "ＨＥＮＴＡＩ Puzzle",
        "𝐇𝐞𝐧𝐭𝐚𝐢 Puzzle",
        "Hén\u200btai Puzzle",
        "Sex Simulator",
        "Porno Studio",
        "My NSFW Game",
        "Hentai_Girls",
        "Ѕех Quest",  # the first word is in Cyrillic letters
        "Sex-Quest",
        "Hentai™ Puzzle",
        "Sex™",
        "Hentai2",
        "Hentai3D",
        "Sexbot Factory",
        "Boobies!",
        "Ahegao Girls",
    ],
)
def test_adult_titles_are_never_listed(title):
    assert judge(item(name=title), details(name=title)).verdict == DROP


@pytest.mark.parametrize("title", ["Sussex Trains", "Sextant Voyage", "Middlesex Manor", "Essex Express"])
def test_ordinary_titles_with_unlucky_letters_are_fine(title):
    assert judge(item(name=title), details(name=title)).verdict == PICTURE


@pytest.mark.parametrize(
    "words",
    [
        "A sexy adventure.",
        "Meet the waifus!",
        "Contains fanservice and bikinis",
        "Undress the detectives",
        "For players 18+",
        "+18 only",
        "18 plus",
        "R-18",
        "an adult-only game",
        "for adults",
        "Mature content inside",
        "Suggestive themes",
        "topless beach",
        "new lingerie",
        "strip-poker night",
        "sex_scene",
        "lewd jokes",
        "ecchi",
        "nudist colony",
        "panties",
        "bondage",
        "horny",
        "yaoi",
        "Fan-service",
        "s\u0435xy",
        "エロゲー",
        "アダルトゲーム",
        "ヌード",
        "巨乳",
        "裸",
        "18禁",
        "成人向け",
        "成人游戏",
        "色情",
        "情色",
        "야한 게임",
        "성인용",
    ],
)
def test_adult_words_in_a_description_mean_a_tile(words):
    changed = item(basic_info={"short_description": words})
    assert judge(changed, details()) == Decision(TILE, MATURE)
    assert judge(item(), details(short_description=words)) == Decision(TILE, MATURE)
    notes = details(content_descriptors={"ids": [], "notes": words})
    assert judge(item(), notes) == Decision(TILE, MATURE)


@pytest.mark.parametrize("words", ["Tanks and trains", "Mature forests", "R 1800 engine", "Over 180 levels", "Strip mining", "Fun for adults and kids", "118+ levels"])
def test_ordinary_descriptions_are_fine(words):
    assert judge(item(basic_info={"short_description": words}), details()).verdict == PICTURE


def test_a_name_counts_wherever_it_is_found():
    for name in ("Busty Trains", "Trains of Seduction"):
        assert judge(item(name=name), details()) == Decision(TILE, MATURE)
        assert judge(item(), details(name=name)) == Decision(TILE, MATURE)


def test_an_adults_only_age_means_a_tile():
    for age in (17, 18, "18", "18+"):
        assert judge(item(), details(required_age=age)) == Decision(TILE, MATURE)
    assert judge(item(), details(required_age="12")).verdict == PICTURE


@pytest.mark.parametrize(
    "board, rating",
    [
        ("nzoflc", {"rating": "r18", "required_age": "18"}),
        ("nzoflc", {"rating": "r18"}),
        ("oflc", {"rating": "R18+", "required_age": ""}),
        ("oflc", {"rating": "x18+"}),
        ("oflc", {"rating": "rc"}),
        ("esrb", {"rating": "m"}),
        ("esrb", {"rating": "ao"}),
        ("pegi", {"rating": "18"}),
        ("cero", {"rating": "z"}),
        ("pegi", {"rating": "12", "required_age": "18"}),
        ("pegi", {"rating": "12", "required_age": "seventeen"}),
        ("pegi", {"rating": "12", "banned": "1"}),
        ("esrb", {"rating": "t", "descriptors": "Suggestive Themes"}),
        ("esrb", {"rating": "t", "descriptors": "Partial Nudity"}),
        ("esrb", {"rating": "t", "descriptors": "Partial Undress"}),
        ("steam_germany", {"rating": "12", "descriptors": "Sexuelle Andeutungen"}),
        ("steam_germany", {"rating": "12", "descriptors": "Nacktheit"}),
        ("dejus", {"rating": "14", "rating_generated": "1", "descriptors": "Erotismo"}),
        ("dejus", {"rating": "14", "descriptors": "Pornografia"}),
        ("cero", {"rating": "c", "descriptors": "セクシャル"}),
        ("cero", {"rating": "c", "descriptors": "性表現"}),
        ("pegi", "odd"),
    ],
)
def test_an_adult_rating_from_any_board_means_a_tile(board, rating):
    assert judge(item(), details(ratings={board: rating})) == Decision(TILE, MATURE)


def test_milder_ratings_are_fine():
    ratings = {
        "nzoflc": {"rating": "r13", "descriptors": "Violence"},
        "oflc": {"rating": "m", "required_age": "15"},
        "esrb": {"rating": "t", "descriptors": "Fantasy Violence"},
        "pegi": {"rating": "16"},
    }
    assert judge(item(), details(ratings=ratings)).verdict == PICTURE


def test_an_age_steam_worked_out_itself_does_not_count():
    generated = {"dejus": {"rating": "18", "required_age": "18", "rating_generated": "1", "descriptors": ""}}
    assert judge(item(), details(ratings=generated)).verdict == PICTURE


@pytest.mark.parametrize(
    "found_item, found_details",
    [
        (None, details()),
        (None, None),
        (item(), None),
        (item(), details(appid=11)),
        (item(tagids=[]), details()),
        (item(tagids=None), details()),
        (item(), details(content_descriptors=None)),
        (item(), details(content_descriptors={"notes": None})),
        (item(), details(content_descriptors={"ids": ["1"], "notes": None})),
        (item(), details(required_age="unknown")),
        (item(), details(required_age=None)),
    ],
)
def test_anything_missing_or_odd_never_shows_a_picture(found_item, found_details):
    assert judge(found_item, found_details) == Decision(TILE, UNKNOWN)


def test_no_combination_with_a_warning_shows_a_picture():
    """Everything else spotless, one warning at a time, on either side."""
    warnings = [
        (dataclasses.replace(item(), labels=frozenset({n})), details()) for n in (1, 2, 3, 4, 5, 6)
    ]
    warnings += [(dataclasses.replace(item(), tags=(597, tag)), details()) for tag in config.TILE_TAGS]
    warnings += [(item(), dataclasses.replace(details(), labels=[n])) for n in (1, 2, 3, 4, 5, 6)]
    for found_item, found_details in warnings:
        assert judge(found_item, found_details).verdict != PICTURE


def test_store_page_warnings_count_even_when_the_lookup_fails():
    adult = details(content_descriptors={"ids": [3], "notes": None})
    mature = details(content_descriptors={"ids": [1], "notes": None})
    assert judge(None, adult) == Decision(DROP, MATURE)
    assert judge(None, mature) == Decision(TILE, MATURE)


def test_reasons_are_given():
    assert judge(None, None).reason == UNKNOWN
    assert judge(item(content_descriptorids=[1]), details()).reason == MATURE


def test_labels_that_cannot_be_read_never_count_as_clean():
    assert judge(item(content_descriptorids=["3"]), details()).verdict == TILE
    assert judge(item(content_descriptorids="3"), details()).verdict == TILE
    assert judge(item(content_descriptorids={"3": True}), details()).verdict == TILE
    assert judge(item(tagids=[597, "9130"]), details()).verdict == TILE
