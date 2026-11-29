//! Règles pures, identiques au Risk Engine Python (cas communs : solana/risk_cases.json).
use anchor_lang::prelude::*;

pub const TOTAL_BPS: i128 = 10_000;
pub const MAX_LINES: usize = 20;

pub const ASSET_BTC: u8 = 0;
pub const ASSET_ETH: u8 = 1;
pub const ASSET_SP500_ETF: u8 = 2;
pub const ASSET_CASH: u8 = 3;

// Raisons de rejet : un bit chacune, pour les enregistrer toutes. Ne pas réattribuer.
pub const EMPTY_ALLOCATION: u16 = 1 << 0;
pub const TOO_MANY_LINES: u16 = 1 << 1;
pub const UNKNOWN_ASSET: u16 = 1 << 2;
pub const DUPLICATE_ASSET: u16 = 1 << 3;
pub const NEGATIVE_BPS: u16 = 1 << 4;
pub const ASSET_LIMIT_EXCEEDED: u16 = 1 << 5;
pub const TOTAL_MISMATCH: u16 = 1 << 6;

const HASH_DOMAIN: &[u8] = b"finny-risk-guard:v1";

#[derive(AnchorSerialize, AnchorDeserialize, Clone, Copy, Debug, PartialEq, Eq)]
pub struct AllocationLine {
    pub asset: u8,
    pub bps: i64,
}

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub struct Evaluation {
    /// 0 = aucune raison de rejet.
    pub reasons: u16,
    pub total_bps: i64,
    /// Plus forte allocation hors CASH.
    pub max_asset_bps_seen: i64,
}

impl Evaluation {
    pub fn approved(&self) -> bool {
        self.reasons == 0
    }
}

pub fn evaluate(lines: &[AllocationLine], max_asset_bps: u16) -> Evaluation {
    let reject = |reasons| Evaluation { reasons, total_bps: 0, max_asset_bps_seen: 0 };
    if lines.is_empty() {
        return reject(EMPTY_ALLOCATION);
    }
    if lines.len() > MAX_LINES {
        return reject(TOO_MANY_LINES);
    }

    let mut reasons = 0;
    let mut total: i128 = 0; // 20 valeurs i64 tiennent toujours dans un i128 : aucun dépassement
    let mut max_seen: i64 = 0;
    for (i, line) in lines.iter().enumerate() {
        if line.asset > ASSET_CASH {
            reasons |= UNKNOWN_ASSET;
        }
        if lines[..i].iter().any(|previous| previous.asset == line.asset) {
            reasons |= DUPLICATE_ASSET;
        }
        if line.bps < 0 {
            reasons |= NEGATIVE_BPS;
        }
        total += i128::from(line.bps);
        if line.asset != ASSET_CASH {
            max_seen = max_seen.max(line.bps);
            if line.bps > i64::from(max_asset_bps) {
                reasons |= ASSET_LIMIT_EXCEEDED;
            }
        }
    }
    if total != TOTAL_BPS {
        reasons |= TOTAL_MISMATCH;
    }
    Evaluation {
        reasons,
        total_bps: total.clamp(i128::from(i64::MIN), i128::from(i64::MAX)) as i64,
        max_asset_bps_seen: max_seen,
    }
}

/// SHA-256(domaine ‖ longueur u32 ‖ (actif u8, bps i64)…), petit-boutiste (format Borsh).
pub fn decision_hash(lines: &[AllocationLine]) -> [u8; 32] {
    let mut data = Vec::with_capacity(4 + lines.len() * 9);
    data.extend_from_slice(&(lines.len() as u32).to_le_bytes());
    for line in lines {
        data.push(line.asset);
        data.extend_from_slice(&line.bps.to_le_bytes());
    }
    solana_sha256_hasher::hashv(&[HASH_DOMAIN, &data]).to_bytes()
}

#[cfg(test)]
mod tests {
    use super::*;
    use serde_json::Value;

    fn asset_code(name: &str) -> u8 {
        match name {
            "BTC" => ASSET_BTC,
            "ETH" => ASSET_ETH,
            "SP500_ETF" => ASSET_SP500_ETF,
            "CASH" => ASSET_CASH,
            _ => 255,
        }
    }

    fn reason_bit(name: &str) -> u16 {
        match name {
            "EMPTY_ALLOCATION" => EMPTY_ALLOCATION,
            "TOO_MANY_LINES" => TOO_MANY_LINES,
            "UNKNOWN_ASSET" => UNKNOWN_ASSET,
            "DUPLICATE_ASSET" => DUPLICATE_ASSET,
            "NEGATIVE_BPS" => NEGATIVE_BPS,
            "ASSET_LIMIT_EXCEEDED" => ASSET_LIMIT_EXCEEDED,
            "TOTAL_MISMATCH" => TOTAL_MISMATCH,
            other => panic!("raison inconnue : {other}"),
        }
    }

    #[test]
    fn same_decisions_as_python() {
        let data: Value = serde_json::from_str(include_str!("../../../risk_cases.json")).unwrap();
        let limit = data["max_asset_bps"].as_u64().unwrap() as u16;
        for (name, code) in data["asset_codes"].as_object().unwrap() {
            assert_eq!(u64::from(asset_code(name)), code.as_u64().unwrap(), "{name}");
        }
        let (mut cases, mut hashes) = (0, 0);
        for case in data["cases"].as_array().unwrap() {
            let name = case["name"].as_str().unwrap();
            let lines: Vec<AllocationLine> = case["lines"]
                .as_array()
                .unwrap()
                .iter()
                .map(|l| AllocationLine {
                    asset: asset_code(l[0].as_str().unwrap()),
                    bps: l[1].as_i64().unwrap(),
                })
                .collect();
            let expected = case["reasons"]
                .as_array()
                .unwrap()
                .iter()
                .fold(0, |bits, r| bits | reason_bit(r.as_str().unwrap()));
            let result = evaluate(&lines, limit);
            assert_eq!(result.reasons, expected, "{name}");
            assert_eq!(result.approved(), case["status"] == "APPROVED", "{name}");
            if let Some(total) = case["total_bps"].as_i64() {
                assert_eq!(result.total_bps, total, "{name}");
            }
            if let Some(hash) = case["hash"].as_str() {
                let hex: String = decision_hash(&lines).iter().map(|b| format!("{b:02x}")).collect();
                assert_eq!(hex, hash, "{name}");
                hashes += 1;
            }
            cases += 1;
        }
        assert!(cases >= 16 && hashes >= 2, "cas communs manquants");
    }
}
