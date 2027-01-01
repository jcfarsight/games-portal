import dataclasses

import pytest
from real_ratings import GAMES, ratings_of
from samples import details, item

from portal import config, safety
from portal.safety import DROP, MATURE, PICTURE, TILE, UNCLEAR, UNKNOWN, Decision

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


def labelled(*labels, notes=None):
    return details(content_descriptors={"ids": list(labels), "notes": notes})


# 77 stands for a label Steam might add one day.
@pytest.mark.parametrize("label", [1, 77])
def test_a_sexual_or_unknown_label_means_a_tile(label):
    for others in ([], [2], [2, 5]):
        labels = [label, *others]
        assert judge(item(content_descriptorids=labels), details()) == Decision(TILE, MATURE)
        assert judge(item(), labelled(*labels, notes="Violence")) == Decision(TILE, MATURE)


@pytest.mark.parametrize("labels", [[2], [2, 5]])
def test_violent_games_show_their_pictures(labels):
    assert judge(item(content_descriptorids=labels), labelled(*labels)) == Decision(PICTURE)


@pytest.mark.parametrize("tag", [4345, 5228, 4667])
def test_violent_tags_are_fine(tag):
    assert judge(item(tagids=[597, tag]), details()) == Decision(PICTURE)


def test_violent_games_can_be_hidden_again(monkeypatch):
    monkeypatch.setattr(config, "SHOW_VIOLENT", False)
    found = [
        (item(content_descriptorids=[2]), details()),
        (item(tagids=[597, 5228]), details()),
        (item(content_descriptorids=[5]), labelled(5, notes="Contains blood and gore.")),
        (item(), details(ratings={"pegi": {"rating": "18", "descriptors": "Extreme violence"}})),
    ]
    for found_item, found_details in found:
        assert judge(found_item, found_details) == Decision(TILE, MATURE)
    assert judge(item(), details()) == Decision(PICTURE)


# Each of these says "mature" without saying what for.
VAGUE = {
    "general label": (item(content_descriptorids=[5]), labelled(5)),
    "general label, store page only": (item(), labelled(5)),
    "Mature tag": (item(tagids=[597, 5611]), details()),
    "page age": (item(), details(required_age=18)),
    "page age as text": (item(), details(required_age="17+")),
    "vague note": (item(), labelled(notes="This game contains mature themes.")),
    "18+ note": (item(), labelled(notes="18+")),
    "vague description": (item(basic_info={"short_description": "A story for adults."}), details()),
    "R18": (item(), details(ratings={"nzoflc": {"rating": "r18", "required_age": "18"}})),
    "R18, no age": (item(), details(ratings={"nzoflc": {"rating": "r18"}})),
    "R18+": (item(), details(ratings={"oflc": {"rating": "R18+", "required_age": ""}})),
    "ESRB M": (item(), details(ratings={"esrb": {"rating": "m"}})),
    "PEGI 18": (item(), details(ratings={"pegi": {"rating": "18"}})),
    "CERO Z": (item(), details(ratings={"cero": {"rating": "z"}})),
    "age against grade": (item(), details(ratings={"pegi": {"rating": "12", "required_age": "18"}})),
}


def with_reason(found, reason, rating="16"):
    """The same store page, with one more rating that gives a reason."""
    ratings = {**found.ratings, "usk": {"rating": rating, "descriptors": reason}}
    return dataclasses.replace(found, ratings=ratings)


