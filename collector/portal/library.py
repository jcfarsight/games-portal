"""The nightly job: owned Steam games that still have achievements to earn."""

import time

from . import config, pipeline, safety, steam, web


def _due(games, progress, now):
    """Which games to ask about, most useful first."""
    never, played, old = [], [], []
    for game in games:
        known = progress.get(str(game["appid"]))
        if known is None:
            # Games that say they have stats are far likelier to have achievements.
            never.append((not game.get("has_community_visible_stats"), game["appid"]))
        elif (game.get("rtime_last_played") or 0) + 86400 > known["checked"]:
            played.append((known["checked"], game["appid"]))
        elif known["checked"] < now - config.ACHIEVEMENTS_REFRESH_DAYS * 86400:
            old.append((known["checked"], game["appid"]))
    return [appid for group in (never, played, old) for _, appid in sorted(group)]


def refresh_progress(games, progress, now, key, steam_id, *, clock=time.monotonic):
    """Ask Steam about the games that need it, within this run's limits."""
    owned = {str(game["appid"]) for game in games}
    progress = {appid: known for appid, known in progress.items() if appid in owned}
    started, failures = clock(), 0
    for appid in _due(games, progress, now)[: config.ACHIEVEMENTS_PER_RUN]:
        if clock() - started > config.ACHIEVEMENTS_SECONDS:
            break
        try:
            unlocked, total = steam.achievements(key, steam_id, appid)
        except web.FetchError as error:
            pipeline.log(f"achievements for {appid}: {error}")
            failures += 1
            if failures == 10:
                pipeline.log("Steam isn't answering, so the rest wait for the next run")
                break
            continue
        failures = 0
        progress[str(appid)] = {"unlocked": unlocked, "total": total, "checked": now}
    return progress


def _publish_problem(storage, now, message):
    """Say what's wrong, and keep showing the last good list."""
    used = pipeline.read_notes(storage, "library").get("covers") or {}
    previous = storage.read_published("library") or {}
    pipeline.publish(
        storage,
        "library",
        {
            "version": 1,
            "generated": previous.get("generated", 0),
            "checked": now,
            "message": message,
            "pending": previous.get("pending", 0),
            "games": previous.get("games") or [],
        },
        {known.get("name") for known in used.values()},
    )
    return {"message": message}


def run(storage, now, *, steam_key=None, steam_id=None, pause=time.sleep):
    if not steam_key or not steam_id:
        return _publish_problem(
            storage, now, "Your Steam key and Steam ID haven't been added to AWS yet."
        )
    saved = pipeline.read_notes(storage, "library")
    progress = saved.get("progress") or {}
    try:
        games = steam.owned_games(steam_key, steam_id)
        progress = refresh_progress(games, progress, now, steam_key, steam_id)
    except steam.LibraryError as error:
        return _publish_problem(storage, now, str(error))
    except web.FetchError as error:
        pipeline.log(f"library: {error}")
        return _publish_problem(storage, now, "Steam didn't answer last night.")

    owned = {game["appid"]: game for game in games}
    unfinished = [
        appid
        for appid in owned
        if (known := progress.get(str(appid))) and known["unlocked"] < known["total"]
    ]
    # Recently played games get their pictures looked up first.
    unfinished.sort(key=lambda appid: (-(owned[appid].get("rtime_last_played") or 0), appid))
    try:
        current = steam.items(unfinished, steam_key)
    except web.FetchError as error:
        pipeline.log(f"labels: {error}")
        current = {}
    details = pipeline.refresh_details(
        unfinished, saved.get("details") or {}, now, refresh_hours=72, pause=pause
    )
    cover_store = pipeline.Covers(storage, storage.hidden(), saved.get("covers") or {})

    entries = []
    for appid in unfinished:
        item = current.get(appid)
        found = pipeline.details_from_state(appid, details.get(str(appid)), now)
        # A game that has left the store still belongs in the list, by name.
        shown = item or steam.Item(
            appid=appid,
            name=str(owned[appid].get("name") or f"Steam game {appid}"),
            type=steam.GAME,
            labels=frozenset(),
            tags=(),
        )
        decision = safety.judge(item, found)
        if safety.DROP in (decision.verdict, safety.judge(shown, None).verdict):
            continue
        known = progress[str(appid)]
        entries.append(
            pipeline.entry_for(
                shown,
                found,
                decision,
                cover_store,
                {},
                unlocked=known["unlocked"],
                total=known["total"],
                hours=round((owned[appid].get("playtime_forever") or 0) / 60, 1),
                lastPlayed=owned[appid].get("rtime_last_played") or 0,
            )
        )

    pending = sum(1 for appid in owned if str(appid) not in progress)
    storage.write_state(
        "library",
        {
            "version": pipeline.STATE_VERSION,
            "progress": progress,
            "details": details,
            "covers": cover_store.used,
        },
    )
    pipeline.publish(
        storage,
        "library",
        {
            "version": 1,
            "generated": now,
            "checked": now,
            "message": "",
            "pending": pending,
            "games": entries,
        },
        cover_store.touched,
    )
    return {"games": len(entries), "pending": pending}
