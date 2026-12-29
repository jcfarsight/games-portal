"""Fetches a cover, checks it, and keeps our own copy.

The website only ever shows files saved by this module. It never loads a picture
from a store, so a store can't swap one after it was checked.
"""

import hashlib
import re
import urllib.parse

from . import config, web

# Extra checks on the picture itself go here, for example Amazon Rekognition. Each
# one is called with (picture bytes, appid) and must return exactly True to pass.
# An error counts as a fail. The list is empty for now, by choice: labels and tags
# decide.
PICTURE_CHECKS = []

FOLDER = "covers/"


class CoverRefused(Exception):
    pass


def _extension(data):
    if data.startswith(b"\xff\xd8\xff"):
        return "jpg", "image/jpeg"
    if data.startswith(b"\x89PNG\r\n\x1a\n"):
        return "png", "image/png"
    if data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        return "webp", "image/webp"
    raise CoverRefused("not a picture")


def is_cover_address(url, appid):
    """Only the store cover of this very game, from Steam's own picture servers."""
    if not web.allowed(url):
        return False
    parts = urllib.parse.urlsplit(url)
    return parts.hostname.endswith(web.PICTURE_HOST_SUFFIX) and bool(
        re.fullmatch(
            rf"(?:/store_item_assets)?/steam/apps/{appid}/(?:[0-9a-f]{{40}}/)?header(?:_[a-z_0-9]+)?\.(?:jpg|png|webp)",
            parts.path,
        )
    )


def fetch(url, appid):
    """Returns (name, bytes, content type), or raises."""
    if not is_cover_address(url, appid):
        raise CoverRefused("not this game's store cover")
    data = web.get_bytes(url, max_bytes=config.MAX_COVER_BYTES)
    extension, content_type = _extension(data)
    for check in PICTURE_CHECKS:
        if check(data, appid) is not True:
            raise CoverRefused("a picture check failed")
    name = f"{appid}-{hashlib.sha256(data).hexdigest()[:16]}.{extension}"
    return name, data, content_type
