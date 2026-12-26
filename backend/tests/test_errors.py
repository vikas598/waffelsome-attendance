import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from pydantic import BaseModel

from app.core.errors import AppError, register_error_handlers


class Login(BaseModel):
    phone: str
    password: int


@pytest.fixture
def client() -> TestClient:
    app = FastAPI()
    register_error_handlers(app)

    @app.get("/outside")
    def outside() -> None:
        raise AppError("OUTSIDE_RADIUS", "You are too far away.", 422, distance_m=250)

    @app.post("/login")
    def login(body: Login) -> None:
        pass

    @app.get("/boom")
    def boom() -> None:
        raise RuntimeError("internal detail")

    return TestClient(app, raise_server_exceptions=False)


def test_app_error_keeps_extra_fields(client: TestClient) -> None:
    response = client.get("/outside")

    assert response.status_code == 422
    assert response.json() == {
        "code": "OUTSIDE_RADIUS",
        "message": "You are too far away.",
        "distance_m": 250,
    }


def test_validation_error_does_not_echo_the_input(client: TestClient) -> None:
    response = client.post("/login", json={"phone": "1", "password": "hunter2"})

    assert response.status_code == 422
    assert response.json()["code"] == "VALIDATION_ERROR"
    assert response.json()["fields"][0]["field"] == "body.password"
    assert "hunter2" not in response.text


def test_unknown_path(client: TestClient) -> None:
    response = client.get("/nothing-here")

    assert response.status_code == 404
    assert response.json() == {"code": "NOT_FOUND", "message": "Not Found"}


def test_unexpected_error_hides_details(client: TestClient) -> None:
    response = client.get("/boom")

    assert response.status_code == 500
    assert response.json()["code"] == "INTERNAL_SERVER_ERROR"
    assert "internal detail" not in response.text
