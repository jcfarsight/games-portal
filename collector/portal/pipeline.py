"""The job that runs every few hours: collect games, check them, publish the list."""

import time

from . import config, covers, matching, ratings, safety, steam, stores, web

LABELS = {
    "steam_new": "New on Steam",
    "steam": "Steam giveaways",
    "epic": "Epic",
    "gog": "GOG",
    "itad": "IsThereAnyDeal",
}


# Change this when the saved notes change shape. Notes from another version are
# ignored, and the next few runs fill them in again.
STATE_VERSION = 1


def read_notes(storage, name):
    saved = storage.read_state(name) or {}
    return saved if saved.get("version") == STATE_VERSION else {}


def log(message):
    print(message, flush=True)


def details_to_state(details, now):
    return {
        "checked": now,
        "name": details.name,
        "required_age": details.required_age,
        "labels": details.labels,
        "notes": details.notes,
        "ratings": details.ratings,
        "description": details.description,
        "header_image": details.header_image,
    }


def details_from_state(appid, saved, now):
    """Saved store details, or None when they are missing or too old to trust."""
    if not saved or saved.get("missing"):
        return None
    if now - saved.get("checked", 0) > config.DETAILS_MAX_AGE_HOURS * 3600:
        return None
    fields = {key: value for key, value in saved.items() if key != "checked"}
    try:
        return steam.Details(appid=appid, **fields)
    except TypeError:
        # Written by a different version of the collector.
        return None


def refresh_details(
    appids, saved, now, *, refresh_hours=config.DETAILS_REFRESH_HOURS, pause=time.sleep
):
    """Look up the store page of the games that need it most. Returns the updated notes."""
    fresh = now - refresh_hours * 3600
    keep = {str(appid): saved[str(appid)] for appid in appids if str(appid) in saved}
    due = [
        appid
        for appid in dict.fromkeys(appids)
        if keep.get(str(appid), {}).get("checked", 0) <= fresh
    ]
    # Games never looked up come first, in the order given, then the oldest.
    due.sort(key=lambda appid: keep.get(str(appid), {}).get("checked", 0))
    failures = 0
    for appid in due[: config.DETAILS_PER_RUN]:
        try:
            keep[str(appid)] = details_to_state(steam.details(appid), now)
            failures = 0
        except steam.NoStorePage:
            keep[str(appid)] = {"checked": now, "missing": True}
            failures = 0
        except web.FetchError as error:
            log(f"details for {appid}: {error}")
            failures += 1
            if failures == 5:
                log("Steam's store isn't answering, so the rest wait for the next run")
                break
        pause(config.DETAILS_PAUSE_SECONDS)
    return keep


class Covers:
    """Shows a saved cover when there is one, and fetches it when there isn't."""

    def __init__(self, storage, hidden, saved):
        self.storage = storage
        self.hidden = hidden
        self.saved = saved  # {appid: {"address": ..., "name": ...}}
        self.files = set(storage.covers())
        self.used = {}
        # Every file this job has had a hand in, now or on its last run.
        self.touched = {known.get("name") for known in saved.values()}

    def get(self, appid, address):
        """(name, "") for a cover, or (None, reason) for a tile."""
        if appid in self.hidden:
            return None, "hidden"
        known = self.saved.get(str(appid)) or {}
        if known.get("address") == address and known.get("name") in self.files:
            self.used[str(appid)] = known
            return known["name"], ""
        try:
            name, data, content_type = covers.fetch(address, appid)
            self.storage.save_cover(name, data, content_type)
        except Exception as error:  # any trouble at all means no picture
            log(f"cover for {appid}: {type(error).__name__}: {error}")
            return None, "error"
        self.files.add(name)
        self.touched.add(name)
        self.used[str(appid)] = {"address": address, "name": name}
        return name, ""