@pytest.mark.parametrize("case", VAGUE)
def test_a_vague_warning_needs_a_reason_that_is_not_sexual(case):
    found_item, found = VAGUE[case]
    assert judge(found_item, found) == Decision(TILE, UNCLEAR)
    for reason in ("Violence", "Language", "Strong language", "Gewalt", "Violência Extrema", "暴力", "Drug references"):
        assert judge(found_item, with_reason(found, reason)) == Decision(PICTURE), reason
    # A rating for children doesn't explain an adult one.
    assert judge(found_item, with_reason(found, "Violence", "12")) == Decision(TILE, UNCLEAR)
    # Said, but not a reason.
    for reason in ("Users interact", "Objectionable content", "No violence", "", None):
        assert judge(found_item, with_reason(found, reason)) == Decision(TILE, UNCLEAR), reason
    for reason in ("Violence, sexual themes", "Blood\nNudity", "Erotik und Gewalt", "선정성", "секс"):
        assert judge(found_item, with_reason(found, reason)) == Decision(TILE, MATURE), reason


@pytest.mark.parametrize("case", VAGUE)
def test_a_violence_label_or_tag_is_a_reason_too(case):
    found_item, found = VAGUE[case]
    violent = dataclasses.replace(found_item, labels=found_item.labels | {2})
    assert judge(violent, found) == Decision(PICTURE)
    bloody = dataclasses.replace(found_item, tags=(*found_item.tags, 5228))
    assert judge(bloody, found) == Decision(PICTURE)


def test_a_board_that_uses_letters_can_give_the_reason():
    found = item(content_descriptorids=[5])
    for board, grade, expected in [
        ("esrb", "m", PICTURE), ("esrb", "t", TILE), ("oflc", "m", PICTURE), ("nzoflc", "m", PICTURE),
        ("cero", "d", PICTURE), ("cero", "z", PICTURE), ("cero", "c", PICTURE), ("cero", "b", TILE),
    ]:  # fmt: skip
        ratings = {board: {"rating": grade, "descriptors": "Violence"}}
        found_details = details(content_descriptors={"ids": [5], "notes": None}, ratings=ratings)
        assert judge(found, found_details).verdict == expected, (board, grade)


def test_the_oldest_letters_need_a_reason():
    for board, grade in (("esrb", "m"), ("cero", "d"), ("cero", "z")):
        assert judge(item(), details(ratings={board: {"rating": grade}})) == Decision(TILE, UNCLEAR)
    for board, grade in (("esrb", "t"), ("cero", "c"), ("oflc", "m")):
        assert judge(item(), details(ratings={board: {"rating": grade}})) == Decision(PICTURE)


def test_the_age_line_is_seventeen():
    assert judge(item(), details(required_age=16)) == Decision(PICTURE)
    assert judge(item(), details(required_age=17)) == Decision(TILE, UNCLEAR)


def test_a_reason_steam_worked_out_itself_counts():
    ratings = {"dejus": {"rating": "18", "rating_generated": "1", "descriptors": "Violência"}}
    assert judge(item(content_descriptorids=[5]), details(ratings=ratings)) == Decision(PICTURE)


def test_a_vague_name_needs_a_reason():
    assert judge(item(name="Mature Content"), details()) == Decision(TILE, UNCLEAR)
    assert judge(item(), details(name="Paper Trains 18+")) == Decision(TILE, UNCLEAR)


@pytest.mark.parametrize("notes", ["Violence, scènes sexuelles", "Gewalt, Nacktheit", "包含暴力和性内容", "Violenza e sesso"])
def test_sexual_notes_in_any_language_beat_violence(notes):
    for labels in ([2], [2, 5], [5]):
        assert judge(item(content_descriptorids=labels), labelled(*labels, notes=notes)) == Decision(TILE, MATURE)


def test_the_developers_note_can_give_the_reason():
    found = item(content_descriptorids=[5])
    assert judge(found, labelled(5, notes="Contains blood and gore.")) == Decision(PICTURE)
    assert judge(found, labelled(5, notes="Contains violence and partial nudity.")) == Decision(TILE, MATURE)
    for notes in ("Some scenes may upset people.", "Mature content. There is no violence.", "Mature content in 5 languages."):
        assert judge(found, labelled(5, notes=notes)) == Decision(TILE, UNCLEAR), notes


def test_a_description_does_not_count_as_a_reason():
    found = item(content_descriptorids=[5], basic_info={"short_description": "A war for blood."})
    assert judge(found, labelled(5)) == Decision(TILE, UNCLEAR)


