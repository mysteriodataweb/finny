//! Finny Guard : vérifie une allocation VIRTUELLE et enregistre la décision (Devnet uniquement).
//!
//! Le programme recalcule tout lui-même : il ne reçoit jamais de booléen « approved ».
//! Il vérifie les règles codées ici, pas la véracité des prix ni l'analyse de l'IA.
use anchor_lang::prelude::*;

pub mod rules;
pub mod state;

use rules::AllocationLine;
use state::{Decision, Policy};

declare_id!("4GgmfZyJiZEsjX3RJ1udKsLbZvEyP68nkLNKU7FJyT38");

pub const POLICY_SEED: &[u8] = b"policy";
pub const DECISION_SEED: &[u8] = b"decision";
pub const STATUS_APPROVED: u8 = 1;
pub const STATUS_REJECTED: u8 = 2;

#[program]
pub mod risk_guard {
    use super::*;

    pub fn initialize_policy(ctx: Context<InitializePolicy>, max_asset_bps: u16) -> Result<()> {
        check_limit(max_asset_bps)?;
        ctx.accounts.policy.set_inner(Policy {
            authority: ctx.accounts.authority.key(),
            max_asset_bps,
            version: 1,
            bump: ctx.bumps.policy,
        });
        Ok(())
    }

    pub fn update_policy(ctx: Context<UpdatePolicy>, max_asset_bps: u16) -> Result<()> {
        check_limit(max_asset_bps)?;
        let policy = &mut ctx.accounts.policy;
        policy.version = policy.version.checked_add(1).ok_or(GuardError::VersionOverflow)?;
        policy.max_asset_bps = max_asset_bps;
        Ok(())
    }

    /// Réussit aussi en cas de rejet : une transaction en erreur annulerait l'enregistrement de REJECTED.
    pub fn evaluate_and_record(
        ctx: Context<EvaluateAndRecord>,
        nonce: u64,
        allocations: Vec<AllocationLine>,
    ) -> Result<()> {
        let policy = &ctx.accounts.policy;
        let result = rules::evaluate(&allocations, policy.max_asset_bps);
        let decision = Decision {
            policy: policy.key(),
            policy_version: policy.version,
            max_asset_bps: policy.max_asset_bps,
            nonce,
            decision_hash: rules::decision_hash(&allocations),
            status: if result.approved() { STATUS_APPROVED } else { STATUS_REJECTED },
            reasons: result.reasons,
            total_bps: result.total_bps,
            max_asset_bps_seen: result.max_asset_bps_seen,
            timestamp: Clock::get()?.unix_timestamp,
            bump: ctx.bumps.decision,
        };
        ctx.accounts.decision.set_inner(decision);
        msg!("Finny Guard: {}", if result.approved() { "APPROVED" } else { "REJECTED" });
        Ok(())
    }
}

fn check_limit(max_asset_bps: u16) -> Result<()> {
    require!((1..=10_000).contains(&max_asset_bps), GuardError::InvalidLimit);
    Ok(())
}

#[derive(Accounts)]
pub struct InitializePolicy<'info> {
    #[account(mut)]
    pub authority: Signer<'info>,
    #[account(
        init,
        payer = authority,
        space = 8 + Policy::INIT_SPACE,
        seeds = [POLICY_SEED, authority.key().as_ref()],
        bump
    )]
    pub policy: Account<'info, Policy>,
    pub system_program: Program<'info, System>,
}

#[derive(Accounts)]
pub struct UpdatePolicy<'info> {
    pub authority: Signer<'info>,
    #[account(
        mut,
        seeds = [POLICY_SEED, policy.authority.as_ref()],
        bump = policy.bump,
        has_one = authority @ GuardError::Unauthorized
    )]
    pub policy: Account<'info, Policy>,
}

#[derive(Accounts)]
#[instruction(nonce: u64)]
pub struct EvaluateAndRecord<'info> {
    #[account(mut)]
    pub authority: Signer<'info>,
    #[account(
        seeds = [POLICY_SEED, policy.authority.as_ref()],
        bump = policy.bump,
        has_one = authority @ GuardError::Unauthorized
    )]
    pub policy: Account<'info, Policy>,
    #[account(
        init,
        payer = authority,
        space = 8 + Decision::INIT_SPACE,
        seeds = [DECISION_SEED, policy.key().as_ref(), &nonce.to_le_bytes()],
        bump
    )]
    pub decision: Account<'info, Decision>,
    pub system_program: Program<'info, System>,
}

#[error_code]
pub enum GuardError {
    #[msg("Only the policy authority can do this")]
    Unauthorized,
    #[msg("max_asset_bps must be between 1 and 10000")]
    InvalidLimit,
    #[msg("Policy version overflow")]
    VersionOverflow,
}
