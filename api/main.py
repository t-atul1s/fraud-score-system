from datetime import datetime, timezone
from typing import Literal

from fastapi import FastAPI, HTTPException, Query
from pydantic import BaseModel, Field

app = FastAPI()

_transactions: dict[str, dict] = {}
_next_id: int = 1


class TransactionCreate(BaseModel):
    user_id: str
    amount: float = Field(gt=0)
    currency: str = "INR"
    merchant_category: str
    timestamp: datetime | None = None
    id: str | None = None


class ScoreCreate(BaseModel):
    transaction_id: str
    risk_score: float = Field(ge=0.0, le=1.0)
    risk_level: Literal["low", "medium", "high"]
    reasons: list[str]


class Transaction(BaseModel):
    id: str
    user_id: str
    amount: float
    currency: str
    merchant_category: str
    timestamp: datetime
    status: Literal["pending", "scored"]
    risk_score: float | None = None
    risk_level: Literal["low", "medium", "high"] | None = None
    reasons: list[str] | None = None


def _find_transaction(tx_id: str) -> dict:
    tx = _transactions.get(tx_id)
    if tx is None:
        raise HTTPException(status_code=404, detail="Transaction not found")
    return tx


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@app.post("/transactions", response_model=Transaction, status_code=201)
def create_transaction(body: TransactionCreate) -> Transaction:
    global _next_id

    tx_id = body.id or f"tx-{_next_id}"
    if tx_id in _transactions:
        raise HTTPException(status_code=400, detail="Transaction id already exists")

    if body.id is None:
        _next_id += 1

    timestamp = body.timestamp or datetime.now(timezone.utc)
    tx = Transaction(
        id=tx_id,
        user_id=body.user_id,
        amount=body.amount,
        currency=body.currency,
        merchant_category=body.merchant_category,
        timestamp=timestamp,
        status="pending",
    )
    _transactions[tx_id] = tx.model_dump(mode="json")
    return tx


@app.get("/transactions", response_model=list[Transaction])
def list_transactions(
    status: Literal["pending", "scored"] | None = Query(default=None),
) -> list[Transaction]:
    txs = list(_transactions.values())
    if status is not None:
        txs = [tx for tx in txs if tx["status"] == status]
    txs.sort(key=lambda tx: tx["timestamp"], reverse=True)
    return [Transaction(**tx) for tx in txs]


@app.get("/transactions/{tx_id}", response_model=Transaction)
def get_transaction(tx_id: str) -> Transaction:
    return Transaction(**_find_transaction(tx_id))


@app.post("/transactions/{tx_id}/score", response_model=Transaction)
def score_transaction(tx_id: str, body: ScoreCreate) -> Transaction:
    tx = _find_transaction(tx_id)

    if body.transaction_id != tx_id:
        raise HTTPException(
            status_code=400,
            detail="transaction_id in body must match path id",
        )

    if tx["status"] == "scored":
        raise HTTPException(status_code=400, detail="Transaction already scored")

    tx["status"] = "scored"
    tx["risk_score"] = body.risk_score
    tx["risk_level"] = body.risk_level
    tx["reasons"] = body.reasons
    _transactions[tx_id] = tx
    return Transaction(**tx)


def reset_state() -> None:
    """Reset in-memory state (for tests)."""
    global _transactions, _next_id
    _transactions = {}
    _next_id = 1
