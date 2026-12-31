"""The small service behind the page's buttons.

GET  /api/hidden                the games whose picture is hidden
POST /api/hide      {"key"}     hide a picture, and delete our copy of it
POST /api/show      {"key"}     allow the picture again, from the next collection
POST /api/research  {"games"}   save what was found out about achievements

The hidden list lives in S3 and not in the browser, so a picture hidden on one device is
hidden on all of them.
"""

import base64
import json
import os
import re

import boto3

import research

KEY = re.compile(r"steam-[1-9][0-9]{0,9}")

s3 = boto3.client("s3")


def _answer(status, body):
    return {
        "statusCode": status,
        "headers": {"content-type": "application/json", "cache-control": "no-store"},
        "body": json.dumps(body),
    }


def _list(bucket, prefix):
    pages = s3.get_paginator("list_objects_v2").paginate(Bucket=bucket, Prefix=prefix)
    return [entry["Key"] for page in pages for entry in page.get("Contents", [])]


def _hidden():
    keys = [key.removeprefix("hidden/") for key in _list(os.environ["STATE_BUCKET"], "hidden/")]
    return sorted(key for key in keys if KEY.fullmatch(key))


def _requested(event, field):
    """One field of the JSON that was sent, or None."""
    headers = {name.lower(): value for name, value in (event.get("headers") or {}).items()}
    if headers.get("content-type", "").split(";")[0].strip().lower() != "application/json":
        return None
    try:
        body = event.get("body") or ""
        if event.get("isBase64Encoded"):
            body = base64.b64decode(body)
        return json.loads(body)[field]
    except (ValueError, KeyError, TypeError):
        return None


def _save_research(games):
    try:
        clean = research.check(games)
    except research.Refused as error:
        return _answer(400, {"error": str(error)})
    s3.put_object(
        Bucket=os.environ["WEB_BUCKET"],
        Key="data/research.json",
        Body=json.dumps({"version": 1, "games": clean}, ensure_ascii=False, separators=(",", ":")).encode(),
        ContentType="application/json",
        CacheControl="no-store",
    )
    return _answer(200, {"games": len(clean)})


def handler(event, context):
    http = event["requestContext"]["http"]
    route = (http["method"], event.get("rawPath", ""))
    if route == ("GET", "/api/hidden"):
        return _answer(200, {"hidden": _hidden()})
    if route == ("POST", "/api/research"):
        return _save_research(_requested(event, "games"))
    if route not in (("POST", "/api/hide"), ("POST", "/api/show")):
        return _answer(404, {"error": "There's nothing here."})

    key = _requested(event, "key")
    if not isinstance(key, str) or not KEY.fullmatch(key):
        return _answer(400, {"error": "That isn't a game this site knows."})
    marker = {"Bucket": os.environ["STATE_BUCKET"], "Key": f"hidden/{key}"}
    if route[1] == "/api/show":
        s3.delete_object(**marker)
        return _answer(200, {"hidden": _hidden()})
    s3.put_object(**marker, Body=b"")
    for cover in _list(os.environ["WEB_BUCKET"], f"covers/{key.removeprefix('steam-')}-"):
        s3.delete_object(Bucket=os.environ["WEB_BUCKET"], Key=cover)
    return _answer(200, {"hidden": _hidden()})
