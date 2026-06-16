import pytest
from fastapi.testclient import TestClient

from main import app, reset_state

client = TestClient(app)


@pytest.fixture(autouse=True)
def clean_state():
    reset_state()
    yield
    reset_state()


def test_post_transaction_returns_pending():
    response = client.post(
        "/transactions",
        json={
            "user_id": "u1",
            "amount": 15000,
            "currency": "INR",
            "merchant_category": "electronics",
        },
    )
    assert response.status_code == 201
    data = response.json()
    assert data["status"] == "pending"
    assert data["id"] == "tx-1"
    assert data["user_id"] == "u1"
    assert data["amount"] == 15000


def test_post_score_returns_scored_transaction():
    create = client.post(
        "/transactions",
        json={
            "user_id": "u1",
            "amount": 15000,
            "merchant_category": "electronics",
        },
    )
    tx_id = create.json()["id"]

    score_body = {
        "transaction_id": tx_id,
        "risk_score": 0.72,
        "risk_level": "high",
        "reasons": ["amount_above_10000", "high_risk_category_electronics"],
    }
    score_response = client.post(f"/transactions/{tx_id}/score", json=score_body)
    assert score_response.status_code == 200
    assert score_response.json()["status"] == "scored"

    get_response = client.get(f"/transactions/{tx_id}")
    assert get_response.status_code == 200
    data = get_response.json()
    assert data["status"] == "scored"
    assert data["risk_score"] == 0.72
    assert data["risk_level"] == "high"
    assert data["reasons"] == [
        "amount_above_10000",
        "high_risk_category_electronics",
    ]


def test_validation_rejects_non_positive_amount():
    response = client.post(
        "/transactions",
        json={
            "user_id": "u1",
            "amount": 0,
            "merchant_category": "electronics",
        },
    )
    assert response.status_code == 422

    response = client.post(
        "/transactions",
        json={
            "user_id": "u1",
            "amount": -5,
            "merchant_category": "electronics",
        },
    )
    assert response.status_code == 422
