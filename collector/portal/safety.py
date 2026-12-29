"""Decides whether a game's cover may be shown.

What it looks for is sexual content and nudity. Violence is fine.

The rule for this file: a picture needs proof that it is clean. Anything missing,
odd or unreadable means a plain tile, and nothing clears a sexual warning.

Some warnings don't say what they are about: Steam's "general mature" label, an 18, or
"mature themes". Those need a reason from somewhere that isn't sexual, such as violence
or strong language. With no reason given, the game gets a tile.
"""

import re
import unicodedata
from dataclasses import dataclass

from . import config

PICTURE = "picture"  # the cover may be shown
TILE = "tile"  # list the game by name only
DROP = "drop"  # don't list the game at all

# Why a tile is shown. The website turns these into a sentence.
MATURE = "mature"  # sexual content or nudity, or something as serious
UNCLEAR = "unclear"  # marked mature, and nothing says why
UNKNOWN = "unknown"  # not checked yet
WARNINGS = frozenset({MATURE, UNCLEAR})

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
    r"|rap(?:e|es|ed|ist|ists)|incest\w*|molest\w*|orgy|orgies|brothel\w*|prostitut\w*|adults? (?:only|games?|content|themes?|material)"
    r"|scantily|skimpy|provocative\w*|risque|revealing (?:cloth\w*|outfits?|costumes?)"
    r"|intimate (?:scenes?|contact|relations\w*)|intimacy|explicit (?:content|scenes?|images?))" + _END
)
# These warn of something without saying what.
_UNCLEAR_WORDS = re.compile(
    _START
    + r"(?:for adults(?! (?:and|or) (?:kids|children|teens))|mature (?:content|themes?|audiences?))" + _END
    + r"|(?<!\d)18 ?(?:\+|plus\b)|\+ ?18(?!\d)"
)
# Reasons that aren't sexual, as rating boards and developers word them. Word starts are
# enough, because the languages end them differently.
_OTHER_REASONS = re.compile(
    _START
    + r"(?:violen|gewalt|blood|blut|gore|gory|horror|terror|fear|frighten|scary|angst|weapon|kill|death"
    r"|war(?:fare)?(?![^\W\d_])|combat|cruel|torture|strong lang|bad lang|coarse lang|offensive lang"
    r"|language|profan|swear|langage|lenguaje|linguagem|sprache|drug|drog|alcohol|alkohol|alcool"
    r"|tobacco|gambl|glucksspiel)|暴力|流血|出血|恐怖"
)
# The same idea in scripts that don't put spaces between words.
_ADULT_CJK = re.compile("エロ|アダルト|ヌード|巨乳|裸|18禁|成人向|成人游|色情|情色|야한|성인용")
# Rating boards write in several languages.
_ADULT_RATING = re.compile(r"sex|nud|nackt|erot|porn|desnud|genital|undress|prostit|секс|эрот|обнаж"
    r"|性|セク|裸|水着|선정|성적|노출")
# Refused, or adults only in the sexual sense. No reason makes up for these.
_REFUSED_GRADES = frozenset({"ao", "rc", "x", "x18", "x18+", "objectionable"})
# The oldest ratings of boards that use letters. Those with a number are read as one.
_OLDEST_GRADES = {"esrb": {"m"}, "cero": {"d", "z"}}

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


def unclear_words(text):
    return any(_UNCLEAR_WORDS.search(spelling) for spelling in _spellings(text))


def _gives_other_reason(text):
    return bool(_OTHER_REASONS.search(_spellings(text)[0]))


def _rating_warning(board, rating):
    """MATURE, UNCLEAR when it is for the oldest players only, or "" when it is fine."""
    if not isinstance(rating, dict):
        return MATURE
    reasons = str(rating.get("descriptors") or "")
    if _ADULT_RATING.search(unicodedata.normalize("NFKC", plain(reasons))) or adult_words(reasons):
        return MATURE
    grade = plain(rating.get("rating")).strip()
    if grade in _REFUSED_GRADES or str(rating.get("banned") or "0") not in ("0", "false"):
        return MATURE
    # Steam works some ratings out itself from a questionnaire, and marks a cartoon
    # tower defence game as 18. Those ages are skipped. Their reasons, checked above,
    # still count.
    if str(rating.get("rating_generated") or "0") == "1":
        return ""
    limit = age(rating.get("required_age") or 0)
    if limit is None:
        return MATURE
    ages = [limit, *map(int, re.findall(r"\d+", grade))]
    if max(ages) >= config.ADULT_AGE or grade in _OLDEST_GRADES.get(board, ()):
        return UNCLEAR
    return ""


def judge(item, details, tag_names):
    """item: what the Web API says now, or None. details: what the store page says, or None.

    tag_names: {tag number: name}, a second look at tags in case a number changes.
    """
    labels, tags, names, texts = set(), set(), [], []
    if item is not None:
        labels.update(item.labels)
        tags.update(item.tags)
        names.append(item.name)
        texts.append(item.description)
    if details is not None:
        labels.update(label for label in details.labels or () if isinstance(label, int))
        names.append(details.name)
        texts += [details.description, details.notes]
    if labels & config.DROP_LABELS or tags & config.DROP_TAGS or any(map(adult_title, names)):
        return Decision(DROP, MATURE)

    # A label that isn't on either list counts, even one Steam adds later.
    if labels - config.PICTURE_LABELS - config.UNCLEAR_LABELS or tags & config.TILE_TAGS:
        return Decision(TILE, MATURE)
    tagged = [tag_names.get(tag, "") for tag in tags]
    if any(map(adult_words, [*names, *texts, *tagged])):
        return Decision(TILE, MATURE)
    ratings = details.ratings if details is not None else {}
    warnings = {_rating_warning(board, rating) for board, rating in ratings.items()}
    if MATURE in warnings:
        return Decision(TILE, MATURE)

    # Nothing sexual. That only counts if everything that could have warned was there.
    if item is None or details is None or details.appid != item.appid:
        return Decision(TILE, UNKNOWN)
    limit = age(details.required_age)
    if not item.tags or not tag_names or limit is None:
        return Decision(TILE, UNKNOWN)
    if details.labels is None or not all(type(label) is int for label in details.labels):
        return Decision(TILE, UNKNOWN)

    unclear = (
        labels & config.UNCLEAR_LABELS
        or tags & config.UNCLEAR_TAGS
        or "mature" in {plain(name).strip() for name in tagged}
        or any(map(unclear_words, [*names, *texts]))
        or limit >= config.ADULT_AGE
        or UNCLEAR in warnings
    )
    if unclear:
        reasons = [details.notes, *(rating.get("descriptors") for rating in ratings.values())]
        violent = config.VIOLENCE in labels or tags & config.VIOLENT_TAGS
        if not violent and not any(map(_gives_other_reason, reasons)):
            return Decision(TILE, UNCLEAR)
    return Decision(PICTURE)
