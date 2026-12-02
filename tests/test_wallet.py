from concurrent.futures import ThreadPoolExecutor

import pytest
from fastapi.testclient import TestClient

from app.main import app


@pytest.fixture
def client(tmp_path, monkeypatch):
    monkeypatch.setenv("WALLET_DB_PATH", str(tmp_path / "test-wallet.db"))
    with TestClient(app) as test_client:
        yield test_client


def create_account(client):
    response = client.post("/accounts")
    assert response.status_code == 201
    return response.json()["id"]


def test_transfer_succeeds(client):
    source_id = create_account(client)
    destination_id = create_account(client)
    assert client.post(
        f"/accounts/{source_id}/deposits", json={"amount_paise": 500}
    ).status_code == 200

    response = client.post(
        "/transfers",
        json={
            "from_account_id": source_id,
            "to_account_id": destination_id,
            "amount_paise": 175,
        },
    )

    assert response.status_code == 200
    assert client.get(f"/accounts/{source_id}").json()["balance_paise"] == 325
    assert client.get(f"/accounts/{destination_id}").json()["balance_paise"] == 175


def test_transfer_is_refused_without_funds(client):
    source_id = create_account(client)
    destination_id = create_account(client)

    response = client.post(
        "/transfers",
        json={
            "from_account_id": source_id,
            "to_account_id": destination_id,
            "amount_paise": 1,
        },
    )

    assert response.status_code == 409
    assert client.get(f"/accounts/{source_id}").json()["balance_paise"] == 0
    assert client.get(f"/accounts/{destination_id}").json()["balance_paise"] == 0


@pytest.mark.parametrize("amount", [1.5, "100", True, 0, -1, 1_000_000_000_001])
def test_deposit_rejects_invalid_amounts(client, amount):
    account_id = create_account(client)

    response = client.post(
        f"/accounts/{account_id}/deposits", json={"amount_paise": amount}
    )

    assert response.status_code == 422


def test_missing_account_returns_404(client):
    assert client.get("/accounts/999999").status_code == 404
    assert client.post(
        "/accounts/999999/deposits", json={"amount_paise": 1}
    ).status_code == 404


def test_parallel_transfers_preserve_total_balance(client):
    source_id = create_account(client)
    destination_ids = [create_account(client) for _ in range(4)]
    client.post(
        f"/accounts/{source_id}/deposits", json={"amount_paise": 1_000}
    )
    initial_total = sum(
        client.get(f"/accounts/{account_id}").json()["balance_paise"]
        for account_id in [source_id, *destination_ids]
    )

    def send_transfer(index):
        return client.post(
            "/transfers",
            json={
                "from_account_id": source_id,
                "to_account_id": destination_ids[index % len(destination_ids)],
                "amount_paise": 100,
            },
        )

    with ThreadPoolExecutor(max_workers=12) as executor:
        responses = list(executor.map(send_transfer, range(40)))

    assert sum(response.status_code == 200 for response in responses) == 10
    assert sum(response.status_code == 409 for response in responses) == 30
    balances = [
        client.get(f"/accounts/{account_id}").json()["balance_paise"]
        for account_id in [source_id, *destination_ids]
    ]
    assert sum(balances) == initial_total
    assert all(balance >= 0 for balance in balances)
    assert balances[0] == 0
