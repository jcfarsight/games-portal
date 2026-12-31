"""Answers in the shapes the real services sent on 29 December 2026."""

import importlib.util
import json
import urllib.parse
from pathlib import Path

from portal import steam, web

NOW = 1798520000  # 29 December 2026
JPEG = b"\xff\xd8\xff\xe0" + b"\x00" * 64
RELEASED = NOW - 86400


def raw_item(appid, name="Paper Trains", **changes):
    return {
        "item_type": 0,
        "id": appid,
        "success": 1,
        "visible": True,
        "name": name,
        "appid": appid,
        "type": 0,
        "is_free": True,
        "tagids": [597, 1664],
        "categories": {
            "supported_player_categoryids": [2],
            "feature_categoryids": [22, 23],
        },
        "basic_info": {"short_description": "Build a tiny railway out of paper."},
        "release": {"steam_release_date": RELEASED},
        **changes,
    }


def giveaway_item(appid, name="Harbour Lights", **changes):
    return raw_item(
        appid,
        name,
        is_free=False,
        best_purchase_option={
            "final_price_in_cents": "0",
            "original_price_in_cents": "1999",
            "formatted_original_price": "NZ$ 19.99",
            "discount_pct": 100,
            "is_free_to_keep": True,
            "free_to_keep_ends": NOW + 86400,
        },
        **changes,
    )


def raw_details(appid, name="Paper Trains", **changes):
    return {
        "type": "game",
        "name": name,
        "steam_appid": appid,
        "required_age": 0,
        "short_description": "Build a tiny railway out of paper.",
        "content_descriptors": {"ids": [], "notes": None},
        "ratings": {
            "nzoflc": {"rating": "g", "descriptors": "", "required_age": "0"},
            "pegi": {"rating": "3", "descriptors": "", "required_age": "3"},
        },
        "header_image": cover_address(appid),
        **changes,
    }


def guide(number, title="Every achievement", appid=1, **changes):
    return {
        "result": 1,
        "publishedfileid": str(number),
        "consumer_appid": appid,
        "file_type": 9,
        "title": title,
        "banned": False,
        **changes,
    }


def cover_address(appid):
    return f"https://shared.akamai.steamstatic.com/store_item_assets/steam/apps/{appid}/header.jpg?t=1"


def item(appid=10, name="Paper Trains", **changes):
    return steam.parse_item(raw_item(appid, name, **changes))


def details(appid=10, name="Paper Trains", **changes):
    return steam.parse_details(raw_details(appid, name, **changes))


def epic_game(title, slug="paper-trains", start="2026-12-28T16:00:00.000Z", end="2026-12-30T16:00:00.000Z"):
    return {
        "title": title,
        "productSlug": None,
        "urlSlug": "a1b2c3",
        "offerMappings": [{"pageSlug": slug, "pageType": "productHome"}],
        "catalogNs": {"mappings": [{"pageSlug": slug, "pageType": "productHome"}]},
        "categories": [{"path": "freegames"}, {"path": "games"}],
        "promotions": {
            "promotionalOffers": [
                {
                    "promotionalOffers": [
                        {
                            "startDate": start,
                            "endDate": end,
                            "discountSetting": {
                                "discountType": "PERCENTAGE",
                                "discountPercentage": 0,
                            },
                        }
                    ]
                }
            ],
            "upcomingPromotionalOffers": [],
        },
    }


def feed(*posts):
    """posts: (date, description markup) pairs, as a Steam group's RSS feed."""
    entries = "".join(
        f"<item><title>Free game</title><pubDate>{date}</pubDate>"
        f"<description>{markup.replace('&', '&amp;').replace('<', '&lt;').replace('>', '&gt;')}"
        "</description></item>"
        for date, markup in posts
    )
    return f'<?xml version="1.0"?><rss version="2.0"><channel>{entries}</channel></rss>'.encode()


