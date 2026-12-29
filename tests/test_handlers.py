"""The two pieces AWS starts: the collector, and the Hide this button's service."""

import importlib.util
import json
from pathlib import Path

import boto3
import pytest

ROOT = Path(__file__).parent.parent


def load(folder):
    spec = importlib.util.spec_from_file_location(f"{folder}_handler", ROOT / folder / "handler.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@pytest.fixture
def api(aws):
    return load("api")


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


def test_hiding_a_picture_deletes_our_copy(api, aws):
    for key in ("covers/10-aaaa.jpg", "covers/10-bbbb.png", "covers/100-cccc.jpg"):
        aws.put_object(Bucket="web", Key=key, Body=b"x")
    assert call(api, "POST", "/api/hide", {"key": "steam-10"}) == (200, {"hidden": ["steam-10"]})
    assert names(aws, "web") == ["covers/100-cccc.jpg"]
    assert call(api, "GET", "/api/hidden") == (200, {"hidden": ["steam-10"]})
    assert call(api, "POST", "/api/show", {"key": "steam-10"}) == (200, {"hidden": []})
    assert call(api, "GET", "/api/hidden") == (200, {"hidden": []})


@pytest.mark.parametrize(
    "body",
    [
        "",
        "not json",
        "[]",
        {},
        {"key": None},
        {"key": 10},
        {"key": "steam-"},
        {"key": "steam-0"},
        {"key": "steam-10/../../state"},
        {"key": "steam-10\n"},
        {"key": "steam-12345678901"},
        {"key": "gog-10"},
    ],
)
def test_an_odd_request_changes_nothing(api, aws, body):
    assert call(api, "POST", "/api/hide", body)[0] == 400
    assert names(aws, "state") == []


def test_a_form_from_another_site_cannot_hide_anything(api, aws):
    status, _ = call(api, "POST", "/api/hide", {"key": "steam-10"}, content_type="text/plain")
    assert status == 400 and names(aws, "state") == []


@pytest.mark.parametrize(
    "method, path", [("GET", "/"), ("GET", "/api/hide"), ("DELETE", "/api/hide"), ("POST", "/api/hidden")]
)
def test_nothing_else_answers(api, method, path):
    assert call(api, method, path, {"key": "steam-10"})[0] == 404


def test_the_collector_reads_its_keys_and_picks_the_job(aws, monkeypatch):
    ssm = boto3.client("ssm")
    ssm.put_parameter(Name="/games-portal/steam-key", Value=" KEY\n", Type="SecureString")
    ssm.put_parameter(Name="/games-portal/steam-id", Value="1", Type="String")
    collector = load("collector")
    calls = []
    monkeypatch.setattr(
        collector.library, "run", lambda storage, now, **keys: calls.append(keys) or {}
    )
    monkeypatch.setattr(
        collector.pipeline, "run", lambda storage, now, **keys: calls.append(keys) or {}
    )
    collector.handler({"job": "library"}, None)
    collector.handler({"job": "games"}, None)
    assert calls == [
        {"steam_key": "KEY", "steam_id": "1"},
        {"steam_key": "KEY", "itad_key": None},
    ]
    for event in (None, {}, {"job": "everything"}):
        with pytest.raises(ValueError):
            collector.handler(event, None)
