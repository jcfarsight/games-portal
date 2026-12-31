"""Steam: what is free, what the labels say, and which games are owned.

Two Steam services answer here. The Web API (api.steampowered.com) gives the
lists, tags and labels. The store address (store.steampowered.com) gives age
ratings and repeats the labels, so one can be checked against the other.
"""

import html
import json
import re
from dataclasses import dataclass, field

from . import config, web, words

API = "https://api.steampowered.com"
STORE = "https://store.steampowered.com"

GAME = 0
ADDON = 4

ITEM_DATA = {
    "include_release": True,
    "include_basic_info": True,
    "include_tag_count": 20,
}
CONTEXT = {"language": config.LANGUAGE, "country_code": config.COUNTRY}


@dataclass(frozen=True)
class Item:
    appid: int
    name: str
    type: int
    labels: frozenset
    tags: tuple
    categories: frozenset = frozenset()
    description: str = ""
    released: int = 0
    is_free: bool = False
    free_ends: int = 0  # set only for a paid game that can be kept for free
    worth: str = ""

    @property
    def url(self):
        return f"{STORE}/app/{self.appid}/"

    @property
    def is_giveaway(self):
        return self.free_ends > 0


@dataclass(frozen=True)
class Details:
    appid: int
    name: str
    required_age: object
    labels: object  # a list of numbers, or None when Steam sent no labels at all
    notes: str
    sexual_text: bool  # whether the long description has sexual words in it
    ratings: dict = field(default_factory=dict)
    description: str = ""
    header_image: str = ""
    addons: tuple = ()  # the numbers of the game's DLC


def _service(interface, method, payload, key=None):
    # Most lists are open to anyone. The key is only sent where Steam needs it, for the
    # owned games, so a wrong key can't take the free games down with it.
    params = {"input_json": json.dumps(payload, separators=(",", ":"))}
    if key:
        params["key"] = key
    answer = web.get_json(f"{API}/{interface}/{method}/v1/", params)
    response = answer.get("response") if isinstance(answer, dict) else None
    if not isinstance(response, dict):
        raise web.FetchError(f"Steam's {method} answer had no response in it")
    return response


# Stands for "Steam sent labels, but not ones this code can read".
UNREADABLE = -1


def _numbers(values):
    """The list of whole numbers in values, or None when it is anything else."""
    if values is None:
        return []
    if not isinstance(values, list) or not all(isinstance(value, int) for value in values):
        return None
    return values


def parse_item(raw):
    """Turn one store item into an Item, or None when Steam won't vouch for it."""
    try:
        return _parse_item(raw)
    except (TypeError, ValueError, AttributeError, KeyError):
        # An odd shape in one game must not stop the rest.
        return None


def _parse_item(raw):
    if not isinstance(raw, dict) or raw.get("success") != 1 or raw.get("visible") is not True:
        return None
    appid, name = raw.get("appid"), raw.get("name")
    if not isinstance(appid, int) or appid <= 0 or not isinstance(name, str) or not name.strip():
        return None
    groups = raw.get("categories") or {}
    categories = frozenset(
        number
        for group in ("supported_player_categoryids", "feature_categoryids")
        for number in _numbers(groups.get(group)) or ()
    )
    labels = _numbers(raw.get("content_descriptorids"))
    free_ends, worth = 0, ""
    for option in [raw.get("best_purchase_option"), *(raw.get("purchase_options") or [])]:
        option = option or {}
        if (
            option.get("is_free_to_keep") is True
            and str(option.get("final_price_in_cents")) == "0"
            and isinstance(option.get("free_to_keep_ends"), int)
        ):
            free_ends = option["free_to_keep_ends"]
            worth = str(option.get("formatted_original_price") or "")
            break
    return Item(
        appid=appid,
        name=name.strip(),
        type=raw.get("type", -1),
        labels=frozenset([UNREADABLE] if labels is None else labels),
        tags=tuple(_numbers(raw.get("tagids")) or ()),
        categories=categories,
        description=html.unescape(str((raw.get("basic_info") or {}).get("short_description") or "")),
        released=(raw.get("release") or {}).get("steam_release_date") or 0,
        is_free=raw.get("is_free") is True and not raw.get("is_free_temporarily"),
        free_ends=free_ends,
        worth=worth,
    )


