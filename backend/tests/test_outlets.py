import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import AuditLog, SheetSyncJob
from tests.helpers import add_outlet, add_shift, admin_headers, outlet_body

OUTLETS = "/api/v1/admin/outlets"
SHIFTS = "/api/v1/admin/shift-policies"


def test_a_new_installation_has_no_outlets(client: TestClient, db: Session) -> None:
    response = client.get(OUTLETS, headers=admin_headers(client, db))

    assert response.json() == []


def test_adding_an_outlet_is_audited_and_queued_for_the_sheet(
    client: TestClient, db: Session
) -> None:
    admin = admin_headers(client, db)

    outlet = add_outlet(client, admin, latitude=12.34567891)

    assert outlet["latitude"] == 12.345679
    actions = db.scalars(select(AuditLog.action)).all()
    assert "outlet_created" in actions
    job = db.scalars(select(SheetSyncJob)).one()
    assert (job.tab, job.record_key, job.status) == ("Outlets", str(outlet["id"]), "pending")


def test_a_second_change_keeps_one_pending_sync_row(client: TestClient, db: Session) -> None:
    admin = admin_headers(client, db)
    outlet = add_outlet(client, admin)

    response = client.patch(
        f"{OUTLETS}/{outlet['id']}", headers=admin, json={"radius_m": 150, "is_active": False}
    )

    assert response.json()["radius_m"] == 150
    assert response.json()["is_active"] is False
    assert response.json()["name"] == "Test outlet"
    assert len(db.scalars(select(SheetSyncJob)).all()) == 1


@pytest.mark.parametrize(
    "changes",
    [
        {"latitude": 90.1},
        {"latitude": -91},
        {"longitude": 180.5},
        {"radius_m": 0},
        {"radius_m": -5},
        {"name": "   "},
        {"address": ""},
        {"latitude": None},
    ],
)
def test_invalid_outlets_are_rejected(client: TestClient, db: Session, changes: dict) -> None:
    admin = admin_headers(client, db)

    response = client.post(OUTLETS, headers=admin, json=outlet_body(**changes))

    assert response.status_code == 422
    assert client.get(OUTLETS, headers=admin).json() == []


def test_outlet_names_are_unique_ignoring_case(client: TestClient, db: Session) -> None:
    admin = admin_headers(client, db)
    add_outlet(client, admin, name="Central")

    response = client.post(OUTLETS, headers=admin, json=outlet_body(name="CENTRAL"))

    assert response.status_code == 409
    assert response.json()["code"] == "OUTLET_NAME_IN_USE"


def test_first_shift_policy_is_the_default_and_the_default_can_move(
    client: TestClient, db: Session
) -> None:
    admin = admin_headers(client, db)

    first = add_shift(client, admin)
    second = add_shift(client, admin, name="10 hours", required_minutes=600)
    assert (first["is_default"], second["is_default"]) == (True, False)

    response = client.patch(f"{SHIFTS}/{second['id']}", headers=admin, json={"is_default": True})

    assert response.status_code == 200
    policies = client.get(SHIFTS, headers=admin).json()
    assert [p["is_default"] for p in policies] == [False, True]


def test_the_default_cannot_simply_be_removed(client: TestClient, db: Session) -> None:
    admin = admin_headers(client, db)
    first = add_shift(client, admin)

    response = client.patch(f"{SHIFTS}/{first['id']}", headers=admin, json={"is_default": False})

    assert response.status_code == 422


def test_an_outlet_shift_can_be_set_and_cleared(client: TestClient, db: Session) -> None:
    admin = admin_headers(client, db)
    shift = add_shift(client, admin)
    outlet = add_outlet(client, admin, shift_policy_id=shift["id"])

    cleared = client.patch(
        f"{OUTLETS}/{outlet['id']}", headers=admin, json={"shift_policy_id": None}
    )

    assert cleared.json()["shift_policy_id"] is None


def test_unknown_ids_are_not_found(client: TestClient, db: Session) -> None:
    admin = admin_headers(client, db)

    assert client.get(f"{OUTLETS}/999999", headers=admin).status_code == 404
    response = client.post(OUTLETS, headers=admin, json=outlet_body(shift_policy_id=999999))
    assert response.status_code == 404
