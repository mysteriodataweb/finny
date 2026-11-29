//! Le vrai programme compilé (.so) exécuté dans LiteSVM (Solana en mémoire, sans réseau).
use {
    anchor_lang::{
        prelude::Pubkey,
        solana_program::{instruction::Instruction, system_program},
        AccountDeserialize, InstructionData, ToAccountMetas,
    },
    litesvm::LiteSVM,
    risk_guard::{
        rules::{self, AllocationLine, ASSET_BTC, ASSET_CASH, ASSET_ETH, ASSET_SP500_ETF},
        state::{Decision, Policy},
        DECISION_SEED, POLICY_SEED, STATUS_APPROVED, STATUS_REJECTED,
    },
    solana_keypair::Keypair,
    solana_message::{Message, VersionedMessage},
    solana_signer::Signer,
    solana_transaction::versioned::VersionedTransaction,
};

struct Env {
    svm: LiteSVM,
    authority: Keypair,
    policy: Pubkey,
}

fn lines(items: &[(u8, i64)]) -> Vec<AllocationLine> {
    items.iter().map(|&(asset, bps)| AllocationLine { asset, bps }).collect()
}

fn accepted() -> Vec<AllocationLine> {
    lines(&[(ASSET_BTC, 2500), (ASSET_ETH, 2500), (ASSET_SP500_ETF, 3000), (ASSET_CASH, 2000)])
}

fn rejected() -> Vec<AllocationLine> {
    lines(&[(ASSET_BTC, 4000), (ASSET_ETH, 2000), (ASSET_SP500_ETF, 4000)])
}

fn send(svm: &mut LiteSVM, signer: &Keypair, ix: Instruction) -> Result<(), String> {
    svm.expire_blockhash();
    let msg = Message::new_with_blockhash(&[ix], Some(&signer.pubkey()), &svm.latest_blockhash());
    let tx = VersionedTransaction::try_new(VersionedMessage::Legacy(msg), &[signer]).unwrap();
    svm.send_transaction(tx).map(|_| ()).map_err(|e| format!("{:?} {:?}", e.err, e.meta.logs))
}

fn initialize_ix(authority: Pubkey, policy: Pubkey, max_asset_bps: u16) -> Instruction {
    Instruction::new_with_bytes(
        risk_guard::id(),
        &risk_guard::instruction::InitializePolicy { max_asset_bps }.data(),
        risk_guard::accounts::InitializePolicy { authority, policy, system_program: system_program::ID }
            .to_account_metas(None),
    )
}

fn update_ix(authority: Pubkey, policy: Pubkey, max_asset_bps: u16) -> Instruction {
    Instruction::new_with_bytes(
        risk_guard::id(),
        &risk_guard::instruction::UpdatePolicy { max_asset_bps }.data(),
        risk_guard::accounts::UpdatePolicy { authority, policy }.to_account_metas(None),
    )
}

fn decision_address(policy: &Pubkey, nonce: u64) -> Pubkey {
    Pubkey::find_program_address(&[DECISION_SEED, policy.as_ref(), &nonce.to_le_bytes()], &risk_guard::id()).0
}

fn evaluate_ix(authority: Pubkey, policy: Pubkey, nonce: u64, allocations: Vec<AllocationLine>) -> Instruction {
    Instruction::new_with_bytes(
        risk_guard::id(),
        &risk_guard::instruction::EvaluateAndRecord { nonce, allocations }.data(),
        risk_guard::accounts::EvaluateAndRecord {
            authority,
            policy,
            decision: decision_address(&policy, nonce),
            system_program: system_program::ID,
        }
        .to_account_metas(None),
    )
}

fn funded(svm: &mut LiteSVM) -> Keypair {
    let key = Keypair::new();
    svm.airdrop(&key.pubkey(), 1_000_000_000).unwrap();
    key
}

fn policy_address(authority: &Pubkey) -> Pubkey {
    Pubkey::find_program_address(&[POLICY_SEED, authority.as_ref()], &risk_guard::id()).0
}

fn empty_env() -> Env {
    let mut svm = LiteSVM::new();
    let bytes = include_bytes!(concat!(env!("CARGO_TARGET_TMPDIR"), "/../deploy/risk_guard.so"));
    svm.add_program(risk_guard::id(), bytes).unwrap();
    let authority = funded(&mut svm);
    let policy = policy_address(&authority.pubkey());
    Env { svm, authority, policy }
}

fn env() -> Env {
    let mut e = empty_env();
    let ix = initialize_ix(e.authority.pubkey(), e.policy, 3000);
    send(&mut e.svm, &e.authority, ix).unwrap();
    e
}

impl Env {
    fn update(&mut self, max_asset_bps: u16) -> Result<(), String> {
        let ix = update_ix(self.authority.pubkey(), self.policy, max_asset_bps);
        send(&mut self.svm, &self.authority, ix)
    }

    fn evaluate(&mut self, nonce: u64, allocations: Vec<AllocationLine>) -> Result<(), String> {
        let ix = evaluate_ix(self.authority.pubkey(), self.policy, nonce, allocations);
        send(&mut self.svm, &self.authority, ix)
    }

    fn policy(&self) -> Policy {
        let account = self.svm.get_account(&self.policy).unwrap();
        Policy::try_deserialize(&mut account.data.as_slice()).unwrap()
    }