def _query(filters, *, limit, page=200):
    found = {}
    start = 0
    while start < limit:
        response = _service(
            "IStoreQueryService",
            "Query",
            {
                "query": {"start": start, "count": page, "sort": 20, "filters": filters},
                "context": CONTEXT,
                "data_request": ITEM_DATA,
            },
        )
        metadata = response.get("metadata")
        if not isinstance(metadata, dict) or "total_matching_records" not in metadata:
            raise web.FetchError("Steam's Query answer had no count in it")
        for raw in response.get("store_items") or []:
            item = parse_item(raw)
            if item:
                found[item.appid] = item
        start += page
        if start >= metadata["total_matching_records"]:
            break
    return list(found.values())


def newest_free(now):
    """Free games released in the last few weeks, newest first."""
    earliest = now - config.NEW_DAYS * 86400
    items = _query(
        {
            "released_only": True,
            "type_filters": {"include_games": True},
            "price_filters": {"only_free_items": True},
            "release_date_filter": {
                "release_date_type": 1,
                "start_date": earliest,
                "end_date": now,
            },
        },
        limit=config.NEW_LIMIT,
    )
    # Steam ignores a filter it doesn't recognise, so the dates and the price are
    # checked again here.
    items = [
        item
        for item in items
        if item.type == GAME and item.is_free and earliest <= item.released <= now
    ]
    return sorted(items, key=lambda item: (-item.released, item.appid))


def giveaways(now):
    """Paid games and add-ons that can be kept for free right now."""
    items = _query(
        {
            "released_only": True,
            "type_filters": {"include_games": True, "include_dlc": True},
            # 99 on purpose: Steam ignores this filter when it is set to 100.
            "price_filters": {"min_discount_percent": 99},
        },
        limit=200,
    )
    return [item for item in items if item.is_giveaway and item.free_ends > now]


def items(appids):
    found = {}
    appids = list(dict.fromkeys(appids))
    for start in range(0, len(appids), 50):
        response = _service(
            "IStoreBrowseService",
            "GetItems",
            {
                "ids": [{"appid": appid} for appid in appids[start : start + 50]],
                "context": CONTEXT,
                "data_request": ITEM_DATA,
            },
        )
        for raw in response.get("store_items") or []:
            item = parse_item(raw)
            if item:
                found[item.appid] = item
    return found


def search(title):
    response = _service(
        "IStoreQueryService",
        "SearchSuggestions",
        {
            "search_term": title,
            "max_results": 10,
            "context": CONTEXT,
            "filters": {"type_filters": {"include_games": True}},
            "data_request": ITEM_DATA,
        },
    )
    return [item for item in map(parse_item, response.get("store_items") or []) if item]


def tag_names():
    response = _service("IStoreService", "GetTagList", {"language": config.LANGUAGE})
    return {
        tag["tagid"]: str(tag["name"]).strip()
        for tag in response.get("tags") or []
        if isinstance(tag.get("tagid"), int) and tag.get("name")
    }


class NoStorePage(web.FetchError):
    """Steam answered, and has no page for this game."""


def details(appid):
    answer = web.get_json(
        f"{STORE}/api/appdetails",
        {
            "appids": appid,
            "cc": config.COUNTRY.lower(),
            "l": config.LANGUAGE,
            "filters": "basic,content_descriptors,ratings",
        },
    )
    entry = answer.get(str(appid)) if isinstance(answer, dict) else None
    data = entry.get("data") if isinstance(entry, dict) and entry.get("success") is True else None
    if not isinstance(entry, dict):
        raise web.FetchError(f"Steam's answer for {appid} was empty")
    if not isinstance(data, dict) or data.get("steam_appid") != appid:
        raise NoStorePage(f"Steam has no store page for {appid}")
    return parse_details(data)


def parse_details(data):
    labels = data.get("content_descriptors")
    labels = labels if isinstance(labels, dict) else {}
    ratings = data.get("ratings")
    return Details(
        appid=data["steam_appid"],
        name=str(data.get("name") or ""),
        required_age=data.get("required_age"),
        labels=labels["ids"] if isinstance(labels.get("ids"), list) else None,
        notes=str(labels.get("notes") or ""),
        # Only the answer is kept, because the text itself can run to many pages.
        sexual_text=any(
            words.is_sexual(html.unescape(re.sub(r"<[^>]*>", " ", str(data.get(name) or ""))))
            for name in ("detailed_description", "about_the_game")
        ),
        ratings=ratings if isinstance(ratings, dict) else {},
        description=html.unescape(str(data.get("short_description") or "")),
        header_image=str(data.get("header_image") or ""),
        addons=tuple(_numbers(data.get("dlc")) or ()),
    )


class LibraryError(Exception):
    """Something the owner of the Steam account has to fix. Safe to show on the site."""


