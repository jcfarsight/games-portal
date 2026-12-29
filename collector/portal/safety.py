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

# Whole words, so that "Sussex" and "sextant" are left alone.
_ADULT_TITLE = re.compile(
    r"\b(?:hentai|porn\w*|xxx|nsfw|sex|sexy|sexual\w*|erotic\w*|eroge|nudes?|nudity|futanari|milfs?|bdsm)\b"
)
_ADULT_WORDS = re.compile(
    r"\b(?:hentai|porn\w*|xxx|nsfw|r-?18|sex|sexy|sexual\w*|sexy\w*|erotic\w*|eroge|nude\w*|nudity|naked"
    r"|futanari|milfs?|bdsm|kink\w*|fetish\w*|lewd\w*|ecchi|waifus?|harems?|boobs?|busty|breasts?|topless"
    r"|undress\w*|strip(?:per|pers|tease|ping)|lingerie|bikinis?|seduc\w*|sensual\w*|succub\w*|uncensored"
    r"|adults? only|18\s?\+|suggestive|fan ?service|orgy|orgies|brothel\w*|prostitut\w*)(?!\w)"
)
# The same idea in scripts that don't put spaces between words.
_ADULT_CJK = re.compile("エロ|アダルト|ヌード|巨乳|裸|18禁|成人向|成人游|色情|情色|야한|성인용")
# Rating boards write in several languages.
_ADULT_RATING = re.compile(r"sex|nud|nackt|erot|porn|desnud|genital", re.IGNORECASE)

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


def adult_title(text):
    return bool(_ADULT_TITLE.search(plain(text)))


def adult_words(text):
    text = plain(text)
    return bool(_ADULT_WORDS.search(text) or _ADULT_CJK.search(unicodedata.normalize("NFC", text)))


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


def _ratings_are_clean(ratings):
    for rating in ratings.values():
        if not isinstance(rating, dict):
            return False
        if _ADULT_RATING.search(str(rating.get("descriptors") or "")):
            return False
        if str(rating.get("banned") or "0") not in ("0", "false"):
            return False
        # Steam works some ratings out itself from a questionnaire, and marks a
        # cartoon tower defence game as 18. Those ages are skipped. Their reasons,
        # checked above, still count.
        if str(rating.get("rating_generated") or "0") == "1":
            continue
        limit = age(rating.get("required_age", 0))
        if limit is None or limit >= config.ADULT_AGE:
            return False
    return True


def judge(item, details):
    """item: what the Web API says. details: what the store page says, or None."""
    if item is None:
        return Decision(TILE, UNKNOWN)

    labels = set(item.labels)
    if details is not None and details.labels is not None:
        labels.update(label for label in details.labels if isinstance(label, int))
    if labels & config.DROP_LABELS or set(item.tags) & config.DROP_TAGS or adult_title(item.name):
        return Decision(DROP, MATURE)

    # A label that isn't on the allowed list counts, even one Steam adds later.
    if labels - config.PICTURE_LABELS:
        return Decision(TILE, MATURE)
    if set(item.tags) & config.TILE_TAGS:
        return Decision(TILE, MATURE)

    texts = [item.name, item.description]
    if details is not None:
        texts += [details.name, details.description, details.notes]
    if any(adult_words(text) for text in texts):
        return Decision(TILE, MATURE)

    if details is None or details.labels is None or details.appid != item.appid or not item.tags:
        return Decision(TILE, UNKNOWN)
    if not all(isinstance(label, int) and not isinstance(label, bool) for label in details.labels):
        return Decision(TILE, UNKNOWN)

    limit = age(details.required_age)
    if limit is None:
        return Decision(TILE, UNKNOWN)
    if limit >= config.ADULT_AGE or not _ratings_are_clean(details.ratings):
        return Decision(TILE, MATURE)
    return Decision(PICTURE)
