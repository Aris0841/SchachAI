import pytest

from chess_app import create_app


@pytest.fixture
def app(tmp_path):
    return create_app({"TESTING": True, "DATABASE": tmp_path / "test.sqlite", "AI_SECONDS": .05})


@pytest.fixture
def client(app):
    return app.test_client()


@pytest.fixture
def game(client):
    response = client.post("/api/games", json={"color": "white", "level": "normal"})
    assert response.status_code == 201
    return "/api/games/" + response.json["id"]
