"""The words that say what is mature about a game, and what they say about it.

Each list is one entry a line, so that a missing word is easy to add. Entries are regular
expressions. Every entry has an example in tests/test_words.py.
"""

import html
import re
import unicodedata

# Any of these in a game's own title means the game isn't listed at all.
ADULT_TITLE = (
    "hentai", r"porn\w*", "xxx", "nsfw", "sex", "sexy", "sexiest", r"sexual\w*", "sexbots?",
    "sexting", r"erotic\w*", r"erog[ea]\w*", "nudes?", "nudity", "nudists?", "futanari",
    "ahegao", "oppai", "boobs?", "boobies", "milfs?", "bdsm",
)  # fmt: skip

# Whole words that point to sexual content or nudity, wherever they are written.
SEXUAL_WORDS = (
    *ADULT_TITLE,
    r"sexy\w*", "sexier", r"sexiness", r"nude\w*", r"nudi\w*", "naked", "bondage", "kink(?:y|ier|iest)",
    r"fetish\w*", r"lewd\w*", "ecchi", "yaoi", "yuri", "waifus?", "harems?", r"boob\w*", "busty",
    "breasts?", "tits", "cleavage", "buttocks", "underwear", "lingerie", "panties", "bikinis?",
    "topless", "unclothed", "without clothes", r"undress\w*", "strip(?:per|pers|tease|ping)",
    r"strip (?:poker|tease|club)\w*", "scantily", r"skimp(?:y|ily|ier)", "skin tight", r"provocative\w*", "risque",
    r"revealing (?:cloth\w*|outfits?|costumes?|armou?rs?|attire|dress\w*)", r"pin ?ups?", r"seduc\w*", r"sensual\w*",
    r"succub\w*", "uncensored(?! (?:blood|gore|violence))", "horny", r"orgasm\w*", r"masturbat\w*", "suggestive",
    "fan ?service", "orgy", "orgies", "intercourse", "genitalia", "penis(?:es)?", "vaginas?",
    "love scenes?", "making love", "romantic scenes?", "intimacy",
    r"intimate (?:scenes?|contact|relations\w*)", r"brothel\w*", r"prostitut\w*", "hookers?",
    "rap(?:e|es|ed|ing|ist|ists)", r"incest\w*", r"molest\w*",
    "adults? (?:only|games?|content|themes?|material|scenes?|situations?)", "mature scenes?",
    "explicit (?:content|scenes?|images?)(?!(?: of|:) (?:violence|gore|blood))",
    "innuendos?", "swimsuits?", "swimwear", "nipples?", "(?:partially|barely) (?:clothed|dressed)",
    "(?:adult|mature) (?:humou?r|jokes?|language)", "adult (?:nature|entertainment|oriented)",
    r"18 ?\+? (?:scenes?|content)",
)  # fmt: skip

# How words for sex and nudity start, in the languages rating boards and developers use.
SEXUAL_STEMS = (
    r"sex(?!tant|tet|ton|tuple)", "seks", "sess(?:o|ual)", "cinsel", r"nud(?!ge|gi)", "nackt",
    "naakt", "nago(?!ya|mi)", "desnud", "erot", "porn", "genital", "prostit", "секс", "эрот", "обнаж",
)  # fmt: skip

# The same in scripts that don't put spaces between words.
SEXUAL_SIGNS = (
    "エロ", "アダルト", "ヌード", "セクシ", "巨乳", "裸", "18禁", "成人向", "成人游", "成人遊",
    "色情", "情色", "性的", "性内容", "性暗示", "性感", "性描", "性爱", "性愛", "性行", "性表現",
    "야한", "성인용", "선정", "성적", "노출",
)  # fmt: skip
# In a rating or a developer's note, these are enough by themselves.
SEXUAL_SIGNS_IN_NOTES = ("性", "セク", "水着", "恋愛", "戀愛")
# What else boards list that says nothing about sex. These are how the words start.
NEUTRAL_REASONS = (
    "users? interact", "online", "on line", "interac", "chat", "in game", "in app", "compras", "crime", "criminal",
    "fantas", "science fiction",
)  # fmt: skip
# How Taiwan's and Brazil's boards name the whole subject, without saying how much of it there is.
BROAD_REASONS = ("sex", "sexuality", "sexual content", "conteudo sexual", "性")
# Everyday words that hold the character for sex, which also means "-ness".
HARMLESS_SIGNS = (
    "可能性", "男性", "女性", "性別", "性别", "性格", "個性", "个性", "特性", "反社會性",
    "反社会性", "危險性", "危险性", "攻擊性", "攻击性", "中毒性", "互動性", "互动性", "人性", "刺激性", "破坏性", "破壞性",
)  # fmt: skip

# These warn of something without saying what.
VAGUE_WORDS = (
    "for adults(?! (?:and|or) (?:kids|children|teens))", "mature content", "mature themes?",
    "mature audiences?", r"r ?18(?!\d)",
)  # fmt: skip
VAGUE_MARKS = r"(?<!\d)18 ?(?:\+|plus\b)|\+ ?18(?!\d)"