class Internet:
    """Stands in for every site the collector talks to."""

    def __init__(self):
        self.newest = []
        self.on_sale = []
        self.store_pages = {}
        self.search_results = []
        self.epic = [epic_game("Nothing here", start="2020-01-01T00:00:00Z", end="2020-01-02T00:00:00Z")]
        self.posts = feed()
        self.itad = []
        self.itad_ids = {}
        self.owned = []
        self.unlocked = {}
        self.names = {}  # {appid: {number: (name, description)}}, for achievements
        self.shares = {}  # {appid: {number: percentage}}
        self.guides = []
        self.cover = JPEG
        self.down = set()  # parts of addresses that fail
        self.asked = []

    @property
    def known(self):
        everything = [*self.newest, *self.on_sale, *self.search_results, *self.owned_items]
        return {raw["appid"]: raw for raw in everything}

    owned_items = ()

    def get_bytes(self, url, *, data=None, headers=None, **options):
        assert web.allowed(url), url
        self.asked.append(url)
        parts = urllib.parse.urlsplit(url)
        query = dict(urllib.parse.parse_qsl(parts.query))
        for part in self.down:
            if part in url:
                raise web.FetchError(f"{parts.hostname}{parts.path} answered 503", 503)
        if parts.hostname.endswith(".steamstatic.com"):
            return self.cover
        if "/rss/" in parts.path:
            return self.posts
        return json.dumps(self.answer(parts, query, data)).encode()

    def guides_for(self, appid):
        return [raw for raw in self.guides if raw["consumer_appid"] == appid]

    def answer(self, parts, query, data):
        sent = json.loads(query.get("input_json", "{}"))
        if parts.path.startswith("/IStoreQueryService/Query"):
            filters = sent["query"]["filters"]
            found = self.newest if "release_date_filter" in filters else self.on_sale
            return {"response": {"metadata": {"total_matching_records": len(found)}, "store_items": found}}
        if parts.path.startswith("/IStoreQueryService/SearchSuggestions"):
            return {"response": {"store_items": self.search_results}}
        if parts.path.startswith("/IStoreBrowseService/GetItems"):
            wanted = [entry["appid"] for entry in sent["ids"]]
            missing = {"success": 15, "visible": False}
            return {
                "response": {
                    "store_items": [self.known.get(appid, {"id": appid, **missing}) for appid in wanted]
                }
            }
        if parts.path.startswith("/IStoreService/GetTagList"):
            return {"response": {"tags": [{"tagid": 597, "name": "Casual"}, {"tagid": 1664, "name": "Puzzle"}]}}
        if parts.path == "/api/appdetails":
            page = self.store_pages.get(int(query["appids"]))
            return {query["appids"]: {"success": True, "data": page} if page else {"success": False}}
        if parts.path == "/freeGamesPromotions":
            return {"data": {"Catalog": {"searchStore": {"elements": self.epic}}}}
        if parts.path == "/giveaways/v1":
            return self.itad
        if parts.path == "/lookup/shop/61/id/v1":
            return self.itad_ids
        if parts.path.startswith("/IPlayerService/GetOwnedGames"):
            return {"response": {"game_count": len(self.owned), "games": self.owned} if self.owned else {}}
        if parts.path.startswith("/ISteamUserStats/GetPlayerAchievements"):
            done, total = self.unlocked.get(int(query["appid"]), (0, 0))
            if not total:
                body = json.dumps({"playerstats": {"error": "Requested app has no stats", "success": False}})
                raise web.FetchError("answered 400", 400, body.encode())
            listed = [{"apiname": str(n), "achieved": int(n < done)} for n in range(total)]
            if "l" in query:
                names = self.names.get(int(query["appid"]), {})
                for n, entry in enumerate(listed):
                    entry["name"], entry["description"] = names.get(n, (f"Number {n}", f"Do thing {n}."))
            return {"playerstats": {"success": True, "achievements": listed}}
        if parts.path.startswith("/ISteamUserStats/GetGlobalAchievementPercentagesForApp"):
            shares = self.shares.get(int(query["gameid"]), {})
            listed = [{"name": str(n), "percent": str(share)} for n, share in shares.items()]
            return {"achievementpercentages": {"achievements": listed}}
        if parts.path.startswith("/IPublishedFileService/QueryFiles"):
            assert query["key"] and sent["filetype"] == 11 and sent["return_details"]
            assert sent["requiredtags"] == ["Achievements", "English"] and sent["match_all_tags"]
            found = self.guides_for(sent["appid"])
            return {"response": {"total": len(found), "publishedfiledetails": found}}
        raise AssertionError(f"no answer prepared for {parts.path}")


ROOT = Path(__file__).parent.parent


def load(folder):
    spec = importlib.util.spec_from_file_location(f"{folder}_handler", ROOT / folder / "handler.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def call(api, method, path, body=None, content_type="application/json"):
    answer = api.handler(
        {
            "requestContext": {"http": {"method": method}},
            "rawPath": path,
            "headers": {"Content-Type": content_type},
            "body": body if isinstance(body, str) else json.dumps(body),
        },
        None,
    )
    return answer["statusCode"], json.loads(answer["body"])


def names(client, bucket):
    return [entry["Key"] for entry in client.list_objects_v2(Bucket=bucket).get("Contents", [])]
