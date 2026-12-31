"""One example for every entry in the word lists, and ordinary words that come close."""

import re

import pytest

from portal import words

# In the order of the lists in words.py, so a new entry without an example is noticed.
EXAMPLES = {
    "ADULT_TITLE": [
        "hentai", "porno", "xxx", "nsfw", "sex", "sexy", "sexiest", "sexuality", "sexbot",
        "sexting", "erotica", "eroge", "nudes", "nudity", "nudist", "futanari", "ahegao",
        "oppai", "boobs", "boobies", "milf", "bdsm",
    ],
    "SEXUAL_WORDS": [
        *["hentai", "porno", "xxx", "nsfw", "sex", "sexy", "sexiest", "sexuality", "sexbot"],
        *["sexting", "erotica", "eroge", "nudes", "nudity", "nudist", "futanari", "ahegao"],
        *["oppai", "boobs", "boobies", "milf", "bdsm"],
        "sexyness", "sexier", "sexiness", "nudeness", "nudism", "naked", "bondage", "kinky",
        "fetishes", "lewdness", "ecchi", "yaoi", "yuri", "waifus", "harem", "booby", "busty",
        "breasts", "tits", "cleavage", "buttocks", "underwear", "lingerie", "panties", "bikini",
        "topless", "unclothed", "without clothes", "undressed", "striptease", "strip-poker",
        "scantily clad", "skimpily", "skin-tight", "provocatively", "risqué", "revealing clothing", "pin-ups",
        "seduction", "sensuality", "succubus", "uncensored", "horny", "orgasms", "masturbation",
        "suggestive", "fan-service", "orgy", "orgies", "intercourse", "genitalia", "penises",
        "vagina", "love scenes", "making love", "romantic scenes", "intimacy", "intimate scenes",
        "brothels", "prostitute", "hooker", "raping", "incestuous", "molested",
        "adult situations", "mature scenes", "explicit content", "innuendo", "swimsuits",
        "swimwear", "nipples", "partially clothed", "Mature Humor", "adult nature", "18+ scenes",
    ],
    "SEXUAL_STEMS": [
        "scènes sexuelles", "Seks", "Sesso", "Cinsellik", "Nudité", "Nacktheit", "Naaktheid",
        "Nagość", "Desnudos", "Erotik", "Pornografia", "Genitalien", "Prostitución",
        "сексуальные", "эротика", "обнажённые",
    ],
    "SEXUAL_SIGNS": [
        "エロゲー", "アダルト", "ヌード", "セクシー", "巨乳", "裸", "18禁", "成人向け", "成人游戏",
        "成人遊戲", "色情", "情色", "性的な", "性内容", "性暗示", "性感", "性描写", "性爱", "性愛",
        "性行為", "性表現", "야한", "성인용", "선정성", "성적", "노출",
    ],
    "SEXUAL_SIGNS_IN_NOTES": ["暴力、性", "セクハラ", "水着", "恋愛", "戀愛"],
    "BROAD_REASONS": ["Sex", "Sexuality", "Sexual Content", "Conteúdo sexual", "性"],
    "NEUTRAL_REASONS": [
        "Users Interact", "Online interactivity and chat", "Compras on-line", "Interação de usuários", "Chats",
        "In-Game Purchases", "In-app purchases", "Compras online", "Crime", "Criminal acts", "Fantasy themes",
        "Science fiction themes",
    ],
    "HARMLESS_SIGNS": [
        "可能性", "男性", "女性", "性別", "性别", "性格", "個性", "个性", "特性", "反社會性",
        "反社会性", "危險性", "危险性", "攻擊性", "攻击性", "中毒性", "互動性", "互动性", "人性", "刺激性", "破坏性", "破壞性",
    ],
    "VAGUE_WORDS": ["for adults", "Mature content", "mature themes", "mature audiences", "R-18"],
    "OTHER_REASONS": [
        "Violencia", "Gewalt", "Geweld", "Przemoc", "насилие", "Blood", "Blut", "Sangre", "gore",
        "gory", "Horror", "Terror", "Fear", "frightening", "jump scares", "Angst", "weapons",
        "gunfire", "gruesome", "disturbing images", "self-harm", "scary scenes", "Schreckmomente",
        "Medo", "Atos Criminosos", "shooting", "killing", "murder", "death", "dismemberment", "mutilation",
        "suicide", "brutality", "cruelty", "torture", "warfare", "combat", "Profanity",
        "swearing", "cursing", "strong language", "Drugs", "Drogen", "alcohol", "Alkohol",
        "Álcool", "tobacco", "Tabak", "Gambling", "Glücksspiel",
    ],
    "OTHER_SIGNS": ["暴力", "流血", "出血", "血腥", "恐怖", "폭력성", "공포", "犯罪", "범죄", "약물"],
    "OTHER_REASONS_OF_BOARDS": ["Language", "Langage", "Lenguaje", "Linguagem", "Sprache"],
    "DENIALS": [
        "no", "not", "without", "free of", "free from", "never", "none", "neither", "nor",
        "cannot", "doesn’t", "keine", "ohne", "sans", "sem", "senza",
    ],
}  # fmt: skip

CHECKS = {
    "ADULT_TITLE": words.is_adult_title,
    "SEXUAL_WORDS": words.is_sexual,
    "SEXUAL_STEMS": words.is_sexual,
    "SEXUAL_SIGNS": words.is_sexual,
    "SEXUAL_SIGNS_IN_NOTES": words.is_sexual_note,
    "BROAD_REASONS": lambda text: words.explains_itself(f"{text}, Violence", passing=words.BROAD_REASONS),
    "NEUTRAL_REASONS": lambda text: words.explains_itself(f"{text}, Violence"),
    "HARMLESS_SIGNS": lambda text: not words.is_sexual_note(text),
    "VAGUE_WORDS": words.is_vague,
    "OTHER_REASONS": words.gives_other_reason,
    "OTHER_SIGNS": words.gives_other_reason,
    "OTHER_REASONS_OF_BOARDS": lambda text: words.gives_other_reason(text, board=True),
    "DENIALS": lambda text: not words.gives_other_reason(f"{text} violence"),
}
PAIRS = [(name, text) for name, examples in EXAMPLES.items() for text in examples]