# Reasons that aren't sexual. These are how the words start.
OTHER_REASONS = (
    "violen", "gewalt", "geweld", "przemoc", "насил", "blood", "blut", "sangre", "gore", "gory",
    "horror", "terror", "fear", "frighten", "jump ?scare", "angst", "weapon", "gun(?:s|fire|shots?|play)?(?![^\\W\\d_])",
    "gruesome", "disturbing", "self harm", "scary", "schreck", "medo(?![^\\W\\d_])",
    "atos criminosos", "shoot", "kill", "murder", "death", "dismember", "mutilat", "suicid", "brutal", "cruel",
    "torture", "war(?:fare)?(?![^\\W\\d_])", "combat", "profan", "swear", "cursing",
    "(?:strong|bad|coarse|foul|offensive|explicit|harsh|crude|vulgar) lang", "drug", "drog", "alcohol", "alkohol", "alcool",
    "tobacco", "tabak", "gambl", "glucksspiel",
)  # fmt: skip
OTHER_SIGNS = ("暴力", "流血", "出血", "血腥", "恐怖", "폭력", "공포", "犯罪", "범죄", "약물")
# Boards say just "Language". In a note that could be about translations.
OTHER_REASONS_OF_BOARDS = ("language", "langage", "lenguaje", "linguagem", "sprache")
# "No violence" gives no reason, so the text from one of these to the end of its sentence
# is passed over.
DENIALS = (
    "no", "not", "without", "free of", "free from", "never", "none", "neither", "nor", "cannot",
    r"\w+n[’' ]t", "kein(?:e|en)?", "ohne", "sans", "sem", "senza",
)  # fmt: skip

# Only a letter carries a word on, so "Hentai2" counts and "Essex" doesn't.
_START, _END = r"(?<![^\W\d_])", r"(?![^\W\d_])"
# Cyrillic and Greek letters that look like Latin ones.
_LOOKALIKES = str.maketrans("аеорсухіѕјοαε", "aeopcyxisjoae")
_INVISIBLE = {"Cf", "Mn", "Cc"}


def _whole(entries):
    return re.compile(f"{_START}(?:{'|'.join(entries)}){_END}")


def _starts(entries):
    return re.compile(f"{_START}(?:{'|'.join(entries)})")


def _anywhere(entries):
    return re.compile("|".join(entries))


_ADULT_TITLE = _whole(ADULT_TITLE)
_SEXUAL_WORDS = _whole(SEXUAL_WORDS)
_SEXUAL_STEMS = _starts(SEXUAL_STEMS)
_SEXUAL_STEMS_ANYWHERE = _anywhere(SEXUAL_STEMS)
_SEXUAL_SIGNS = _anywhere(SEXUAL_SIGNS)
_SEXUAL_SIGNS_IN_NOTES = _anywhere(SEXUAL_SIGNS_IN_NOTES)
_HARMLESS_SIGNS = _anywhere(HARMLESS_SIGNS)
_VAGUE = re.compile(f"{_whole(VAGUE_WORDS).pattern}|{VAGUE_MARKS}")
_OTHER_REASONS = _starts(OTHER_REASONS)
_OTHER_REASONS_OF_BOARDS = _starts(OTHER_REASONS_OF_BOARDS)
_OTHER_SIGNS = _anywhere(OTHER_SIGNS)
_NEUTRAL_REASONS = _starts(NEUTRAL_REASONS)
_DENIED = re.compile(_whole(DENIALS).pattern + r"[^.;:!?\n]*")


def plain(text):
    """Lower case, with styled letters, accents and invisible characters undone."""
    text = unicodedata.normalize("NFKD", str(text or ""))
    return "".join(
        " " if char in "\r\n\t" else char
        for char in text
        if char in "\r\n\t" or unicodedata.category(char) not in _INVISIBLE
    ).casefold()


def _spellings(text):
    """The text as written, and as it looks."""
    # Normalising would turn the trademark sign into the letters "tm".
    text = re.sub("[™®©℠]", " ", str(text or ""))
    text = re.sub(r"[_\-‐‑‒–—]+", " ", plain(text))
    return text, text.translate(_LOOKALIKES)


def _signs(text):
    """For Chinese, Japanese and Korean, whose characters plain() takes apart."""
    return unicodedata.normalize("NFKC", str(text or ""))


def _found(pattern, text):
    return any(pattern.search(spelling) for spelling in _spellings(text))


def is_adult_title(text):
    return _found(_ADULT_TITLE, text)


def is_sexual(text):
    """For names, descriptions and tags, which use words freely."""
    return (
        _found(_SEXUAL_WORDS, text)
        or _found(_SEXUAL_STEMS, text)
        or bool(_SEXUAL_SIGNS.search(_signs(text)))
    )


def is_sexual_note(text):
    """For developers' notes and rating reasons, where a hint is enough."""
    signs = _HARMLESS_SIGNS.sub(" ", _signs(text))
    return (
        is_sexual(text)
        or _found(_SEXUAL_STEMS_ANYWHERE, text)
        or bool(_SEXUAL_SIGNS_IN_NOTES.search(signs))
    )


def explains_itself(reasons, *, passing=()):
    """Whether a board gives a reason that isn't sexual, and nothing it says is left unclear.

    passing: reasons to pass over, written as plain() writes them.
    """
    reasons = html.unescape(str(reasons or ""))
    each = [reason.strip(" .-") for reason in re.split(r"[\r\n,;、，&/]+| (?:and|e|und|y) ", reasons)]
    each = [reason for reason in each if reason and plain(reason) not in passing]
    return any(gives_other_reason(reason, board=True) for reason in each) and all(
        not is_sexual_note(reason)
        and not is_vague(reason)
        and (gives_other_reason(reason, board=True) or _found(_NEUTRAL_REASONS, reason))
        for reason in each
    )


def is_vague(text):
    return _found(_VAGUE, text)


def gives_other_reason(text, *, board=False):
    """Whether it says what is mature, and that isn't sexual. board: a board wrote it."""
    written = _DENIED.sub(" ", _spellings(re.sub(r"[\r\n]+", ". ", str(text or "")))[0])
    return bool(
        _OTHER_REASONS.search(written)
        or (board and _OTHER_REASONS_OF_BOARDS.search(written))
        or _OTHER_SIGNS.search(_signs(text))
    )
