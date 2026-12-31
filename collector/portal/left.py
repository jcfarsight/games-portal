"""The second nightly job: which achievements are left in each unfinished game.

It starts from the list that library.py has just published, and asks Steam's Web API about
each game. Nobody has judged the answers: they can say that hardly anyone has an achievement,
or that its own words name a DLC, and no more than that. Hints, and whether something is really
broken, come from the research you add on the page. See README.md.
"""

import re
import time
from collections import namedtuple

from . import config, pipeline, steam, web, words

# Change this when a fix here has to reach the games that were looked up before it. They are all
# asked about again, without the 30 days' wait.
LOOK_UP_VERSION = 1

# DLC that holds nothing to earn achievements in.
_EXTRAS = re.compile(
    r"\b(?:soundtrack|ost|art ?book|wallpapers?|supporter|donation|season pass|upgrade|bundle)\b", re.I
)


# "Rain: Downpour Expansion" is called Downpour in the game.
_KIND = re.compile(r"(?:\s+(?:dlc|expansion(?: pack)?))+$", re.I)


def _addons(details, appid):
    """The DLC numbers noted from the game's store page, or None when it hasn't been read."""
    known = details.get(str(appid)) or {}
    return sorted(known["addons"]) if "addons" in known else None


def _due(games, known, details, now):
    """Which games to ask about: the closest to finished first, and failures last."""
    fresh, old, failed = [], [], []
    for game in games:
        saved = known.get(str(game["appid"])) or {}
        place = (game["total"] - game["unlocked"], game["appid"])
        addons = _addons(details, game["appid"])
        if saved.get("tried", 0) > saved.get("checked", 0):
            failed.append((saved["tried"], game))
        elif (
            saved.get("version") != LOOK_UP_VERSION
            or saved.get("listed") != [game["unlocked"], game["total"]]
            or (addons is not None and addons != saved.get("addons"))
        ):
            fresh.append((place, game))
        elif saved.get("again", 0) <= now:
            old.append((saved["again"], game))
    return [
        game
        for group in (fresh, old, failed)
        for _, game in sorted(group, key=lambda entry: (entry[0], entry[1]["appid"]))
    ]


def _plain(name):
    return re.sub("[™®©]", "", name).replace("’", "'").strip()


def addon_named_in(text, title, addons):
    """The DLC that an achievement's own words name, or None.

    "Rain World: Downpour" is looked for as "Downpour", with its capital, so that an
    everyday word in a sentence doesn't count.
    """
    start = re.compile(rf"{re.escape(_plain(title))}(?!\w)[\s:–—-]*", re.I)
    for addon in addons:
        name = start.sub("", _plain(addon.name), count=1).strip()
        name = _KIND.sub("", name)
        if len(name) < 4 or _EXTRAS.search(name) or words.is_sexual(addon.name):
            continue
        if re.search(rf"(?<!\w){re.escape(name)}(?!\w)", _plain(text)):
            return {"appid": addon.appid, "name": addon.name}
    return None


def _entry(achievement, share, others, title, addons):
    covered = words.is_sexual(f"{achievement.name}. {achievement.description}")
    return {
        "id": achievement.id,
        "name": "" if covered else achievement.name,
        "description": "" if covered else achievement.description,
        "covered": covered,
        "share": share,
        # Steam rounds to one decimal place. When it shows 0.0% for a whole game, nobody
        # plays it, which says nothing about one achievement.
        "nobody": share == 0 and others >= 1,
        "addon": addon_named_in(f"{achievement.name}. {achievement.description}", title, addons),
    }


# A DLC whose name is only known from last time.
Addon = namedtuple("Addon", "appid name")


def _reason(error):
    # Only these two are known to keep the key out of their message.
    known = isinstance(error, (web.FetchError, steam.LibraryError))
    return error if known else type(error).__name__


