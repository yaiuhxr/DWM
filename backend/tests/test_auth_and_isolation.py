"""Tests for authentication, token revocation, password change, and strict user dataset isolation."""
from __future__ import annotations

from tests.conftest import auth_headers, register_user


def test_auth_lifecycle_and_revocation(client):
    reg = register_user(client, "alice.auth@example.com", "AlicePass!99", "Alice Analyst")
    access = reg["access_token"]
    refresh = reg["refresh_token"]

    # Duplicate email rejected
    dup = client.post(
        "/api/v1/auth/register",
        json={"email": "alice.auth@example.com", "full_name": "Alice2", "password": "Password!123", "include_demo_dataset": False},
    )
    assert dup.status_code == 409

    # Wrong password rejected
    bad = client.post("/api/v1/auth/login", json={"email": "alice.auth@example.com", "password": "WrongPassword"})
    assert bad.status_code == 401

    # Me works
    me = client.get("/api/v1/auth/me", headers=auth_headers(access))
    assert me.status_code == 200
    assert me.json()["email"] == "alice.auth@example.com"

    # Refresh works
    ref = client.post("/api/v1/auth/refresh", json={"refresh_token": refresh})
    assert ref.status_code == 200
    new_access = ref.json()["access_token"]

    # Password change invalidates prior tokens
    chg = client.post(
        "/api/v1/auth/change-password",
        headers=auth_headers(new_access),
        json={"current_password": "AlicePass!99", "new_password": "NewAlicePass!42"},
    )
    assert chg.status_code == 200
    brand_new_access = chg.json()["access_token"]

    stale = client.get("/api/v1/auth/me", headers=auth_headers(access))
    assert stale.status_code == 401

    # Logout revokes current token
    lo = client.post("/api/v1/auth/logout", headers=auth_headers(brand_new_access))
    assert lo.status_code == 200
    after_lo = client.get("/api/v1/auth/me", headers=auth_headers(brand_new_access))
    assert after_lo.status_code == 401


def test_cross_user_dataset_isolation(client):
    alice = register_user(client, "iso.alice@example.com")
    bob = register_user(client, "iso.bob@example.com")

    # Alice uploads a tiny valid CSV
    csv_bytes = (
        "customer_id,order_id,product_id,brand_name,tshirt_category,quantity,unit_price,unit_cost,order_date,order_status\n"
        "C1,O1,P1,Nike,Oversized,2,1500,750,2026-01-10,Completed\n"
        "C2,O2,P2,Adidas,Polo,1,1800,900,2026-02-10,Completed\n"
    ).encode("utf-8")

    prev = client.post(
        "/api/v1/datasets/preview",
        headers=auth_headers(alice["access_token"]),
        files={"file": ("alice.csv", csv_bytes, "text/csv")},
    )
    assert prev.status_code == 200, prev.text
    stage_token = prev.json()["stage_token"]

    # Bob cannot import Alice's staged token
    hijack = client.post(
        "/api/v1/datasets/import",
        headers=auth_headers(bob["access_token"]),
        data={"stage_token": stage_token, "name": "Stolen"},
    )
    assert hijack.status_code == 422

    # Alice imports cleanly
    imp = client.post(
        "/api/v1/datasets/import",
        headers=auth_headers(alice["access_token"]),
        data={"stage_token": stage_token, "name": "Alice Private", "auto_train_ml": "false"},
    )
    assert imp.status_code == 202
    ds_id = imp.json()["dataset_id"]

    # Bob cannot view, activate, or delete Alice's dataset
    assert client.get(f"/api/v1/datasets/{ds_id}", headers=auth_headers(bob["access_token"])).status_code == 404
    assert client.post(f"/api/v1/datasets/{ds_id}/activate", headers=auth_headers(bob["access_token"])).status_code == 404
    assert client.delete(f"/api/v1/datasets/{ds_id}", headers=auth_headers(bob["access_token"])).status_code == 404

    # Bob sees empty dataset list
    assert client.get("/api/v1/datasets", headers=auth_headers(bob["access_token"])).json() == []