@pytest.mark.parametrize("name, text", PAIRS)
def test_every_example_is_recognised(name, text):
    assert CHECKS[name](text)
    assert CHECKS[name](text.upper())


@pytest.mark.parametrize("name", EXAMPLES)
def test_every_entry_has_its_own_example(name):
    entries = getattr(words, name)
    assert len(entries) == len(EXAMPLES[name])
    for entry, example in zip(entries, EXAMPLES[name]):
        spelled = words._spellings(example)[0] + " " + example
        assert re.search(entry, spelled), (entry, example)


@pytest.mark.parametrize(
    "text",
    [
        "ＨＥＮＴＡＩ", "𝐇𝐞𝐧𝐭𝐚𝐢", "Hén\u200btai", "Hentai_Girls", "Ѕех", "Sex™", "Hentai2", "Hentai3D",
        "sexual\nthemes",
    ],
)  # fmt: skip
def test_disguised_words_are_recognised(text):
    assert words.is_sexual(text)


@pytest.mark.parametrize(
    "text",
    [
        "Sussex Trains", "Sextant Voyage", "Essex Express", "a sextet", "Strip mining", "nudge it",
        "Fun for adults and kids", "Explicit scenes of violence", "grapes", "scraped",
        "Tanks and trains", "Nagoya", "working out the kinks", "Uncensored blood", "Explicit content: gore",
        "Raptor", "therapist", "titanic", "可能性", "Mature forests",
    ],
)  # fmt: skip
def test_ordinary_words_are_not_sexual(text):
    assert not words.is_sexual(text)


@pytest.mark.parametrize("text", ["revealing armor", "Revealing attire", "revealing dresses"])
def test_what_characters_wear_counts(text):
    assert words.is_sexual(text)


def test_notes_are_read_more_strictly_than_descriptions():
    assert words.is_sexual_note("partielle Teilnacktheit")
    assert words.is_sexual_note("seminude")
    assert not words.is_sexual("性")
    assert not words.is_sexual_note("Contains violence and strong language.")
    assert not words.is_sexual_note("暴力\n反社會性")


@pytest.mark.parametrize(
    "text",
    [
        "Violence,\r\nSex,\r\nTobacco Alcohol", "暴力、性", "性，暴力", "Violência\r\nConteúdo sexual\r\n",
        "Violence &amp; Horror, Sex", "Sex and Violence", "Compras on-line; Conteúdo Sexual.; - Violência",
    ],
)  # fmt: skip
def test_a_broad_word_can_be_passed_over_beside_other_reasons(text):
    assert words.explains_itself(text, passing=words.BROAD_REASONS)
    assert not words.explains_itself(text)


@pytest.mark.parametrize(
    "text",
    [
        "Sex", "Sex, Users Interact", "Violence, Nudity", "Violência\nConteúdo sexual\nNudez", "Violence, Sexo explícito",
        "Violence, Sexual violence", "Violence, Strong sexual content", "暴力、性暗示", "暴力、性、露骨", "性、暴力、胸部特寫",
        "暴力、性(遊戲角色穿著凸顯性特徵)", "Violência, Conteúdo sexual, Estupro", "Violência, Explícito",
        "Violence, Mature themes", "Violence 18+", "Themes and violence", "Violence and romance", "Violência / Beijos", "Violence, Sugestive Themes", "Violence, Comic Mischief", "Violence, Strong Lyrics",
        "Kekerasan, Ketelanjangan", "S, V", "N/A", "None", "No Descriptors", "Users Interact", "-", ",", "", None,
    ],
)  # fmt: skip
def test_anything_unclear_or_more_exact_explains_nothing(text):
    assert not words.explains_itself(text, passing=words.BROAD_REASONS)


@pytest.mark.parametrize("text", ["18+", "+18 only", "18 plus", "Rated R18", "for ages 18 +"])
def test_vague_marks(text):
    assert words.is_vague(text)


@pytest.mark.parametrize("text", ["R 1800 engine", "118+ levels", "+180", "for adults and kids", "Mature forests", "R1800"])
def test_ordinary_words_are_not_vague(text):
    assert not words.is_vague(text)


@pytest.mark.parametrize(
    "text",
    ["warm hugs", "skill tree", "5 languages", "gunk", "No violence", "It isn't violent", "warning", "", None],
)
def test_these_are_not_reasons(text):
    assert not words.gives_other_reason(text)


def test_only_boards_can_say_just_language():
    assert not words.gives_other_reason("Language")
    assert words.gives_other_reason("Language", board=True)


@pytest.mark.parametrize(
    "text",
    [
        "Contains blood and violence. Not suitable for children.",
        "Contains graphic violence and may not be suitable for all audiences.",
        "This Game may contain content not appropriate for all ages, or may not be appropriate for viewing at work: Violence",
        "Not for children\nViolence",
        "A tale of sin, blood and murder.",
    ],
)
def test_a_reason_still_counts_beside_something_denied(text):
    assert words.gives_other_reason(text)


@pytest.mark.parametrize("text", ["Contains no blood, gore or violence.", "There is no violence.", "Mature themes without violence"])
def test_a_denied_reason_does_not_count(text):
    assert not words.gives_other_reason(text)
