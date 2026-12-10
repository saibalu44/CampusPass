import pytest

import weather
from app import create_app


@pytest.fixture(autouse=True)
def offline(monkeypatch):
    monkeypatch.delenv("CAMPUS_MAIL_USER", raising=False)
    monkeypatch.delenv("CAMPUS_MAIL_PASSWORD", raising=False)
    def blocked(*args, **kwargs):
        pytest.fail("Unexpected external request")
    monkeypatch.setattr(weather, "urlopen", blocked)


@pytest.fixture
def config(tmp_path):
    return {"DATABASE": str(tmp_path / "test.sqlite3"), "TESTING": True}


@pytest.fixture
def app(config):
    return create_app(config)


@pytest.fixture
def client(app):
    client = app.test_client()
    credentials = dict(username="student", password="sample-pass-123")
    assert client.post("/api/register", json=credentials | {"email":"student@example.org"}).status_code == 201
    assert client.post("/api/login", json=credentials | {"role":"user"}).status_code == 200
    return client