def entry_for(item, details, decision, cover_store, tag_names, **more):
    """One game as the website sees it."""
    cover, tile_reason = None, decision.reason
    if decision.verdict == safety.PICTURE:
        cover, tile_reason = cover_store.get(item.appid, details.header_image)
    tags = [tag_names[tag] for tag in item.tags if tag in tag_names]
    return {
        "id": f"steam-{item.appid}",
        "pictureKey": f"steam-{item.appid}",
        "store": "steam",
        "title": item.name,
        "url": item.url,
        "steamUrl": item.url,
        "kind": "addon" if item.type == steam.ADDON else "game",
        "starts": 0,
        "ends": 0,
        "posted": 0,
        "worth": item.worth,
        "released": item.released,
        "singlePlayer": config.SINGLE_PLAYER in item.categories,
        "achievements": config.ACHIEVEMENTS in item.categories,
        "tasteTags": [name for tag, name in config.TASTE_TAGS.items() if tag in item.tags],
        # A mature game's own description can be as explicit as its pictures.
        "description": "" if decision.reason == safety.MATURE else item.description,
        "tags": [] if decision.reason == safety.MATURE else tags[:5],
        "cover": f"{covers.FOLDER}{cover}" if cover else None,
        "tileReason": "" if cover else tile_reason,
        "ratings": ratings.summarise(details.ratings) if details else [],
        "requiredAge": safety.age(details.required_age) or 0 if details else 0,
        "prime": False,
        **more,
    }


def _unmatched(offer):
    """A game from another store that has no certain match on Steam."""
    return {
        "id": f"{offer['store']}-{offer['url']}-{offer['title']}",
        "pictureKey": "",
        "store": offer["store"],
        "title": offer["title"],
        "url": offer["url"],
        "steamUrl": "",
        "kind": "game",
        "starts": offer["starts"],
        "ends": offer["ends"],
        "posted": offer["posted"],
        "worth": "",
        "released": 0,
        "singlePlayer": None,
        "achievements": None,
        "tasteTags": [],
        "description": "",
        "tags": [],
        "cover": None,
        "tileReason": safety.UNKNOWN,
        "ratings": [],
        "requiredAge": 0,
        "prime": offer["prime"],
    }


def _item_to_state(item):
    return {
        **item.__dict__,
        "labels": sorted(item.labels),
        "tags": list(item.tags),
        "categories": sorted(item.categories),
    }


def _item_from_state(saved):
    return steam.Item(
        **{
            **saved,
            "labels": frozenset(saved["labels"]),
            "tags": tuple(saved["tags"]),
            "categories": frozenset(saved["categories"]),
        }
    )


def _collect(name, fetch, saved, status, now):
    """Run one source. If it fails, use its last good answer while that is recent."""
    previous = saved.get(name) or {}
    try:
        entries = fetch()
        saved[name] = {"updated": now, "entries": entries}
        status.append({"id": name, "label": LABELS[name], "ok": True, "updated": now})
        return entries
    except Exception as error:  # one broken store must not take the others down
        log(f"{name}: {type(error).__name__}: {error}")
        updated = previous.get("updated", 0)
        status.append({"id": name, "label": LABELS[name], "ok": False, "updated": updated})
        if now - updated <= config.SOURCE_MAX_AGE_HOURS * 3600:
            return previous.get("entries") or []
        return []


def _is_over(offer, now):
    if offer["ends"]:
        return offer["ends"] <= now
    return bool(offer["posted"]) and offer["posted"] < now - config.POST_MAX_AGE_HOURS * 3600


def _match_offers(offers, matches, now, key):
    """The Steam id for each offer, or 0. Good matches are remembered."""
    found = {}
    for offer in offers:
        name = f"{offer['store']}|{offer['url']}|{offer['title']}"
        known = matches.get(name) or {}
        if known.get("appid") or now - known.get("checked", 0) < 86400:
            found[name] = known
            offer["appid"] = known.get("appid", 0)
            continue
        try:
            match = matching.find(offer["title"], offer["linked"], key)
        except web.FetchError as error:
            log(f"match for {offer['title']}: {error}")
            offer["appid"] = 0
            continue
        offer["appid"] = match.appid if match else 0
        found[name] = {"appid": offer["appid"], "checked": now}
    return found


