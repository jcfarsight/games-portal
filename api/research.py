"""Checks a file of research before it's saved. README.md describes what's in one.

The rules that matter: nothing is called broken without a reason and a source, no hint or DLC
comes without a source, and only the fields named here are kept.
"""

import re
import urllib.parse
from datetime import date

GAMES = 5000
ACHIEVEMENTS = 10000  # in one game, and a few games do have thousands
APPID = re.compile(r"[1-9][0-9]{0,9}")

# Stricter than the browser is, so that every source saved can also be shown.
HOST = re.compile(r"(?:[a-z0-9](?:[a-z0-9-]*[a-z0-9])?\.)+[a-z][a-z0-9-]*[a-z0-9]")


class Refused(Exception):
    """What's wrong with the file, in words for the page."""


def _writable(value):
    """JSON can hold half a character, which can't be saved."""
    try:
        value.encode()
    except UnicodeEncodeError:
        return False
    return True


def _text(value, longest, where):
    if not isinstance(value, str) or not value.strip() or len(value) > longest:
        raise Refused(f"{where} has to be text of up to {longest} characters.")
    if not _writable(value):
        raise Refused(f"{where} has a broken character in it.")
    return " ".join(value.split())


def _day(value, where):
    try:
        if not re.fullmatch(r"\d{4}-\d\d-\d\d", value):
            raise ValueError
        return date.fromisoformat(value).isoformat()
    except (TypeError, ValueError):
        raise Refused(f"{where} needs the day it was checked, such as 2027-01-31.") from None


def _address(value, where):
    try:
        parts = urllib.parse.urlsplit(value)
        fine = (
            len(value) <= 500
            and _writable(value)
            and not re.search(r"[\s\\\x00-\x1f]", value)
            and parts.scheme == "https"
            and parts.username is None
            and parts.port is None
            and HOST.fullmatch(parts.hostname or "")
        )
    except (TypeError, ValueError, AttributeError):
        fine = False
    if not fine:
        raise Refused(f"{where} has a source that isn't an ordinary https address.")
    return value


def _sources(value, where):
    if not isinstance(value, list) or not 1 <= len(value) <= 5:
        raise Refused(f"{where} needs between one and five sources.")
    if not all(isinstance(one, dict) for one in value):
        raise Refused(f"{where} has a source without a title and an address.")
    return [
        {"title": _text(one.get("title"), 150, f"{where}: a source's title"), "url": _address(one.get("url"), where)}
        for one in value
    ]


def _addon(value, where):
    if value is None:
        return None  # looked into, and none is needed
    if not isinstance(value, dict):
        raise Refused(f"{where} has a DLC without a name.")
    clean = {"name": _text(value.get("name"), 150, f"{where}: the DLC's name")}
    if value.get("appid") is not None:
        if type(value["appid"]) is not int or not APPID.fullmatch(str(value["appid"])):
            raise Refused(f"{where} has a DLC number that isn't one of Steam's.")
        clean["appid"] = value["appid"]
    return clean


def _achievement(found, where):
    if not isinstance(found, dict):
        raise Refused(f"{where} isn't in the right shape.")
    clean = {"checked": _day(found.get("checked"), where)}
    if found.get("hint") is not None:
        clean["hint"] = _text(found["hint"], 600, f"{where}: the hint")
    if found.get("broken") is not None:
        if found["broken"] not in ("yes", "maybe", "no"):
            raise Refused(f'{where}: "broken" has to be yes, maybe or no.')
        clean["broken"] = found["broken"]
        if found["broken"] != "no" or found.get("why") is not None:
            clean["why"] = _text(found.get("why"), 400, f"{where}: the reason it's called broken")
    elif found.get("why") is not None:
        raise Refused(f'{where} has a reason, but doesn\'t say whether it\'s broken: yes, maybe or no.')
    if "addon" in found:
        clean["addon"] = _addon(found["addon"], where)
    claims = "hint" in clean or clean.get("broken") in ("yes", "maybe") or clean.get("addon")
    if claims or found.get("sources"):
        clean["sources"] = _sources(found.get("sources"), where)
    return clean


def check(games):
    """The games with only what belongs in them, or Refused."""
    if not isinstance(games, dict) or not games:
        raise Refused("There are no games in this file.")
    if len(games) > GAMES:
        raise Refused(f"This file has more than {GAMES} games in it.")
    clean = {}
    for appid, achievements in games.items():
        where = f"Game {appid[:20]}"
        if not APPID.fullmatch(appid):
            raise Refused(f"{where} isn't one of Steam's games.")
        if not isinstance(achievements, dict):
            raise Refused(f"{where} needs a list of achievements.")
        if len(achievements) > ACHIEVEMENTS:
            raise Refused(f"{where} has more than {ACHIEVEMENTS} achievements in it.")
        # The ids are kept exactly as they are, because they have to match Steam's.
        if not all(name and len(name) <= 200 and _writable(name) for name in achievements):
            raise Refused(f"{where} has an achievement without a usable id.")
        clean[appid] = {
            name: _achievement(found, f"{where}, {name[:60]}") for name, found in achievements.items()
        }
    return clean
