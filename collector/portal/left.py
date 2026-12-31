"""The second nightly job: which achievements are left in each unfinished game.

It starts from the list that library.py has just published. Everything here comes from
Steam's Web API, so nobody has judged it: it can say that hardly anyone has an achievement,
or that its description names a DLC, and no more than that. Hints, and whether something is
really broken, come from the research you add on the page. See README.md.
"""

import re
import time

from . import config, pipeline, steam, web, words

# DLC that holds nothing to earn achievements in.
_EXTRAS = re.compile(
    r"\b(?:soundtrack|ost|art ?book|wallpapers?|supporter|donation|season pass|upgrade|bundle)\b", re.I
)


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
            saved.get("listed") != [game["unlocked"], game["total"]]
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


def addon_named_in(text, title, addons):
    """The DLC that an achievement's own words name, or None.

    "Rain World: Downpour" is looked for as "Downpour", with its capital, so that an
    everyday word in a sentence doesn't count.
    """
    start = re.compile(rf"{re.escape(re.sub('[™®©]', '', title).strip())}(?!\w)[\s:–—-]*", re.I)
    for addon in addons:
        name = start.sub("", re.sub("[™®©]", "", addon.name).strip(), count=1).strip()
        if len(name) < 4 or _EXTRAS.search(name) or words.is_sexual(addon.name):
            continue
        if re.search(rf"(?<!\w){re.escape(name)}(?!\w)", text):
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


def look_up(game, addon_ids, key, steam_id):
    """(what the page shows for one game, whether every part of it was there)"""
    appid = game["appid"]
    achievements = steam.achievements_left(key, steam_id, appid)
    complete = True

    def optional(name, ask, otherwise):
        nonlocal complete
        try:
            return ask()
        except web.FetchError as error:
            pipeline.log(f"{name} for {appid}: {error}")
            complete = False
            return otherwise

    shares = optional("percentages", lambda: steam.shares(appid), {})
    guides = optional("guides", lambda: steam.guides(key, appid), [])
    addons = optional("DLC", lambda: list(steam.items(addon_ids[:100]).values()), [])
    most = max(shares.values(), default=0)
    left = [
        _entry(one, shares.get(one.id), most, game["title"], addons) for one in achievements
    ]
    # The easiest first. Those without a percentage go last.
    left.sort(key=lambda entry: (entry["share"] is None, -(entry["share"] or 0), entry["name"]))
    return {"left": left, "guides": guides}, complete


def _count(saved, research):
    """How many of the achievements left in a game have each label.

    What was researched replaces what this job could only suspect.
    """
    counts = {"broken": 0, "maybeBroken": 0, "addon": 0, "maybeAddon": 0}
    for one in saved.get("left") or []:
        found = research.get(one["id"]) or {}
        broken = found.get("broken") or ("maybe" if one["nobody"] else "no")
        if broken != "no":
            counts["broken" if broken == "yes" else "maybeBroken"] += 1
        if "addon" in found:
            counts["addon"] += bool(found["addon"])
        else:
            counts["maybeAddon"] += one["addon"]
    return counts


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
        try:
            found, complete = look_up(game, addons or [], steam_key, steam_id)
        except (web.FetchError, steam.LibraryError) as error:
            pipeline.log(f"achievements left in {appid}: {error}")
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
            "checked": now,
            # A part that was missing is asked for again after a week.
            "again": now + (config.LEFT_REFRESH_DAYS if complete else 7) * 86400,
            "listed": [game["unlocked"], game["total"]],
            "addons": addons,
            "left": [
                {"id": one["id"], "nobody": one["nobody"], "addon": bool(one["addon"])}
                for one in found["left"]
            ],
        }

    storage.write_state("left", {"version": pipeline.STATE_VERSION, "games": known})
    # {game: {achievement: what was found out}}, saved by the page.
    research = (storage.read_published("research") or {}).get("games") or {}
    pending = sum(1 for appid in listed if "checked" not in known.get(appid, {}))
    storage.publish(
        "left",
        {
            "version": 1,
            "generated": now,
            "pending": pending,
            "games": {appid: _count(saved, research.get(appid) or {}) for appid, saved in known.items()},
        },
    )
    for appid in storage.left():
        if str(appid) not in listed:
            storage.delete_left(appid)
    return {"games": done, "withGuides": with_guides, "pending": pending}
