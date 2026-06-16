#!/usr/bin/env bash
set -euo pipefail

API_URL="${API_URL:-http://127.0.0.1:8000}"
ROOT_DIR="$(cd "$(dirname "$0")/.." && pwd)"

echo "==> POST sample transaction"
CREATE_RESPONSE=$(curl -s -X POST "${API_URL}/transactions" \
  -H "Content-Type: application/json" \
  -d '{"user_id":"u1","amount":15000,"currency":"INR","merchant_category":"electronics"}')
echo "$CREATE_RESPONSE"

TX_ID=$(echo "$CREATE_RESPONSE" | python3 -c "import sys, json; print(json.load(sys.stdin)['id'])")

echo ""
echo "==> Run worker once"
cd "${ROOT_DIR}/worker"
node worker.js --once

echo ""
echo "==> GET scored transaction"
curl -s "${API_URL}/transactions/${TX_ID}"
echo ""
