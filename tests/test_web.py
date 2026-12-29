import io
import urllib.error
import urllib.request

import pytest

from portal import web


@pytest.mark.parametrize(
    "url, fine",
    [
        ("https://api.steampowered.com/x", True),
        ("https://shared.akamai.steamstatic.com/x.jpg", True),
        ("http://api.steampowered.com/x", False),
        ("https://api.steampowered.com:444/x", False),
        ("https://api.steampowered.com:x/x", False),
        ("https://someone@api.steampowered.com/x", False),
        ("https://api.steampowered.com.example.com/x", False),
        ("https://evilsteamstatic.com/x", False),
        ("https://example.com/x", False),
        ("file:///etc/passwd", False),
        ("", False),
    ],
)
def test_only_known_sites_are_asked(url, fine):
    assert web.allowed(url) is fine


def test_a_redirect_is_never_followed():
    followers = [
        handler
        for handler in web._opener.handlers
        if isinstance(handler, urllib.request.HTTPRedirectHandler)
    ]
    assert [type(handler) for handler in followers] == [web._NoRedirect]
    assert followers[0].redirect_request(None, None, 302, "", {}, "https://example.com") is None


def test_a_key_with_a_line_break_in_it_stays_out_of_the_error():
    opener = urllib.request.build_opener(web._NoRedirect)
    web_open, web._opener.open = web._opener.open, opener.open
    try:
        with pytest.raises(web.FetchError) as error:
            web.get_bytes("https://api.isthereanydeal.com/x", headers={"ITAD-API-Key": "A\nSECRET"})
    finally:
        web._opener.open = web_open
    assert "SECRET" not in str(error.value)


def answer_with(monkeypatch, *answers):
    answers = list(answers)
    asked = []

    def open_(request, timeout=None):
        asked.append(request)
        answer = answers.pop(0)
        if isinstance(answer, Exception):
            raise answer
        return io.BytesIO(answer)

    monkeypatch.setattr(web._opener, "open", open_)
    return asked


def http_error(status, body=b""):
    return urllib.error.HTTPError(
        "https://api.steampowered.com/x?key=SECRET", status, "no", {}, io.BytesIO(body)
    )


def test_a_busy_site_is_asked_again(monkeypatch):
    asked = answer_with(monkeypatch, http_error(429), http_error(503), b'{"a": 1}')
    assert web.get_json("https://api.steampowered.com/x") == {"a": 1}
    assert len(asked) == 3


def test_a_refusal_is_not_asked_again(monkeypatch):
    asked = answer_with(monkeypatch, http_error(403, b"no"))
    with pytest.raises(web.FetchError) as error:
        web.get_bytes("https://api.steampowered.com/x")
    assert (error.value.status, error.value.body, len(asked)) == (403, b"no", 1)


@pytest.mark.parametrize("trouble", [http_error(500), OSError("SECRET"), TimeoutError()])
def test_errors_never_mention_the_key(monkeypatch, trouble):
    answer_with(monkeypatch, trouble, trouble, trouble)
    with pytest.raises(web.FetchError) as error:
        web.get_json("https://api.steampowered.com/x", {"key": "SECRET"})
    assert "SECRET" not in str(error.value)
    assert error.value.__cause__ is None and error.value.__suppress_context__


def test_an_oversized_answer_is_refused(monkeypatch):
    answer_with(monkeypatch, b"x" * 11)
    with pytest.raises(web.FetchError, match="more than 10 bytes"):
        web.get_bytes("https://api.steampowered.com/x", max_bytes=10)


def test_an_answer_that_is_not_json_is_an_error(monkeypatch):
    answer_with(monkeypatch, b"<html>Sorry</html>")
    with pytest.raises(web.FetchError, match="did not send JSON"):
        web.get_json("https://api.steampowered.com/x", {"key": "SECRET"})
