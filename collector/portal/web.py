"""Every request the collector makes goes through here."""

import http.client
import json
import time
import urllib.error
import urllib.parse
import urllib.request

ALLOWED_HOSTS = frozenset(
    {
        "api.steampowered.com",
        "store.steampowered.com",
        "steamcommunity.com",
        "store-site-backend-static.ak.epicgames.com",
        "api.isthereanydeal.com",
    }
)
PICTURE_HOST_SUFFIX = ".steamstatic.com"
USER_AGENT = "games-portal/1.0 (personal use)"
MAX_BODY = 20 * 1024 * 1024


class FetchError(Exception):
    """A request failed. The message never holds the query, which can hold a key."""

    def __init__(self, message, status=None, body=None):
        super().__init__(message)
        self.status = status
        self.body = body


class TooBig(FetchError):
    pass


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None


_opener = urllib.request.build_opener(_NoRedirect)


def allowed(url):
    try:
        parts = urllib.parse.urlsplit(url)
        port = parts.port
    except ValueError:
        return False
    host = (parts.hostname or "").lower()
    return (
        parts.scheme == "https"
        and port is None
        and parts.username is None
        and parts.password is None
        and (host in ALLOWED_HOSTS or host.endswith(PICTURE_HOST_SUFFIX))
    )


def _error_body(error):
    try:
        with error:
            return error.read(65536)
    except (OSError, ValueError, http.client.HTTPException):
        return b""


def get_bytes(url, *, data=None, headers=None, timeout=15, max_bytes=MAX_BODY, attempts=3):
    parts = urllib.parse.urlsplit(url)
    where = f"{parts.hostname}{parts.path}"
    if not allowed(url):
        raise FetchError(f"{parts.hostname} is not on the list of allowed sites")
    request = urllib.request.Request(
        url, data=data, headers={"User-Agent": USER_AGENT, **(headers or {})}
    )
    for attempt in range(1, attempts + 1):
        try:
            with _opener.open(request, timeout=timeout) as response:
                body = response.read(max_bytes + 1)
            if len(body) > max_bytes:
                raise TooBig(f"{where} sent more than {max_bytes} bytes")
            return body
        except urllib.error.HTTPError as error:
            status = error.code
            body = _error_body(error)
            if attempt == attempts or status not in (429, 500, 502, 503, 504):
                # "from None" keeps the full address, key included, out of the logs.
                raise FetchError(f"{where} answered {status}", status, body) from None
        except (OSError, ValueError, http.client.HTTPException) as error:
            if attempt == attempts:
                raise FetchError(f"{where} failed: {type(error).__name__}") from None
        time.sleep(2**attempt)
    raise FetchError(f"{where} failed")  # pragma: no cover


def get_json(url, params=None, **options):
    if params:
        url = f"{url}?{urllib.parse.urlencode(params)}"
    body = get_bytes(url, **options)
    try:
        return json.loads(body)
    except ValueError:
        parts = urllib.parse.urlsplit(url)
        raise FetchError(f"{parts.hostname}{parts.path} did not send JSON") from None
