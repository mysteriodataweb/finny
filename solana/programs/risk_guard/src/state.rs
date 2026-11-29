use anchor_lang::prelude::*;

/// Politique de risque. Adresse : ["policy", authority].
#[account]
#[derive(InitSpace)]
pub struct Policy {
    pub authority: Pubkey,
    pub max_asset_bps: u16,
    /// Augmente à chaque modification : une décision indique la version appliquée.
    pub version: u32,
    pub bump: u8,
}

/// Décision enregistrée, jamais modifiée. Adresse : ["decision", policy, nonce].
#[account]
#[derive(InitSpace)]
pub struct Decision {
    pub policy: Pubkey,
    pub policy_version: u32,
    /// Limite appliquée au moment de la décision.
    pub max_asset_bps: u16,
    pub nonce: u64,
    /// SHA-256 des allocations, calculé par le programme.
    pub decision_hash: [u8; 32],
    /// 1 = APPROVED, 2 = REJECTED.
    pub status: u8,
    /// Raisons du rejet, un bit par raison (voir rules.rs).
    pub reasons: u16,
    pub total_bps: i64,
    pub max_asset_bps_seen: i64,
    pub timestamp: i64,
    pub bump: u8,
}