def look_up(game, addon_ids, key, steam_id, last):
    """(what the page shows for one game, whether every part of it was there)

    last: what was published last time, which stands in for a missing part.
    """
    appid = game["appid"]
    achievements = steam.achievements_left(key, steam_id, appid)
    missing = set()

    def optional(name, ask, otherwise):
        try:
            return ask()
        except Exception as error:  # the list is worth having without this part
            pipeline.log(f"{name} for {appid}: {_reason(error)}")
            missing.add(name)
            return otherwise

    shares = optional("percentages", lambda: steam.shares(appid), {})
    guides = optional("guides", lambda: steam.guides(key, appid), [])
    addons = optional("DLC", lambda: list(steam.items(addon_ids[:100]).values()), [])
    before = {entry["id"]: entry for entry in last.get("left") or []}
    # Steam leaves out DLC that it no longer sells, without saying so. An achievement can still
    # need it, so the names in the last file count as well.
    named = {entry["addon"]["appid"]: entry["addon"]["name"] for entry in before.values() if entry["addon"]}
    for addon in addons:
        named.pop(addon.appid, None)
    addons += [Addon(*addon) for addon in sorted(named.items())]
    most = max(shares.values(), default=0)
    left = [
        _entry(one, shares.get(one.id), most, game["title"], addons) for one in achievements
    ]
    if "percentages" in missing:
        for entry in left:
            if old := before.get(entry["id"]):
                entry["share"], entry["nobody"] = old["share"], old["nobody"]
    if "guides" in missing:
        guides = last.get("guides") or []
    # The easiest first. Those without a percentage go last.
    left.sort(key=lambda entry: (entry["share"] is None, -(entry["share"] or 0), entry["name"]))
    return {"left": left, "guides": guides}, not missing


def run(storage, now, *, steam_key=None, steam_id=None, clock=time.monotonic):
    published = storage.read_published("library") or {}
    games = [
        {**game, "appid": int(game["id"].removeprefix("steam-"))} for game in published.get("games") or []
    ]
    if not games or not steam_key or not steam_id:
        # The library job says what's wrong. Nothing is deleted on the strength of an empty list.
        return {"games": 0}
    listed = {str(game["appid"]) for game in games}
    known = pipeline.read_notes(storage, "left").get("games") or {}
    known = {appid: saved for appid, saved in known.items() if appid in listed}
    details = pipeline.read_notes(storage, "library").get("details") or {}

    started, failures, done, with_guides = clock(), 0, 0, 0
    for game in _due(games, known, details, now)[: config.LEFT_PER_RUN]:
        if clock() - started > config.LEFT_SECONDS:
            break
        appid = game["appid"]
        addons = _addons(details, appid)
        if addons is None:
            # The store page has gone or hasn't been read. The numbers from last time still count.
            addons = (known.get(str(appid)) or {}).get("addons")
        try:
            found, complete = look_up(
                game,
                addons or [],
                steam_key,
                steam_id,
                storage.read_published(f"left/{appid}") or {},
            )
        except Exception as error:  # one odd game must not stop the rest
            pipeline.log(f"achievements left in {appid}: {_reason(error)}")
            known[str(appid)] = {**known.get(str(appid), {}), "tried": now}
            failures += 1
            if failures == 10:
                pipeline.log("Ten failures in a row, so the rest wait for the next run")
                break
            continue
        failures = 0
        done += 1
        with_guides += bool(found["guides"])
        storage.publish_left(appid, {"version": 1, "checked": now, **found})
        known[str(appid)] = {
            "version": LOOK_UP_VERSION,
            "checked": now,
            # A part that was missing is asked for again after a week.
            "again": now + (config.LEFT_REFRESH_DAYS if complete else 7) * 86400,
            "listed": [game["unlocked"], game["total"]],
            "addons": addons,
            "flags": {
                # Those that can be looked up, which takes a name.
                "left": [one["id"] for one in found["left"] if not one["covered"]],
                "nobody": [one["id"] for one in found["left"] if one["nobody"]],
                "addon": [one["id"] for one in found["left"] if one["addon"]],
            },
        }

    storage.write_state("left", {"version": pipeline.STATE_VERSION, "games": known})
    pending = sum(1 for appid in listed if appid not in known)
    storage.publish(
        "left",
        {
            "version": 1,
            "generated": now,
            "pending": pending,
            "games": {appid: saved["flags"] for appid, saved in known.items() if "flags" in saved},
        },
    )
    for appid in storage.left():
        if str(appid) not in listed:
            storage.delete_left(appid)
    return {"games": done, "withGuides": with_guides, "pending": pending}