def test_a_hentai_tag_is_never_listed():
    assert judge(item(tagids=[597, 9130]), details()).verdict == DROP


# Written out here, so that losing one from the settings is noticed.
@pytest.mark.parametrize(
    "tag", [6650, 12095, 40500, 4085, 24904, 65443, 9551, 31579]
)
def test_these_tags_mean_a_tile(tag):
    assert judge(item(tagids=[597, tag]), details()) == Decision(TILE, MATURE)


@pytest.mark.parametrize("name", ["NSFW", "Sexual Content", "Nudity", "Hentai", "Adult Content"])
def test_a_tag_with_an_adult_name_means_a_tile_whatever_its_number(name):
    assert judge(item(tagids=[597, 1]), details(), {597: "Casual", 1: name}) == Decision(TILE, MATURE)


def test_a_tag_called_mature_needs_a_reason_whatever_its_number():
    assert judge(item(tagids=[597, 1]), details(), {597: "Casual", 1: "Mature"}) == Decision(TILE, UNCLEAR)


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


@pytest.mark.parametrize("words", ["A sexy adventure.", "sex_scene", "エロゲー", "Un juego de sexo"])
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


def test_a_young_age_is_fine():
    assert judge(item(), details(required_age="12")).verdict == PICTURE


@pytest.mark.parametrize(
    "board, rating",
    [
        ("oflc", {"rating": "x18+"}),
        ("oflc", {"rating": "rc"}),
        ("esrb", {"rating": "ao"}),
        ("pegi", {"rating": "12", "required_age": "seventeen"}),
        ("pegi", {"rating": "12", "banned": "1"}),
        ("esrb", {"rating": "ao", "descriptors": "Violence"}),
        ("esrb", {"rating": "Adults Only 18+", "descriptors": "Violence"}),
        ("oflc", {"rating": "x", "descriptors": "Violence"}),
        ("oflc", {"rating": "x18", "descriptors": "Violence"}),
        ("oflc", {"rating": "Refused Classification"}),
        ("nzoflc", {"rating": "objectionable"}),
        ("grac", {"rating": "18", "descriptors": "선정성, 폭력성"}),
        ("esrb", {"rating": "t", "descriptors": "Suggestive Themes"}),
        ("esrb", {"rating": "t", "descriptors": "Partial Nudity"}),
        ("esrb", {"rating": "t", "descriptors": "Partial Undress"}),
        ("steam_germany", {"rating": "12", "descriptors": "Sexuelle Andeutungen"}),
        ("steam_germany", {"rating": "12", "descriptors": "Nacktheit"}),
        ("dejus", {"rating": "14", "rating_generated": "1", "descriptors": "Erotismo"}),
        ("dejus", {"rating": "14", "descriptors": "Pornografia"}),
        ("cero", {"rating": "c", "descriptors": "セクシャル"}),
        ("cero", {"rating": "c", "descriptors": "暴力、性"}),
        ("usk", {"rating": "12", "descriptors": "Teilnacktheit"}),
        ("cero", {"rating": "c", "descriptors": "性表現"}),
        ("usk", {"rating": "18", "banned": "1", "descriptors": "Gewalt und Sexszenen"}),
        ("pegi", "odd"),
    ],
)
def test_an_adult_rating_from_any_board_means_a_tile(board, rating):
    assert judge(item(), details(ratings={board: rating})) == Decision(TILE, MATURE)


@pytest.mark.parametrize("name", GAMES)
def test_real_games(name):
    labels, shows, boards = GAMES[name]
    found = details(content_descriptors={"ids": labels, "notes": None}, ratings=ratings_of(boards))
    assert (judge(item(content_descriptorids=labels), found).verdict == PICTURE) == shows


ESRB_CLEAN = {"rating": "t", "descriptors": "Fantasy Violence\r\nLanguage"}
ONE_WORD = {"rating": "14", "descriptors": "Violence\r\nSexual content"}