    fn decision(&self, nonce: u64) -> Option<Decision> {
        let account = self.svm.get_account(&decision_address(&self.policy, nonce))?;
        Some(Decision::try_deserialize(&mut account.data.as_slice()).unwrap())
    }
}

#[test]
fn initialize_stores_authority_and_limit() {
    let e = env();
    let p = e.policy();
    assert_eq!(p.authority, e.authority.pubkey());
    assert_eq!((p.max_asset_bps, p.version), (3000, 1));
}

#[test]
fn policy_cannot_be_initialized_twice() {
    let mut e = env();
    let ix = initialize_ix(e.authority.pubkey(), e.policy, 10_000);
    assert!(send(&mut e.svm, &e.authority, ix).is_err());
    assert_eq!(e.policy().max_asset_bps, 3000);
}

#[test]
fn invalid_limits_are_refused() {
    for bad in [0, 10_001] {
        let mut e = empty_env();
        let ix = initialize_ix(e.authority.pubkey(), e.policy, bad);
        assert!(send(&mut e.svm, &e.authority, ix).unwrap_err().contains("InvalidLimit"));
        let mut e = env();
        assert!(e.update(bad).unwrap_err().contains("InvalidLimit"));
        assert_eq!((e.policy().max_asset_bps, e.policy().version), (3000, 1));
    }
}

#[test]
fn compliant_allocation_is_recorded_as_approved() {
    let mut e = env();
    e.evaluate(1, accepted()).unwrap();
    let d = e.decision(1).unwrap();
    assert_eq!((d.status, d.reasons), (STATUS_APPROVED, 0));
    assert_eq!((d.total_bps, d.max_asset_bps_seen, d.max_asset_bps), (10_000, 3000, 3000));
    assert_eq!((d.policy, d.policy_version, d.nonce), (e.policy, 1, 1));
    assert_eq!(d.decision_hash, rules::decision_hash(&accepted()));
}

#[test]
fn rejection_succeeds_and_stays_recorded() {
    let mut e = env();
    e.evaluate(2, rejected()).unwrap();
    let d = e.decision(2).unwrap();
    assert_eq!((d.status, d.reasons), (STATUS_REJECTED, rules::ASSET_LIMIT_EXCEEDED));
    assert_eq!((d.total_bps, d.max_asset_bps_seen), (10_000, 4000));
}

#[test]
fn extreme_or_malformed_allocations_are_recorded_as_rejected() {
    let mut e = env();
    let cases = [
        lines(&[]),
        lines(&[(255, 10_000)]),
        lines(&[(ASSET_CASH, i64::MAX), (ASSET_BTC, i64::MAX)]),
        lines(&[(ASSET_CASH, i64::MIN), (ASSET_BTC, i64::MIN)]),
        lines(&[(ASSET_CASH, 0); 21]),
    ];
    for (i, case) in cases.into_iter().enumerate() {
        e.evaluate(i as u64, case).unwrap();
        assert_eq!(e.decision(i as u64).unwrap().status, STATUS_REJECTED);
    }
}

#[test]
fn a_decision_cannot_be_overwritten() {
    let mut e = env();
    e.evaluate(7, rejected()).unwrap();
    assert!(e.evaluate(7, accepted()).is_err());
    assert_eq!(e.decision(7).unwrap().status, STATUS_REJECTED);
    e.evaluate(8, rejected()).unwrap(); // la même allocation peut être soumise de nouveau
}

#[test]
fn stranger_cannot_update_policy_nor_record_decisions() {
    let mut e = env();
    let stranger = funded(&mut e.svm);
    let ix = update_ix(stranger.pubkey(), e.policy, 10_000);
    assert!(send(&mut e.svm, &stranger, ix).unwrap_err().contains("Unauthorized"));
    let ix = evaluate_ix(stranger.pubkey(), e.policy, 1, accepted());
    assert!(send(&mut e.svm, &stranger, ix).unwrap_err().contains("Unauthorized"));
    assert_eq!((e.policy().max_asset_bps, e.policy().version), (3000, 1));
    assert!(e.decision(1).is_none());
}

#[test]
fn authority_must_sign() {
    let mut e = env();
    let stranger = funded(&mut e.svm);
    // L'étranger désigne la vraie autorité, mais sans sa signature.
    let mut ix = update_ix(e.authority.pubkey(), e.policy, 10_000);
    for meta in ix.accounts.iter_mut() {
        meta.is_signer = false;
    }
    assert!(send(&mut e.svm, &stranger, ix).unwrap_err().contains("AccountNotSigner"));
    assert_eq!(e.policy().max_asset_bps, 3000);
}

#[test]
fn updated_limit_applies_to_next_decisions_only() {
    let mut e = env();
    e.evaluate(1, accepted()).unwrap();
    e.update(2000).unwrap();
    assert_eq!(e.policy().version, 2);
    e.evaluate(2, accepted()).unwrap();
    let (before, after) = (e.decision(1).unwrap(), e.decision(2).unwrap());
    assert_eq!((before.status, before.policy_version), (STATUS_APPROVED, 1));
    assert_eq!((after.status, after.policy_version, after.max_asset_bps), (STATUS_REJECTED, 2, 2000));
}
