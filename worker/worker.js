const { spawn } = require("child_process");
const path = require("path");

const API_URL = process.env.API_URL || "http://127.0.0.1:8000";
const SCORER_BIN =
  process.env.SCORER_BIN ||
  path.join(__dirname, "../scorer/target/debug/fraud-scorer");
const POLL_INTERVAL_MS = 2000;
const runOnce = process.argv.includes("--once");

async function fetchPendingTransactions() {
  const response = await fetch(`${API_URL}/transactions?status=pending`);
  if (!response.ok) {
    throw new Error(`Failed to fetch pending transactions: ${response.status}`);
  }
  return response.json();
}

function runScorer(transaction) {
  return new Promise((resolve, reject) => {
    const attempt = (retry) => {
      const child = spawn(SCORER_BIN, [], { stdio: ["pipe", "pipe", "pipe"] });
      let stdout = "";
      let stderr = "";

      child.stdout.on("data", (chunk) => {
        stdout += chunk.toString();
      });
      child.stderr.on("data", (chunk) => {
        stderr += chunk.toString();
      });

      child.on("error", (err) => {
        reject(err);
      });

      child.on("close", (code) => {
        if (code !== 0) {
          const error = new Error(
            stderr.trim() || `Scorer exited with code ${code}`,
          );
          if (!retry) {
            attempt(true);
            return;
          }
          reject(error);
          return;
        }

        try {
          resolve(JSON.parse(stdout.trim()));
        } catch (err) {
          if (!retry) {
            attempt(true);
            return;
          }
          reject(err);
        }
      });

      child.stdin.write(JSON.stringify(transaction));
      child.stdin.end();
    };

    attempt(false);
  });
}

async function postScore(txId, score) {
  const response = await fetch(`${API_URL}/transactions/${txId}/score`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(score),
  });
  if (!response.ok) {
    const body = await response.text();
    throw new Error(`Failed to post score for ${txId}: ${response.status} ${body}`);
  }
  return response.json();
}

async function processPending() {
  const pending = await fetchPendingTransactions();
  if (pending.length === 0) {
    return 0;
  }

  let scored = 0;
  for (const tx of pending) {
    try {
      const score = await runScorer(tx);
      const result = await postScore(tx.id, score);
      console.log(
        `Scored ${result.id}: risk_score=${result.risk_score} risk_level=${result.risk_level}`,
      );
      scored += 1;
    } catch (err) {
      console.error(`Failed to score ${tx.id}: ${err.message}`);
    }
  }
  return scored;
}

async function main() {
  console.log(`Worker started (API=${API_URL}, scorer=${SCORER_BIN})`);

  if (runOnce) {
    const count = await processPending();
    console.log(`Processed ${count} transaction(s)`);
    return;
  }

  while (true) {
    try {
      await processPending();
    } catch (err) {
      console.error(`Poll error: ${err.message}`);
    }
    await new Promise((resolve) => setTimeout(resolve, POLL_INTERVAL_MS));
  }
}

main().catch((err) => {
  console.error(err);
  process.exit(1);
});
