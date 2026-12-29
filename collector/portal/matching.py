"""Finds a game from another store on Steam.

Epic, GOG and Amazon publish no detailed content labels, so their games borrow
Steam's. A wrong match is worse than none: the names have to be the same, and only
one Steam game may have that name.

A post that links to a game's Steam page settles which one it means, but the name still
has to be the same.

The picture is always the one from the Steam page whose labels were checked, never
one from the other store. So even a wrong match can't show an unchecked picture.
"""

import re

from . import steam
from .safety import plain


def same_name(text):
    text = plain(text).replace("&", " and ")
    text = re.sub(r"[™®©'’`]", "", text)
    # NFKD turns the trademark sign into the letters "tm".
    text = re.sub(r"(?<=\w)tm\b", "", text) if "tm" in text else text
    return " ".join(re.findall(r"\w+", text))


def pick(title, candidates):
    wanted = same_name(title)
    if len(wanted) < 3:
        return None
    matches = {
        item.appid: item
        for item in candidates
        if item.type == steam.GAME and same_name(item.name) == wanted
    }
    return next(iter(matches.values())) if len(matches) == 1 else None


def find(title, linked=()):
    """linked: Steam ids named alongside the game, tried before a search."""
    if linked:
        match = pick(title, steam.items(linked).values())
        if match:
            return match
    return pick(title, steam.search(title))
