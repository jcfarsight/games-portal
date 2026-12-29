"""Decides whether a game's cover may be shown.

The rule for this file: a picture needs proof that it is clean. Anything missing,
odd or unreadable means a plain tile. Nothing here ever clears a warning.
"""

import re
import unicodedata
from dataclasses import dataclass

from . import config

PICTURE = "picture"  # the cover may be shown
TILE = "tile"  # list the game by name only
DROP = "drop"  # don't list the game at all

# Why a tile is shown. The website turns these into a sentence.
MATURE = "mature"
UNKNOWN = "unknown"

# Whole words, so that "Sussex" and "sextant" are left alone. Only a letter carries a word
# on, so "Hentai2" counts. Hyphens and underscores have become spaces by then.
_START, _END = r"(?<![^\W\d_])", r"(?![^\W\d_])"
_ADULT_TITLE = re.compile(
    _START
    + r"(?:hentai|porn\w*|xxx|nsfw|sex|sexy|sexiest|sexual\w*|sexbots?|sexting|erotic\w*|erog[ea]\w*"
    r"|nudes?|nudity|nudists?|futanari|ahegao|oppai|boobs?|boobies|milfs?|bdsm)" + _END
)
_ADULT_WORDS = re.compile(
    _START
    + r"(?:hentai|porn\w*|xxx|nsfw|r ?18(?!\d)|sex|sexy\w*|sexier|sexiest|sexual\w*|sexbots?|sexting"
    r"|erotic\w*|erog[ea]\w*|nude\w*|nudi\w*|naked|futanari|ahegao|oppai|milfs?|bdsm|bondage|kink\w*"
    r"|fetish\w*|lewd\w*|ecchi|yaoi|yuri|waifus?|harems?|boob\w*|busty|breasts?|tits|topless"
    r"|undress\w*|strip(?:per|pers|tease|ping)|strip (?:poker|tease|club)\w*|lingerie|panties|bikinis?"
    r"|seduc\w*|sensual\w*|succub\w*|uncensored|horny|orgasm\w*|masturbat\w*|suggestive|fan ?service"
    r"|orgy|orgies|brothel\w*|prostitut\w*|adults? (?:only|games?|content|themes?|material)"
    r"|for adults(?! (?:and|or) (?:kids|children|teens))|mature (?:content|themes?))" + _END
    + r"|(?<!\d)18 ?(?:\+|plus\b)|\+ ?18(?!\d)"
)
# The same idea in scripts that don't put spaces between words.
_ADULT_CJK = re.compile("エロ|アダルト|ヌード|巨乳|裸|18禁|成人向|成人游|色情|情色|야한|성인용")
# Rating boards write in several languages.
_ADULT_RATING = re.compile(r"sex|nud|nackt|erot|porn|desnud|genital|undress|性|セク|裸")
# The highest ratings of boards that use letters. Those with a number are read as one.
_ADULT_GRADES = {
    "esrb": {"m", "ao"},
    "cero": {"d", "z"},
    "oflc": {"x", "rc"},
    "steam_australia": {"x", "rc"},
    "nzoflc": {"objectionable"},
}

# Cyrillic and Greek letters that look like Latin ones.
_LOOKALIKES = str.maketrans("аеорсухіѕјοαε", "aeopcyxisjoae")

_INVISIBLE = {"Cf", "Mn", "Cc"}


@dataclass(frozen=True)
class Decision:
    verdict: str
    reason: str = ""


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


def adult_title(text):
    return any(_ADULT_TITLE.search(spelling) for spelling in _spellings(text))


def adult_words(text):
    if any(_ADULT_WORDS.search(spelling) for spelling in _spellings(text)):
        return True
    return bool(_ADULT_CJK.search(unicodedata.normalize("NFKC", str(text or ""))))


def age(value):
    """An age as a number, or None when it can't be read."""
    if value is None or isinstance(value, bool):
        return None
    if value == "":
        return 0
    try:
        return int(str(value).strip().rstrip("+"))
    except ValueError:
        return None


def _rating_is_clean(board, rating):
    if not isinstance(rating, dict):
        return False
    reasons = str(rating.get("descriptors") or "")
    if _ADULT_RATING.search(plain(reasons)) or adult_words(reasons):
        return False
    if str(rating.get("banned") or "0") not in ("0", "false"):
        return False
    # Steam works some ratings out itself from a questionnaire, and marks a cartoon
    # tower defence game as 18. Those ages are skipped. Their reasons, checked above,
    # still count.
    if str(rating.get("rating_generated") or "0") == "1":
        return True
    limit = age(rating.get("required_age") or 0)
    if limit is None or limit >= config.ADULT_AGE:
        return False
    grade = plain(rating.get("rating")).strip()
    if grade in _ADULT_GRADES.get(board, ()):
        return False
    return not any(int(number) >= config.ADULT_AGE for number in re.findall(r"\d+", grade))


def _tag_names_are_clean(tags, tag_names):
    names = [tag_names.get(tag, "") for tag in tags]
    return not any(adult_words(name) or plain(name).strip() == "mature" for name in names)


def judge(item, details, tag_names):
    """item: what the Web API says now, or None. details: what the store page says, or None.

    tag_names: {tag number: name}, a second look at tags in case a number changes.
    """
    labels, tags, names = set(), set(), []
    if item is not None:
        labels.update(item.labels)
        tags.update(item.tags)
        names.append(item.name)
    if details is not None:
        labels.update(label for label in details.labels or () if isinstance(label, int))
        names.append(details.name)
    if labels & config.DROP_LABELS or tags & config.DROP_TAGS or any(map(adult_title, names)):
        return Decision(DROP, MATURE)

    # A label that isn't on the allowed list counts, even one Steam adds later.
    if labels - config.PICTURE_LABELS:
        return Decision(TILE, MATURE)
    if tags & config.TILE_TAGS or not _tag_names_are_clean(tags, tag_names):
        return Decision(TILE, MATURE)

    texts = list(names)
    if item is not None:
        texts.append(item.description)
    if details is not None:
        texts += [details.description, details.notes]
    if any(map(adult_words, texts)):
        return Decision(TILE, MATURE)

    if details is not None:
        limit = age(details.required_age)
        if limit is not None and limit >= config.ADULT_AGE:
            return Decision(TILE, MATURE)
        if not all(_rating_is_clean(board, rating) for board, rating in details.ratings.items()):
            return Decision(TILE, MATURE)

    # No warnings. That only counts if everything that could have warned was there.
    if item is None or details is None or details.appid != item.appid:
        return Decision(TILE, UNKNOWN)
    if not item.tags or not tag_names or age(details.required_age) is None:
        return Decision(TILE, UNKNOWN)
    if details.labels is None or not all(type(label) is int for label in details.labels):
        return Decision(TILE, UNKNOWN)
    return Decision(PICTURE)
