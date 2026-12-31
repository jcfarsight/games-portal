import os

import boto3
import moto
import pytest
from samples import load

from portal import web
from portal.storage import Storage

os.environ.update(
    AWS_ACCESS_KEY_ID="test",
    AWS_SECRET_ACCESS_KEY="test",
    AWS_DEFAULT_REGION="ap-southeast-2",
    WEB_BUCKET="web",
    STATE_BUCKET="state",
    KEY_PREFIX="/games-portal",
)


@pytest.fixture(autouse=True)
def no_network(monkeypatch):
    """A test that forgets to fake an answer fails, and never reaches a real site."""

    def refuse(request, timeout=None):
        raise AssertionError(f"a test tried to reach {request.full_url}")

    monkeypatch.setattr(web._opener, "open", refuse)
    monkeypatch.setattr(web.time, "sleep", lambda seconds: None)


@pytest.fixture
def aws():
    with moto.mock_aws():
        client = boto3.client("s3")
        for bucket in ("web", "state"):
            client.create_bucket(
                Bucket=bucket,
                CreateBucketConfiguration={"LocationConstraint": "ap-southeast-2"},
            )
        yield client


@pytest.fixture
def storage(aws):
    return Storage(aws, "web", "state")


@pytest.fixture
def api(aws):
    return load("api")