def rated(found_item=None, page=None, **ratings):
    return judge(found_item or item(), details(**(page or {}), ratings=ratings))


@pytest.mark.parametrize("board, reasons", [("csrr", "Sex\nViolence"), ("csrr", "暴力、性"), ("dejus", "Conteúdo sexual\nViolência")])
def test_one_broad_word_is_outweighed_by_esrb(board, reasons):
    lone = {"rating": "14", "descriptors": reasons}
    assert rated(esrb=ESRB_CLEAN, **{board: lone}) == Decision(PICTURE)
    assert rated(**{board: lone}) == Decision(TILE, MATURE)


@pytest.mark.parametrize(
    "esrb",
    [
        {"rating": "t"},
        {"rating": "t", "descriptors": ""},
        {"rating": "e", "descriptors": "No Descriptors"},
        {"rating": "t", "descriptors": "Users Interact"},
        {"rating": "t", "descriptors": "Violence\r\nSugestive Themes"},
        {"rating": "t", "descriptors": "Violence\r\nComic Mischief"},
        {"rating": "t", "descriptors": "Violence\r\nMature themes"},
        {"rating": "", "descriptors": "Violence"},
        {"rating": "rp", "descriptors": "Violence"},
        {"rating": "ao", "descriptors": "Violence"},
        {"rating": "t", "descriptors": "Violence\r\nMild Suggestive Themes"},
        {"rating": "t", "descriptors": "Violence", "rating_generated": "1"},
        "odd",
    ],
)
def test_esrb_has_to_have_decided_and_said_why(esrb):
    assert rated(esrb=esrb, dejus=ONE_WORD) == Decision(TILE, MATURE)


@pytest.mark.parametrize("board", ["pegi", "usk", "oflc", "nzoflc", "cero", "kgrb", "steam_germany", "new_board"])
def test_every_other_board_still_counts_by_itself(board):
    assert rated(esrb=ESRB_CLEAN, **{board: ONE_WORD}) == Decision(TILE, MATURE)


def test_a_broad_board_still_counts_when_anything_agrees_with_it():
    clean = {"esrb": ESRB_CLEAN, "dejus": ONE_WORD}
    assert rated(**clean) == Decision(PICTURE)
    hint = {"rating": "12", "descriptors": "Sexuelle Andeutungen", "rating_generated": "1"}
    for other in ({"csrr": {"rating": "C15", "descriptors": "Sex"}}, {"steam_germany": hint}, {"pegi": "odd"}, {"fpb": {"rating": "16", "descriptors": "S V"}},
                  {"igrs": {"rating": "18", "descriptors": "Ketelanjangan"}}, {"oflc": {"rating": "m", "descriptors": "Mature themes"}}):
        assert rated(**clean, **other) == Decision(TILE, MATURE)
    for tag in config.TILE_TAGS:
        assert rated(item(tagids=[597, tag]), **clean) == Decision(TILE, MATURE)
    assert rated(item(content_descriptorids=[1]), **clean) == Decision(TILE, MATURE)
    assert rated(page={"about_the_game": "A sexy game."}, **clean) == Decision(TILE, MATURE)
    assert rated(page={"content_descriptors": {"ids": [], "notes": "Nudity"}}, **clean) == Decision(TILE, MATURE)


def test_a_broad_board_still_counts_when_it_says_more_or_repeats_the_developer():
    for reasons in ("Nudez", "Conteúdo sexual\nNudez", "Sexo explícito"):
        assert rated(esrb=ESRB_CLEAN, dejus={**ONE_WORD, "descriptors": reasons}) == Decision(TILE, MATURE)
    for generated in ("1", 1, True):
        assert rated(esrb=ESRB_CLEAN, dejus={**ONE_WORD, "rating_generated": generated}) == Decision(TILE, MATURE)


