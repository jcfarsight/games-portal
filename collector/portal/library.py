"""The nightly job: owned Steam games that still have achievements to earn."""

import time

from . import config, pipeline, safety, steam, web


STEAM_SILENT = "Steam didn't answer last night, so this is the list from before."


def _due(games, progress, now):
    """Which games to ask about, most useful first."""
    never, played, old, failed = [], [], [], []
    for game in games:
        known = progress.get(str(game["appid"])) or {}
        checked, tried = known.get("checked", 0), known.get("tried", 0)
        if not checked and not tried:
            # Games that say they have stats are far likelier to have achievements.
            never.append((not game.get("has_community_visible_stats"), game["appid"]))
        elif not checked:
            # These go last, so they can't hold up the others. A private one is only
            # tried again once a week.
            if not known.get("private") or tried < now - 7 * 86400:
                failed.append((tried, game["appid"]))
        elif (game.get("rtime_last_played") or 0) + 86400 > checked:
            played.append((checked, game["appid"]))
        elif checked < now - config.ACHIEVEMENTS_REFRESH_DAYS * 86400:
            old.append((checked, game["appid"]))
    return [appid for group in (never, played, old, failed) for _, appid in sorted(group)]


def refresh_progress(games, progress, now, key, steam_id, *, clock=time.monotonic):
    """Ask Steam about the games that need it, within this run's limits."""
    owned = {str(game["appid"]) for game in games}
    progress = {appid: known for appid, known in progress.items() if appid in owned}
    # Steam says "private" for one game marked private as well as for a whole profile.
    # It's only the profile when no game has ever answered.
    answered = any("checked" in known for known in progress.values())
    started, failures, private = clock(), 0, 0
    for appid in _due(games, progress, now)[: config.ACHIEVEMENTS_PER_RUN]:
        if clock() - started > config.ACHIEVEMENTS_SECONDS:
            break
        try:
            unlocked, total = steam.achievements(key, steam_id, appid)
        except steam.LibraryError:
            progress[str(appid)] = {**progress.get(str(appid), {}), "tried": now, "private": True}
            private += 1
            if private == 10 and not answered:
                break
            continue
        except web.FetchError as error:
            pipeline.log(f"achievements for {appid}: {error}")
            progress[str(appid)] = {**progress.get(str(appid), {}), "tried": now}
            failures += 1
            if failures == 10:
                pipeline.log("Ten failures in a row, so the rest wait for the next run")
                break
            continue
        failures, answered = 0, True
        progress[str(appid)] = {"unlocked": unlocked, "total": total, "checked": now}
    if private and not answered:
        raise steam.LibraryError(steam.PRIVATE)
    return progress


def _publish_problem(storage, now, message):
    """Say what's wrong, and keep showing the last good list."""
    used = pipeline.read_notes(storage, "library").get("covers") or {}
    previous = storage.read_published("library") or {}
    games = previous.get("games") or []
    if now - previous.get("generated", 0) > config.DETAILS_MAX_AGE_HOURS * 3600:
        # Nobody has checked these pictures for too long.
        for game in games:
            if game.get("cover"):
                game["cover"], game["tileReason"] = None, safety.UNKNOWN
    pipeline.publish(
        storage,
        "library",
        {
            "version": 1,
            "generated": previous.get("generated", 0),
            "checked": now,
            "message": message,
            "pending": previous.get("pending", 0),
            "games": games,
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
        return _publish_problem(storage, now, STEAM_SILENT)

    owned = {game["appid"]: game for game in games}
    unfinished = [
        appid
        for appid in owned
        if (known := progress.get(str(appid), {})) and known.get("unlocked", 0) < known.get("total", 0)
    ]
    # Recently played games get their pictures looked up first.
    unfinished.sort(key=lambda appid: (-(owned[appid].get("rtime_last_played") or 0), appid))
    try:
        current = steam.items(unfinished)
    except web.FetchError as error:
        # Without labels, an adult game couldn't be left out.
        pipeline.log(f"labels: {error}")
        return _publish_problem(storage, now, STEAM_SILENT)
    details = pipeline.refresh_details(
        unfinished,
        pipeline.with_newer_details(saved, storage, "games"),
        now,
        limit=config.LIBRARY_DETAILS_PER_RUN,
        refresh_hours=72,
        pause=pause,
    )
    tag_names = pipeline.read_tag_names(saved)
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
        decision = pipeline.decide(item, shown, found, tag_names)
        if decision.reason in safety.WARNINGS:
            cover_store.refused.add(appid)
        if decision.verdict == safety.DROP:
            continue
        known = progress[str(appid)]
        entries.append(
            pipeline.entry_for(
                shown,
                found,
                decision,
                cover_store,
                tag_names,
                unlocked=known["unlocked"],
                total=known["total"],
                hours=round((owned[appid].get("playtime_forever") or 0) / 60, 1),
                lastPlayed=owned[appid].get("rtime_last_played") or 0,
            )
        )

    waiting = [progress.get(str(appid), {}) for appid in owned]
    pending = sum(1 for known in waiting if "checked" not in known and "private" not in known)
    storage.write_state(
        "library",
        {
            "version": pipeline.STATE_VERSION,
            "progress": progress,
            "details": details,
            "covers": cover_store.used,
            "tagNames": tag_names,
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
        cover_store.refused,
    )
    return {"games": len(entries), "pending": pending}
