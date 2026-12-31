"""Where AWS starts the collector. The schedule sends {"job": "games"}, "library" or "left"."""

import os
import time

import boto3

from portal import left, library, pipeline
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
    if job not in ("games", "library", "left"):
        raise ValueError('the job must be "games", "library" or "left"')
    storage = Storage(
        boto3.client("s3"), os.environ["WEB_BUCKET"], os.environ["STATE_BUCKET"]
    )
    keys = read_keys(boto3.client("ssm"), os.environ["KEY_PREFIX"])
    now = int(time.time())
    if job == "games":
        result = pipeline.run(storage, now, itad_key=keys.get("itad-key"))
    else:
        job_for_owned = library if job == "library" else left
        result = job_for_owned.run(
            storage, now, steam_key=keys.get("steam-key"), steam_id=keys.get("steam-id")
        )
    print({"job": job, **result}, flush=True)
    return result