def run(storage, now, *, steam_key=None, itad_key=None, pause=time.sleep):
    saved = read_notes(storage, "games")
    sources = saved.get("sources") or {}
    status = []

    def steam_list(name, fetch):
        entries = _collect(
            name, lambda: [_item_to_state(item) for item in fetch(now, steam_key)], sources, status, now
        )
        return [_item_from_state(entry) for entry in entries]

    newest = steam_list("steam_new", steam.newest_free)
    given_away = [item for item in steam_list("steam", steam.giveaways) if item.free_ends > now]
    offers = _collect("epic", lambda: stores.epic(now), sources, status, now)
    offers = offers + _collect("gog", lambda: stores.gog(now), sources, status, now)
    if itad_key:
        offers = _collect("itad", lambda: stores.itad(now, itad_key), sources, status, now) + offers
    offers = [
        offer
        for offer in offers
        if not _is_over(offer, now) and not offer["adult"] and not safety.adult_title(offer["title"])
    ]

    matches = _match_offers(offers, saved.get("matches") or {}, now, steam_key)

    # Labels can change after a game is listed, so every game is asked about again
    # on every run. A game Steam won't answer for has no labels and gets a tile.
    wanted = [item.appid for item in given_away]
    wanted += [offer["appid"] for offer in offers if offer["appid"]]
    wanted += [item.appid for item in newest]
    try:
        current = steam.items(wanted, steam_key)
    except web.FetchError as error:
        log(f"labels: {error}")
        current = {}
    details = refresh_details(wanted, saved.get("details") or {}, now, pause=pause)
    try:
        tag_names = steam.tag_names(steam_key)
    except web.FetchError as error:
        log(f"tag names: {error}")
        tag_names = {}

    cover_store = Covers(storage, storage.hidden(), saved.get("covers") or {})

    def build(appid, fallback=None, **more):
        """An entry, or None when the game must not be listed."""
        item = current.get(appid)
        found = details_from_state(appid, details.get(str(appid)), now)
        decision = safety.judge(item, found)
        if decision.verdict == safety.DROP:
            return None
        shown = item or fallback
        if shown is None:
            return None
        if item is None and safety.judge(shown, None).verdict == safety.DROP:
            return None
        return entry_for(shown, found, decision, cover_store, tag_names, **more)

    giveaways, seen = [], set()
    for item in given_away:
        entry = build(item.appid, item, ends=item.free_ends, worth=item.worth)
        if entry:
            giveaways.append(entry)
    for offer in offers:
        entry = None
        if offer["appid"] and offer["appid"] in current:
            entry = build(
                offer["appid"],
                id=f"{offer['store']}-{offer['appid']}",
                store=offer["store"],
                url=offer["url"],
                starts=offer["starts"],
                ends=offer["ends"],
                posted=offer["posted"],
                prime=offer["prime"],
                worth="",
            )
            if entry is None:
                continue
        entry = entry or _unmatched(offer)
        # The same giveaway can come from two sources. The first one wins.
        same = (entry["store"], matching.same_name(entry["title"]))
        if same not in seen:
            seen.add(same)
            giveaways.append(entry)
    giveaways.sort(key=lambda entry: (entry["ends"] or now + 10 * 365 * 86400, entry["title"]))

    new_on_steam = [entry for entry in (build(item.appid, item) for item in newest) if entry]

    storage.write_state(
        "games",
        {
            "version": STATE_VERSION,
            "sources": sources,
            "matches": matches,
            "details": details,
            "covers": cover_store.used,
        },
    )
    publish(
        storage,
        "games",
        {
            "version": 1,
            "generated": now,
            "sources": status,
            "giveaways": giveaways,
            "newOnSteam": new_on_steam,
        },
        cover_store.touched,
    )
    return {"giveaways": len(giveaways), "newOnSteam": len(new_on_steam)}


def publish(storage, name, value, touched):
    """Publish a list, then delete the covers that no list uses any more.

    touched: the files this job has handled. The other job may be running at the same
    time, so a file it has just saved is left alone, unless it's a day old and still
    not in use.
    """
    # Read again: you may have hidden a picture while this run was going.
    hidden = {f"steam-{appid}" for appid in storage.hidden()}
    for entries in value.values():
        if isinstance(entries, list):
            for entry in entries:
                if entry.get("cover") and entry.get("pictureKey") in hidden:
                    entry["cover"], entry["tileReason"] = None, "hidden"
    storage.publish(name, value)

    in_use = set()
    for other in ("games", "library"):
        published = value if other == name else storage.read_published(other) or {}
        for entries in published.values():
            if isinstance(entries, list):
                in_use |= {entry.get("cover") for entry in entries if entry.get("cover")}
    yesterday = time.time() - 86400
    for cover, saved in storage.covers().items():
        if f"{covers.FOLDER}{cover}" not in in_use and (cover in touched or saved < yesterday):
            storage.delete_cover(cover)
