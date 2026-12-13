import pytest
from fastapi.testclient import TestClient

from riparia.server.app import create_app


@pytest.fixture
def db(tmp_path):
    return str(tmp_path / "riparia.db")


@pytest.fixture
def app(db):
    return create_app(db)


@pytest.fixture
def client(app):
    with TestClient(app) as c:
        yield c


@pytest.fixture
def room(client):
    r = client.post("/api/rooms", json={"scenario": "generic"}).json()
    return r


def join(client, code, nickname, role, side=None, consent=True):
    body = {"nickname": nickname, "role": role, "consent": consent}
    if side:
        body["side"] = side
    r = client.post(f"/api/rooms/{code}/join", json=body)
    assert r.status_code == 200, r.text
    return r.json()
