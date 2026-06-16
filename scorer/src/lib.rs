use serde::{Deserialize, Serialize};

#[derive(Debug, Deserialize, Serialize, PartialEq)]
pub struct Transaction {
    pub id: String,
    pub user_id: String,
    pub amount: f64,
    #[serde(default = "default_currency")]
    pub currency: String,
    pub merchant_category: String,
    pub timestamp: String,
}

fn default_currency() -> String {
    "INR".to_string()
}

#[derive(Debug, Serialize, PartialEq)]
pub struct ScoreResult {
    pub transaction_id: String,
    pub risk_score: f64,
    pub risk_level: String,
    pub reasons: Vec<String>,
}

pub fn score_transaction(tx: &Transaction) -> ScoreResult {
    let mut risk_score = 0.0;
    let mut reasons = Vec::new();

    if tx.amount > 10_000.0 {
        risk_score += 0.35;
        reasons.push("amount_above_10000".to_string());
    }
    if tx.amount > 50_000.0 {
        risk_score += 0.25;
        reasons.push("amount_above_50000".to_string());
    }

    let category = tx.merchant_category.trim();
    if !category.is_empty() {
        match category {
            "gambling" | "crypto" | "wire_transfer" => {
                risk_score += 0.40;
                reasons.push(format!("high_risk_category_{category}"));
            }
            "electronics" | "jewelry" => {
                risk_score += 0.15;
                reasons.push(format!("high_risk_category_{category}"));
            }
            _ => {}
        }
    }

    if risk_score > 1.0 {
        risk_score = 1.0;
    }

    let risk_level = if risk_score < 0.3 {
        "low"
    } else if risk_score <= 0.7 {
        "medium"
    } else {
        "high"
    };

    ScoreResult {
        transaction_id: tx.id.clone(),
        risk_score,
        risk_level: risk_level.to_string(),
        reasons,
    }
}

pub fn score_from_json(input: &str) -> Result<ScoreResult, String> {
    let tx: Transaction = serde_json::from_str(input).map_err(|e| e.to_string())?;
    Ok(score_transaction(&tx))
}

#[cfg(test)]
mod tests {
    use super::*;

    fn sample_tx(amount: f64, category: &str) -> Transaction {
        Transaction {
            id: "tx-1".to_string(),
            user_id: "user-42".to_string(),
            amount,
            currency: "INR".to_string(),
            merchant_category: category.to_string(),
            timestamp: "2026-06-16T10:00:00Z".to_string(),
        }
    }

    #[test]
    fn low_amount_safe_category_is_low_risk() {
        let result = score_transaction(&sample_tx(500.0, "groceries"));
        assert!(result.risk_score < 0.3);
        assert_eq!(result.risk_level, "low");
        assert!(result.reasons.is_empty());
    }

    #[test]
    fn high_amount_triggers_amount_rule() {
        let result = score_transaction(&sample_tx(15_000.0, "groceries"));
        assert!(result.risk_score >= 0.35);
        assert!(result.reasons.contains(&"amount_above_10000".to_string()));
    }

    #[test]
    fn gambling_category_is_high_risk() {
        let result = score_transaction(&sample_tx(15_000.0, "gambling"));
        assert!(result.risk_score > 0.7);
        assert_eq!(result.risk_level, "high");
        assert!(result
            .reasons
            .contains(&"high_risk_category_gambling".to_string()));
    }
}
