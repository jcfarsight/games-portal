"""Free games from the other stores: Epic, GOG and Amazon.

Each reader returns plain dictionaries, so the last good answer can be saved and
used again if a store stops answering:

    store, title, url, starts, ends (seconds, or 0 when unknown), linked (Steam ids),
    posted (seconds, only for a post without an end date), prime, adult
"""

import datetime
import html
import json
import re
import urllib.parse
import xml.etree.ElementTree
from email.utils import parsedate_to_datetime

from . import config, web

EPIC_FEED = "https://store-site-backend-static.ak.epicgames.com/freeGamesPromotions"
EPIC_FREE_PAGE = "https://store.epicgames.com/en-US/free-games"
POST_FEEDS = (
    "https://steamcommunity.com/groups/GrabFreeGames/rss/",
    "https://steamcommunity.com/groups/freegamesfinders/rss/",
)
ITAD = "https://api.isthereanydeal.com"
ITAD_STEAM = 61

_SLUG = re.compile(r"[a-z0-9][a-z0-9-]{0,150}", re.IGNORECASE)


def _offer(store, title, url, **more):
    return {
        "store": store,
        "title": " ".join(str(title).split())[:200],
        "url": url,
        "starts": 0,
        "ends": 0,
        "posted": 0,
        "linked": [],
        "prime": False,
        "adult": False,
        **more,
    }


def _seconds(text):
    try:
        moment = datetime.datetime.fromisoformat(str(text))
    except ValueError:
        return 0
    return int(moment.timestamp()) if moment.tzinfo else 0


def _epic_url(element):
    mappings = [
        mapping.get("pageSlug")
        for group in (element.get("offerMappings"), (element.get("catalogNs") or {}).get("mappings"))
        for mapping in group or []
        if isinstance(mapping, dict)
    ]
    for slug in [element.get("productSlug"), *mappings]:
        slug = str(slug or "").removesuffix("/home")
        if _SLUG.fullmatch(slug):
            paths = {category.get("path") for category in element.get("categories") or []}
            kind = "bundles" if "bundles" in paths else "p"
            return f"https://store.epicgames.com/en-US/{kind}/{slug}"
    return EPIC_FREE_PAGE


def epic(now):
    answer = web.get_json(EPIC_FEED, {"locale": "en-US", "country": config.COUNTRY})
    try:
        elements = answer["data"]["Catalog"]["searchStore"]["elements"]
    except (KeyError, TypeError):
        raise web.FetchError("Epic's list has changed shape") from None
    if not isinstance(elements, list) or not elements:
        # Epic always has at least one free game, so an empty list is a fault.
        raise web.FetchError("Epic's list came back empty")
    offers = []
    for element in elements:
        promotions = (element or {}).get("promotions") or {}
        for group in promotions.get("promotionalOffers") or []:
            for offer in group.get("promotionalOffers") or []:
                setting = offer.get("discountSetting") or {}
                starts, ends = _seconds(offer.get("startDate")), _seconds(offer.get("endDate"))
                # Epic writes "free" as 0 percent of the price left to pay.
                if setting.get("discountPercentage") == 0 and starts <= now < ends:
                    offers.append(
                        _offer(
                            "epic", element.get("title"), _epic_url(element), starts=starts, ends=ends
                        )
                    )
    return offers


def _links(markup):
    """The real addresses in a Steam group post, which Steam wraps in a redirect."""
    found = []
    for href in re.findall(r"""href=["']([^"']+)["']""", markup):
        href = html.unescape(href)
        try:
            parts = urllib.parse.urlsplit(href)
        except ValueError:
            continue
        if parts.hostname == "steamcommunity.com" and parts.path.startswith("/linkfilter"):
            query = urllib.parse.parse_qs(parts.query)
            href = (query.get("u") or query.get("url") or [""])[0]
        found.append(href)
    return found


def _gog_slug(url):
    try:
        parts = urllib.parse.urlsplit(url)
    except ValueError:
        return None
    if parts.scheme != "https" or parts.hostname not in ("www.gog.com", "gog.com"):
        return None
    match = re.fullmatch(r"/(?:[a-z]{2}/)?game/([a-z0-9_]{1,150})/?", parts.path)
    return match.group(1) if match else None


