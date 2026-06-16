# Fraud Score System (Exercise A3)

A polyglot mini fraud-scoring system: **FastAPI** ingests transactions, a **Node.js worker** polls for pending items and orchestrates scoring, and a **Rust CLI** computes rule-based risk scores. Three local processes, no Docker or external services.

## Architecture

```mermaid
flowchart LR
  Client -->|POST /transactions| FastAPI
  Worker -->|GET ?status=pending| FastAPI
  Worker -->|stdin JSON| RustScorer
  RustScorer -->|stdout JSON| Worker
  Worker -->|POST /score| FastAPI
  Client -->|GET /transactions/id| FastAPI
```

```
Client (curl)
    │ POST /transactions
    ▼
FastAPI (api/)          stores txn with status "pending"
    │
    │ GET /transactions?status=pending   (polled by worker)
    ▼
Node worker (worker/)     for each pending txn:
    │                       spawn Rust CLI with JSON on stdin
    ▼
Rust scorer (scorer/)     reads JSON → writes risk JSON to stdout
    │
    │ POST /transactions/{id}/score
    ▼
FastAPI                   status "scored", stores risk_score + reasons
    │
    │ GET /transactions/{id}
    ▼
Client                    full txn + score
```

## Prerequisites

- Python 3.13.7
- Node v22.17.1
- Rust 1.96.0 (`rustc`, `cargo`)

## Build scorer

```bash
cd scorer && cargo build --release
```

The worker defaults to the debug binary at `scorer/target/debug/fraud-scorer`. After `cargo build` (without `--release`), that path is used automatically. For release:

```bash
export SCORER_BIN=../scorer/target/release/fraud-scorer
```

## Run order (three terminals)

### Terminal 1 — API

```bash
cd api
pip install -r requirements.txt
uvicorn main:app --port 8000
```

### Terminal 2 — Worker

```bash
cd worker
node worker.js
```

Use `node worker.js --once` to process pending transactions once (useful for testing).

### Terminal 3 — Test curls

```bash
curl -X POST http://127.0.0.1:8000/transactions \
  -H "Content-Type: application/json" \
  -d '{"user_id":"u1","amount":15000,"currency":"INR","merchant_category":"electronics"}'

# wait a few seconds for worker

curl http://127.0.0.1:8000/transactions/tx-1
```

## Data contract

### Transaction (input to API and Rust scorer)

```json
{
  "id": "tx-1",
  "user_id": "user-42",
  "amount": 15000.0,
  "currency": "INR",
  "merchant_category": "electronics",
  "timestamp": "2026-06-16T10:00:00Z"
}
```

### Score result (Rust stdout → Node → API)

```json
{
  "transaction_id": "tx-1",
  "risk_score": 0.5,
  "risk_level": "medium",
  "reasons": ["amount_above_10000", "high_risk_category_electronics"]
}
```

- `risk_score`: float 0.0–1.0
- `risk_level`: `"low"` (<0.3), `"medium"` (0.3–0.7), `"high"` (>0.7)
- `reasons`: string array of rule names triggered

## Scoring rules (Rust)

| Rule | Condition | Score bump |
|------|-----------|------------|
| high_amount | amount > 10,000 | +0.35 |
| very_high_amount | amount > 50,000 | +0.25 (stackable) |
| risky_category | gambling, crypto, wire_transfer | +0.40 |
| medium_category | electronics, jewelry | +0.15 |

Score is capped at 1.0. Empty/missing category → no category bump.

## Tests

### Rust (≥3 unit tests)

```bash
cd scorer && cargo test
```

### FastAPI (≥3 pytest tests)

```bash
cd api && pip install -r requirements.txt && python3 -m pytest -v
```

### Integration

With the API running on port 8000:

```bash
./integration/run_demo.sh
```

Or manually: POST a transaction, run `node worker.js --once`, then GET the result.

## Integration proof (manual E2E)

```bash
# POST — creates pending transaction
$ curl -s -X POST http://127.0.0.1:8000/transactions \
  -H "Content-Type: application/json" \
  -d '{"user_id":"u1","amount":15000,"currency":"INR","merchant_category":"electronics"}'
{"id":"tx-1","user_id":"u1","amount":15000.0,"currency":"INR","merchant_category":"electronics","timestamp":"2026-06-16T16:34:39.919274Z","status":"pending","risk_score":null,"risk_level":null,"reasons":null}

# After worker processes (node worker.js --once or ~2s poll):
$ curl -s http://127.0.0.1:8000/transactions/tx-1
{"id":"tx-1","user_id":"u1","amount":15000.0,"currency":"INR","merchant_category":"electronics","timestamp":"2026-06-16T16:34:39.919274Z","status":"scored","risk_score":0.5,"risk_level":"medium","reasons":["amount_above_10000","high_risk_category_electronics"]}
```

## Verification notes

| Component | Status |
|-----------|--------|
| Rust scorer + unit tests | Agent-generated; `cargo test` passes (3/3) |
| FastAPI API + pytest | Agent-generated; `pytest -v` passes (3/3) |
| Node worker | Agent-generated; E2E verified with integration script |
| End-to-end curl flow | Manually verified via `integration/run_demo.sh` |

## Project layout

```
fraud-score-system/
├── README.md
├── api/           # FastAPI ingestion & results
├── worker/        # Node.js polling worker
├── scorer/        # Rust CLI scoring engine
└── integration/   # run_demo.sh
```