def test_a_grade_or_a_refusal_is_never_outweighed():
    for more in ({"rating": "18", "banned": "1"}, {"rating": "ao"}, {"rating": "rc"}, {"rating": "refused classification"}):
        assert rated(esrb=ESRB_CLEAN, csrr={**ONE_WORD, **more}) == Decision(TILE, MATURE)


def test_a_board_whose_only_reason_is_sex_is_not_outweighed():
    for board, grade, reasons in (("csrr", "R", "Sex"), ("dejus", "18", "Conteúdo sexual\r\nCompras online"), ("csrr", "C15", "性")):
        ratings = {"esrb": {"rating": "m", "descriptors": "Violence"}, board: {"rating": grade, "descriptors": reasons}}
        assert rated(**ratings) == Decision(TILE, MATURE)


def test_an_adult_rating_from_any_board_needs_esrb_to_agree():
    teen, mature = ESRB_CLEAN, {"rating": "m", "descriptors": "Intense Violence"}
    violent = {"rating": "18", "descriptors": "Violence"}
    for ratings in (
        {"dejus": {**ONE_WORD, "rating": "18"}},
        {"csrr": {**ONE_WORD, "rating": "R"}},
        {"dejus": ONE_WORD, "kgrb": {"rating": "19"}},
        {"dejus": ONE_WORD, "pegi": violent},
    ):
        assert rated(esrb=teen, **ratings) == Decision(TILE, MATURE)
        assert rated(esrb=mature, **ratings) == Decision(PICTURE)
    # Not one that Steam worked out itself.
    assert rated(esrb=teen, dejus=ONE_WORD, steam_germany={**violent, "rating_generated": "1"}) == Decision(PICTURE)


def test_a_vague_warning_from_steam_or_the_developer_agrees_with_the_board():
    clean = {"esrb": ESRB_CLEAN, "dejus": ONE_WORD}
    general = {"content_descriptors": {"ids": [5], "notes": None}}
    vague = {"content_descriptors": {"ids": [2, 5], "notes": "Violence and mature content"}}
    explained = {"content_descriptors": {"ids": [2, 5], "notes": "Violence"}}
    assert rated(page=general, **clean) == Decision(TILE, MATURE)
    assert rated(page=vague, **clean) == Decision(TILE, MATURE)
    assert rated(page=explained, **clean) == Decision(PICTURE)


def test_every_board_can_be_made_to_count_again(monkeypatch):
    monkeypatch.setattr(config, "BROAD_BOARDS", frozenset())
    assert rated(esrb=ESRB_CLEAN, dejus=ONE_WORD) == Decision(TILE, MATURE)


def test_a_game_refused_for_violence_shows_its_picture():
    for board, rating in (
        ("usk", {"rating": "bpjm", "banned": "1", "descriptors": "Drastische Gewalt"}),
        ("oflc", {"rating": "rc", "descriptors": "High impact violence"}),
    ):
        violent = item(content_descriptorids=[2])
        assert judge(violent, details(ratings={board: rating})) == Decision(PICTURE)
        # Somebody else's reason isn't enough for a refusal.
        silent = {**rating, "descriptors": ""}
        assert judge(violent, details(ratings={board: silent})) == Decision(TILE, MATURE)


def test_the_long_description_is_read_too():
    for name in ("detailed_description", "about_the_game"):
        found = details(**{name: "<h2>Story</h2><p>Undress the &#115;py.</p>"})
        assert judge(item(), found) == Decision(TILE, MATURE)
    assert judge(item(), details(about_the_game="<p class='sexy'>Trains</p>")) == Decision(PICTURE)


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
        (dataclasses.replace(item(), labels=frozenset({n})), details()) for n in (1, 3, 4, 5, 6)
    ]
    warnings += [(dataclasses.replace(item(), tags=(597, tag)), details()) for tag in config.TILE_TAGS]
    warnings += [(item(), dataclasses.replace(details(), labels=[n])) for n in (1, 3, 4, 5, 6)]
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
