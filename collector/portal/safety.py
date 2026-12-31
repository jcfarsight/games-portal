"""Decides whether a game's cover may be shown.

What it looks for is sexual content and nudity. Violence is fine.

The rule for this file: a picture needs proof that it is clean. Anything missing,
odd or unreadable means a plain tile.

Some warnings don't say what they are about: Steam's "general mature" label, an 18, or
"mature themes". Those need a reason from somewhere that isn't sexual, such as violence
or strong language. With no reason given, the game gets a tile. The words themselves are
in words.py.

One thing can be overruled: a single word such as "Sex" from a board that uses it for the
slightest hint, when nothing else agrees with it. See _overruled.
"""

import re
from dataclasses import dataclass

from . import config, words

PICTURE = "picture"  # the cover may be shown
TILE = "tile"  # list the game by name only
DROP = "drop"  # don't list the game at all

# Why a tile is shown. The website turns these into a sentence.
MATURE = "mature"  # sexual content or nudity, or something as serious
UNCLEAR = "unclear"  # marked mature, and nothing says why
UNKNOWN = "unknown"  # not checked yet
WARNINGS = frozenset({MATURE, UNCLEAR})

# Adults only, in the sexual sense. No reason makes up for these.
_ADULTS_ONLY = re.compile(r"ao|x ?(?:18\+?)?|adults? only\b.*")
# A board can refuse a game for violence too, but then it has to say so itself.
_REFUSED = re.compile(r"rc|objectionable|(?:refused|banned)\b.*")
# What letters stand for. Where a board isn't listed, M is 15, as in Australia.
_GRADE_AGES = {
    "esrb": {"t": 13, "m": 17},
    "cero": {"b": 12, "c": 15, "d": 17, "z": 18},
}
_M = 15
# ESRB's finished ratings. Adults only is left out, and so is "rating pending".
_ESRB_GRADES = frozenset({"e", "e10", "e10+", "t", "m"})


@dataclass(frozen=True)
class Decision:
    verdict: str
    reason: str = ""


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


def _rating_age(board, rating):
    """The youngest age a rating allows, or None when it can't be read."""
    stated = age(rating.get("required_age") or 0)
    if stated is None:
        return None
    grade = words.plain(rating.get("rating")).strip()
    letter = _GRADE_AGES.get(board, {}).get(grade, _M if grade == "m" else 0)
    return max(stated, letter, *map(int, re.findall(r"\d+", grade)), 0)


def _overruled(ratings):
    """The one board whose word for sexual content is outweighed, or None.

    ESRB is the one to go by because it lists even mild suggestive themes. PEGI and
    Australia's board often leave them out, so their silence proves nothing. A rating Steam
    worked out from the developer's own answers is never overruled.
    """
    sexual = [
        board
        for board, rating in ratings.items()
        if not isinstance(rating, dict) or words.is_sexual_note(rating.get("descriptors"))
    ]
    if len(sexual) != 1 or sexual[0] not in config.BROAD_BOARDS:
        return None
    rating, esrb = ratings[sexual[0]], ratings.get("esrb")
    if not isinstance(rating, dict) or _is_generated(rating):
        return None
    if not words.is_only_broadly_sexual(rating.get("descriptors")):
        return None
    if not isinstance(esrb, dict) or _is_generated(esrb):
        return None
    decided = words.plain(esrb.get("rating")).strip() in _ESRB_GRADES
    return sexual[0] if decided and str(esrb.get("descriptors") or "").strip() else None


def _rating_is_adult(board, rating, *, believed=True):
    """Sexual, adults only, unreadable, or refused without a reason that isn't sexual.

    believed: False when its word for sexual content has been overruled.
    """
    if not isinstance(rating, dict) or _rating_age(board, rating) is None:
        return True
    reasons = rating.get("descriptors")
    grade = words.plain(rating.get("rating")).strip()
    if (believed and words.is_sexual_note(reasons)) or _ADULTS_ONLY.fullmatch(grade):
        return True
    refused = str(rating.get("banned") or "0") not in ("0", "false") or _REFUSED.fullmatch(grade)
    return bool(refused) and not words.gives_other_reason(reasons, board=True)


def _is_generated(rating):
    """Steam works some ratings out itself from a questionnaire, and marks a cartoon tower
    defence game as 18. Those ages are skipped. The reasons given with them still count."""
    return str(rating.get("rating_generated") or "0") == "1"


def _has_other_reason(labels, tags, details):
    """Whether something says why a game is mature, and it isn't sexual."""
    if config.VIOLENCE in labels or tags & config.VIOLENT_TAGS:
        return True
    if words.gives_other_reason(details.notes):
        return True
    # "Mild fear" from a rating for young children doesn't explain an 18.
    return any(
        _rating_age(board, rating) >= config.REASON_AGE
        and words.gives_other_reason(rating.get("descriptors"), board=True)
        for board, rating in details.ratings.items()
    )


def judge(item, details, tag_names):
    """item: what the Web API says now, or None. details: what the store page says, or None.

    tag_names: {tag number: name}, a second look at tags in case a number changes.
    """
    labels, tags, names, texts, notes, ratings = set(), set(), [], [], "", {}
    if item is not None:
        labels.update(item.labels)
        tags.update(item.tags)
        names.append(item.name)
        texts.append(item.description)
    if details is not None:
        labels.update(label for label in details.labels or () if isinstance(label, int))
        names.append(details.name)
        texts.append(details.description)
        notes, ratings = details.notes, details.ratings
    tagged = [tag_names.get(tag, "") for tag in tags]
    overruled = _overruled(ratings)

    if labels & config.DROP_LABELS or tags & config.DROP_TAGS:
        return Decision(DROP, MATURE)
    if any(map(words.is_adult_title, names)):
        return Decision(DROP, MATURE)

    # A label that isn't known to be fine counts, even one Steam adds later.
    sexual = (
        labels - {config.VIOLENCE, config.GENERAL_MATURE}
        or tags & config.TILE_TAGS
        or any(map(words.is_sexual, [*names, *texts, *tagged]))
        or words.is_sexual_note(notes)
        or (details is not None and details.sexual_text)
        or any(
            _rating_is_adult(board, rating, believed=board != overruled)
            for board, rating in ratings.items()
        )
    )
    violent = config.VIOLENCE in labels or tags & config.VIOLENT_TAGS
    if sexual or (violent and not config.SHOW_VIOLENT):
        return Decision(TILE, MATURE)

    # Nothing sexual. That only counts if everything that could have warned was there.
    if item is None or details is None or details.appid != item.appid:
        return Decision(TILE, UNKNOWN)
    limit = age(details.required_age)
    if not item.tags or not tag_names or limit is None:
        return Decision(TILE, UNKNOWN)
    if details.labels is None or not all(type(label) is int for label in details.labels):
        return Decision(TILE, UNKNOWN)

    vague = (
        config.GENERAL_MATURE in labels
        or config.MATURE_TAG in tags
        or "mature" in {words.plain(name).strip() for name in tagged}
        or any(map(words.is_vague, [*names, *texts, notes]))
        or limit >= config.ADULT_AGE
        or any(
            _rating_age(board, rating) >= config.ADULT_AGE
            for board, rating in ratings.items()
            if not _is_generated(rating)
        )
    )
    if vague and not config.SHOW_VIOLENT:
        return Decision(TILE, MATURE)
    if vague and not _has_other_reason(labels, tags, details):
        return Decision(TILE, UNCLEAR)
    return Decision(PICTURE)
