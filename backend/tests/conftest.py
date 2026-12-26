import os

os.environ["RAG_EMBEDDER"] = "hashing"
os.environ["RAG_MIN_SIMILARITY"] = "0.2"
os.environ.pop("ANTHROPIC_API_KEY", None)

from pathlib import Path

import psycopg
import pytest
from fastapi.testclient import TestClient

from app.config import settings
from app.main import app

SAMPLES = Path(__file__).parents[2] / "samples"


@pytest.fixture
def client():
    with psycopg.connect(settings.database_url) as connection:
        connection.execute("DROP TABLE IF EXISTS chunks, documents")
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()


@pytest.fixture
def upload(client):
    def send(name, data):
        return client.post("/documents", files={"file": (name, data)})

    return send


@pytest.fixture
def samples(upload):
    for path in SAMPLES.glob("*.md"):
        assert upload(path.name, path.read_bytes()).status_code == 201
