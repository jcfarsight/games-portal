"""Where AWS starts the collector. The schedule sends {"job": "games"} or {"job": "library"}."""

import os
import time

import boto3

from portal import library, pipeline
from portal.storage import Storage


def read_keys(client, prefix):
    names = [f"{prefix}/{name}" for name in ("steam-key", "steam-id", "itad-key")]
    answer = client.get_parameters(Names=names, WithDecryption=True)
    # A key that hasn't been added yet is simply missing from the answer.
    return {
        entry["Name"].rsplit("/", 1)[1]: entry["Value"].strip()
        for entry in answer["Parameters"]
        if entry["Value"].strip()
    }


def handler(event, context):
    job = (event or {}).get("job")
    if job not in ("games", "library"):
        raise ValueError('the job must be "games" or "library"')
    storage = Storage(
        boto3.client("s3"), os.environ["WEB_BUCKET"], os.environ["STATE_BUCKET"]
    )
    keys = read_keys(boto3.client("ssm"), os.environ["KEY_PREFIX"])
    now = int(time.time())
    if job == "games":
        result = pipeline.run(
            storage, now, steam_key=keys.get("steam-key"), itad_key=keys.get("itad-key")
        )
    else:
        result = library.run(
            storage, now, steam_key=keys.get("steam-key"), steam_id=keys.get("steam-id")
        )
    print({"job": job, **result}, flush=True)
    return result