PRIVATE = "Steam says your profile's game details are private, so it won't share achievements."


def owned_games(key, steam_id):
    try:
        answer = web.get_json(
            f"{API}/IPlayerService/GetOwnedGames/v1/",
            {
                "key": key,
                "steamid": steam_id,
                "include_appinfo": "true",
                "include_played_free_games": "true",
                "skip_unvetted_apps": "false",
                "format": "json",
            },
        )
    except web.FetchError as error:
        if error.status in (401, 403):
            raise LibraryError("Steam didn't accept the key.") from None
        raise
    games = (answer.get("response") or {}).get("games")
    if not isinstance(games, list):
        raise LibraryError(
            "Steam returned no games. Check the Steam ID, and whether your profile's game details are private."
        )
    return [game for game in games if isinstance(game.get("appid"), int)]


def _player_achievements(key, steam_id, appid, **more):
    """Steam's entry for each achievement in a game. Empty when the game has none."""
    try:
        answer = web.get_json(
            f"{API}/ISteamUserStats/GetPlayerAchievements/v1/",
            {"key": key, "steamid": steam_id, "appid": appid, **more},
        )
    except web.FetchError as error:
        try:
            stats = json.loads(error.body or b"")["playerstats"]
            message = str(stats.get("error") or "")
        except (ValueError, KeyError, TypeError, AttributeError):
            raise error from None
        if "no stats" in message.lower():
            return []
        if "not public" in message.lower():
            raise LibraryError(PRIVATE) from None
        raise
    stats = answer.get("playerstats") or {}
    if stats.get("success") is not True:
        raise web.FetchError("Steam's achievements answer was not a success")
    return stats.get("achievements") or []


def achievements(key, steam_id, appid):
    """(unlocked, total) for one game. A game without achievements gives (0, 0)."""
    listed = _player_achievements(key, steam_id, appid)
    return sum(1 for entry in listed if entry.get("achieved") == 1), len(listed)


@dataclass(frozen=True)
class Achievement:
    id: str
    name: str
    description: str  # empty when Steam keeps it secret, or the developer wrote none


def _text(value):
    return " ".join(html.unescape(str(value or "")).split())


def achievements_left(key, steam_id, appid):
    """The achievements in one game that aren't earned yet."""
    return [
        Achievement(str(entry["apiname"]), _text(entry.get("name")), _text(entry.get("description")))
        for entry in _player_achievements(key, steam_id, appid, l=config.LANGUAGE)
        if entry.get("apiname") and entry.get("achieved") != 1
    ]


def shares(appid):
    """{achievement: the percentage of the game's players who have it}"""
    answer = web.get_json(
        f"{API}/ISteamUserStats/GetGlobalAchievementPercentagesForApp/v2/", {"gameid": appid}
    )
    found = {}
    try:
        for entry in answer["achievementpercentages"]["achievements"]:
            share = float(entry["percent"])  # Steam has sent both numbers and text here
            if 0 <= share <= 100:
                found[str(entry["name"])] = share
    except (KeyError, TypeError, ValueError):
        raise web.FetchError("Steam's percentages came in a shape this can't read") from None
    return found


# Steam's own numbers for "guides on the web", first as a filter and then on a guide.
_FIND_GUIDES = 11
_GUIDES = frozenset({9, 10})


def guides(key, appid, limit=3):
    """The best rated English guides that Steam lists under Achievements."""
    response = _service(
        "IPublishedFileService",
        "QueryFiles",
        {
            "query_type": 0,  # best rated first
            "page": 1,
            "numperpage": 10,
            "appid": appid,
            "filetype": _FIND_GUIDES,
            "requiredtags": ["Achievements", "English"],
            "match_all_tags": True,
            # Without this, Steam leaves the titles out.
            "return_details": True,
            "return_short_description": True,
        },
        key,
    )
    found = []
    for raw in response.get("publishedfiledetails") or []:
        if (
            not isinstance(raw, dict)
            or raw.get("result") != 1
            # Checked again, because Steam ignores a filter it doesn't recognise.
            or raw.get("file_type") not in _GUIDES
            or raw.get("consumer_appid") != appid
            or raw.get("banned")
            or raw.get("maybe_inappropriate_sex")
            or not str(raw.get("publishedfileid") or "").isdigit()
        ):
            continue
        title = _text(raw.get("title"))
        if title and not words.is_sexual(title):
            found.append({"id": str(raw["publishedfileid"]), "title": title[:150]})
    return found[:limit]
