"""Two admins approving at once. This needs real connections, so it has its own database."""

from collections.abc import Callable, Iterator
from concurrent.futures import ThreadPoolExecutor
from contextlib import suppress
from pathlib import Path
from threading import Barrier, BrokenBarrierError

import pytest
from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
from sqlalchemy import Engine, create_engine, func, select
from sqlalchemy.engine import URL
from sqlalchemy.orm import Session

from app.core.database import get_session
from app.core.errors import AppError
from app.main import app
from app.models import LeaveDay, User
from app.models.enums import UserRole
from app.services import leave
from tests.helpers import (
    SetTime,
    active_employee,
    admin_headers,
    approve_leave,
    colleague,
    login,
    request_leave,
)

BACKEND_DIR = Path(__file__).resolve().parents[1]


@pytest.fixture
def committed(make_database: Callable[[], URL]) -> Iterator[tuple[TestClient, Engine]]:
    """The app on a database where commits are real and separate connections see them."""
    url = make_database()
    config = Config(BACKEND_DIR / "alembic.ini")
    config.attributes["database_url"] = url
    command.upgrade(config, "head")
    engine = create_engine(url, connect_args={"prepare_threshold": None})

    def override() -> Iterator[Session]:
        with Session(engine, expire_on_commit=False) as session:
            yield session

    app.dependency_overrides[get_session] = override
    yield TestClient(app, base_url="https://testserver"), engine
    app.dependency_overrides.clear()
    engine.dispose()


def test_two_approvals_at_once_cannot_both_take_the_last_place(
    committed: tuple[TestClient, Engine], at: SetTime, monkeypatch: pytest.MonkeyPatch
) -> None:
    client, engine = committed
    at(10, 18)
    with Session(engine, expire_on_commit=False) as db:
        admin = admin_headers(client, db)
        admin_id = db.scalar(select(User.id).where(User.role == UserRole.ADMIN))
    active_employee(client, admin, joining_date="2026-01-01")
    outlet_id = client.get("/api/v1/admin/outlets", headers=admin).json()[0]["id"]

    requests = []
    for phone in ("+919000000002", "+919000000003", "+919000000004"):
        if phone == "+919000000002":
            headers = login(client, phone)
        else:
            _, headers = colleague(client, admin, outlet_id, phone)
        requests.append(request_leave(client, headers, "2026-03-13", "2026-03-13").json()["id"])
    # One of the two places is taken.
    assert approve_leave(client, admin, requests[0]).status_code == 200

    # Each approval waits here after counting, so without a lock both would see one place free.
    barrier = Barrier(2)
    count = leave._others_on_leave

    def count_then_wait(*args):
        counts = count(*args)
        with suppress(BrokenBarrierError):
            barrier.wait(timeout=5)
        return counts

    monkeypatch.setattr(leave, "_others_on_leave", count_then_wait)

    def decide(request_id: int) -> str:
        with Session(engine, expire_on_commit=False) as session:
            try:
                leave.approve(
                    session,
                    actor_id=admin_id,
                    request_id=request_id,
                    override_reason=None,
                    note=None,
                )
            except AppError as refused:
                return refused.code
            return "approved"

    with ThreadPoolExecutor(max_workers=2) as pool:
        results = sorted(pool.map(decide, requests[1:]))

    assert results == ["OUTLET_LEAVE_LIMIT", "approved"]
    with Session(engine) as db:
        assert db.scalar(select(func.count()).select_from(LeaveDay)) == 2
