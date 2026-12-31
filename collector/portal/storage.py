"""Reads and writes the two S3 buckets.

web: what the website may read (data/ and covers/).
state: the collector's own notes and the list of pictures you've hidden.
"""

import json

from .covers import FOLDER as COVERS

HIDDEN = "hidden/"
LEFT = "data/left/"


class Storage:
    def __init__(self, client, web_bucket, state_bucket):
        self.client = client
        self.web = web_bucket
        self.state = state_bucket

    def _list(self, bucket, prefix):
        pages = self.client.get_paginator("list_objects_v2").paginate(Bucket=bucket, Prefix=prefix)
        return [entry for page in pages for entry in page.get("Contents", [])]

    def _read(self, bucket, key):
        try:
            answer = self.client.get_object(Bucket=bucket, Key=key)
        except self.client.exceptions.NoSuchKey:
            return None
        return json.loads(answer["Body"].read())

    def _write(self, bucket, key, value, **options):
        body = json.dumps(value, ensure_ascii=False, separators=(",", ":")).encode()
        self.client.put_object(
            Bucket=bucket, Key=key, Body=body, ContentType="application/json", **options
        )

    def read_state(self, name):
        return self._read(self.state, f"state/{name}.json")

    def write_state(self, name, value):
        self._write(self.state, f"state/{name}.json", value)

    def read_published(self, name):
        return self._read(self.web, f"data/{name}.json")

    def publish(self, name, value):
        self._write(self.web, f"data/{name}.json", value, CacheControl="no-store")

    def hidden(self):
        """Steam ids of the games whose picture you've hidden."""
        names = [entry["Key"].removeprefix(HIDDEN) for entry in self._list(self.state, HIDDEN)]
        numbers = [name.removeprefix("steam-") for name in names]
        return {int(number) for number in numbers if number.isdigit()}

    def save_cover(self, name, data, content_type):
        self.client.put_object(
            Bucket=self.web,
            Key=COVERS + name,
            Body=data,
            ContentType=content_type,
            CacheControl="private, max-age=3600",
        )

    def covers(self):
        """{name: when it was saved, in seconds}"""
        return {
            entry["Key"].removeprefix(COVERS): entry["LastModified"].timestamp()
            for entry in self._list(self.web, COVERS)
        }

    def delete_cover(self, name):
        self.client.delete_object(Bucket=self.web, Key=COVERS + name)

    def publish_left(self, appid, value):
        """The achievements left in one game. The page only asks for the ones you open."""
        self.publish(f"left/{appid}", value)

    def left(self):
        """Steam ids of the games that have such a file."""
        keys = [entry["Key"] for entry in self._list(self.web, LEFT)]
        names = [key.removeprefix(LEFT).removesuffix(".json") for key in keys]
        return {int(name) for name in names if name.isdigit()}

    def delete_left(self, appid):
        self.client.delete_object(Bucket=self.web, Key=f"{LEFT}{appid}.json")