def parse_posts(body, now):
    if b"<!DOCTYPE" in body or b"<!ENTITY" in body:
        raise web.FetchError("A Steam group feed had something unexpected in it")
    try:
        channel = xml.etree.ElementTree.fromstring(body).find("channel")
    except xml.etree.ElementTree.ParseError:
        raise web.FetchError("A Steam group feed could not be read") from None
    if channel is None:
        raise web.FetchError("A Steam group feed has changed shape")
    offers = []
    for entry in channel.iter("item"):
        try:
            posted = int(parsedate_to_datetime(entry.findtext("pubDate") or "").timestamp())
        except (TypeError, ValueError):
            continue
        if not now - config.POST_MAX_AGE_HOURS * 3600 <= posted <= now + 3600:
            continue
        links = _links(entry.findtext("description") or "")
        linked = []
        for link in links:
            match = re.match(r"https://store\.steampowered\.com/app/(\d{1,9})(?:/|$)", link)
            if match and int(match.group(1)) not in linked:
                linked.append(int(match.group(1)))
        for slug in dict.fromkeys(filter(None, map(_gog_slug, links))):
            offers.append(
                _offer(
                    "gog",
                    slug.replace("_", " ").title(),
                    f"https://www.gog.com/en/game/{slug}",
                    posted=posted,
                    linked=linked[:20],
                )
            )
    return offers


def gog(now):
    """GOG has no list of its own, so this reads the public feeds of two Steam groups."""
    offers, failures = {}, []
    for feed in POST_FEEDS:
        try:
            posts = parse_posts(web.get_bytes(feed, max_bytes=2 * 1024 * 1024), now)
        except web.FetchError as error:
            failures.append(error)
            continue
        for offer in posts:
            offers.setdefault(offer["url"], offer)
    if len(failures) == len(POST_FEEDS):
        raise failures[0]
    return list(offers.values())


def _itad_store(giveaway):
    name = str((giveaway.get("shop") or {}).get("name") or "").lower()
    if name == "gog":
        return "gog"
    if re.search(r"\b(amazon|prime|luna)\b", name):
        return "amazon"
    return None


def itad(now, key):
    """GOG and Amazon from IsThereAnyDeal. Needs a key, so it is off until there is one.

    Written from IsThereAnyDeal's published description, not yet run against the
    real service, because it isn't giving out new keys at the moment.
    """
    headers = {"ITAD-API-Key": key}
    listed = web.get_json(
        f"{ITAD}/giveaways/v1", {"limit": 50, "mature": "false"}, headers=headers
    )
    if not isinstance(listed, list):
        raise web.FetchError("IsThereAnyDeal's list has changed shape")
    offers, games = [], {}
    for giveaway in listed:
        store = _itad_store(giveaway)
        ends = _seconds(giveaway.get("expiry"))
        url = str(giveaway.get("url") or "")
        if not store or (ends and ends <= now) or not url.startswith("https://"):
            continue
        for game in giveaway.get("games") or []:
            offer = _offer(
                store,
                game.get("title"),
                url,
                starts=_seconds(giveaway.get("publish")),
                ends=ends,
                prime=store == "amazon",
                adult=giveaway.get("isMature") is not False or game.get("mature") is not False,
            )
            offers.append(offer)
            games.setdefault(str(game.get("id")), []).append(offer)
    if games:
        body = json.dumps(list(games)).encode()
        ids = web.get_json(
            f"{ITAD}/lookup/shop/{ITAD_STEAM}/id/v1",
            data=body,
            headers={**headers, "Content-Type": "application/json"},
        )
        for game_id, names in (ids if isinstance(ids, dict) else {}).items():
            apps = [re.fullmatch(r"app/(\d{1,9})", str(name)) for name in names or []]
            for offer in games.get(game_id, []):
                offer["linked"] = [int(app.group(1)) for app in apps if app]
    return offers
