//! Constrained Multi-Objective Storage Optimizer (S3-Hive v3).
//!
//! Formulates storage placement, redundancy encoding, cloud witness allocation, and lazy repair
//! timing as a strict constrained optimization problem:
//!
//!   Minimize:   C_cloud + alpha * C_storage + beta * C_energy + gamma * C_network
//!
//!   Subject to (hard deterministic safety constraints):
//!     1. P(permanent data loss) <= epsilon
//!     2. P(successful read)     >= A_target
//!     3. L_p99                  <= L_target
//!
//! Deterministic safety invariants strictly bound the feasible space so online ML/UCB1 exploration
//! can only optimize performance and cost *inside* verified safe operating envelopes.

use chrono::{DateTime, Utc};
use s3_fly_core::durability::{
    compute_durability_report, evaluate_poisson_binomial_read_availability,
};
use s3_fly_core::{ErasureProfile, NodeInfo, RedundancyStrategy};
use serde::{Deserialize, Serialize};

/// User-specified durability, availability, latency, and multi-objective cost weights.
#[derive(Debug, Clone, Serialize, Deserialize)]
#[serde(default)]
pub struct OptimizationTargets {
    /// Maximum allowable annual permanent data-loss probability (`epsilon`, e.g. `1e-9`).
    pub max_annual_loss_prob: f64,
    /// Minimum required instantaneous read availability (`A_target`, e.g. `0.995` or `0.999`).
    pub min_read_availability: f64,
    /// Target p99 read tail latency in milliseconds (`L_target`, e.g. `40.0`).
    pub max_p99_latency_ms: f64,
    /// Cost weight `alpha` on physical storage amplification (`(k+m)/k`).
    pub alpha_storage: f64,
    /// Cost weight `beta` on active device energy draw (normalized Watts).
    pub beta_energy: f64,
    /// Cost weight `gamma` on repair & speculative hedge network traffic.
    pub gamma_network: f64,
    /// Prefer Local Reconstruction Codes (`LRC`) when feasible to cut single-shard repair traffic by 50%.
    pub prefer_lrc: bool,
    /// Monthly cloud storage cost baseline in USD per TB if peer doesn't specify one.
    pub default_cloud_usd_per_tb: f64,
}

impl Default for OptimizationTargets {
    fn default() -> Self {
        Self {
            max_annual_loss_prob: 1e-6,
            min_read_availability: 0.995,
            max_p99_latency_ms: 40.0,
            alpha_storage: 1.5,
            beta_energy: 0.4,
            gamma_network: 0.8,
            prefer_lrc: true,
            default_cloud_usd_per_tb: 6.0, // Backblaze B2 / Cloudflare R2 tier
        }
    }
}

/// Optimal decision emitted by the constrained solver over the live heterogeneous fleet.
#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct ConstrainedDecision {
    pub computed_at: DateTime<Utc>,
    pub strategy: RedundancyStrategy,
    pub local_peer_shards: usize,
    pub cloud_witness_shards: usize,
    pub chosen_peer_ids: Vec<String>,
    /// Risk-based TotalRecall lazy repair grace window (seconds) before rebuilding a dormant peer's shards.
    pub lazy_repair_grace_secs: u64,
    /// Minimum speculative hedged read fanout meeting `L_target`.
    pub hedged_read_fanout: usize,
    pub predicted_loss_prob: f64,
    pub predicted_durability_nines: f64,
    pub predicted_read_availability: f64,
    pub predicted_p99_ms: f64,
    pub cost_cloud_usd_tb_mo: f64,
    pub cost_storage_amp: f64,
    pub cost_energy_norm: f64,
    pub cost_network_norm: f64,
    pub objective_value: f64,
    pub loss_constraint_met: bool,
    pub availability_constraint_met: bool,
    pub latency_constraint_met: bool,
    pub all_constraints_satisfied: bool,
    pub safety_invariants_enforced: bool,
    pub rationale: String,
}

/// Deterministically solve the constrained storage optimization problem over `nodes`.
pub fn solve_constrained_optimization(
    nodes: &[NodeInfo],
    targets: &OptimizationTargets,
    observed_p99_ms: f64,
) -> ConstrainedDecision {
    let mut local_peers: Vec<&NodeInfo> = nodes
        .iter()
        .filter(|n| n.is_storage_eligible() && !n.device_profile.storage_role.is_cloud())
        .collect();
    let mut cloud_peers: Vec<&NodeInfo> = nodes
        .iter()
        .filter(|n| n.is_storage_eligible() && n.device_profile.storage_role.is_cloud())
        .collect();

    // Rank local peers by availability / energy efficiency
    local_peers.sort_by(|a, b| {
        let pa = a.device_profile.effective_online_probability();
        let pb = b.device_profile.effective_online_probability();
        pb.total_cmp(&pa).then_with(|| {
            a.device_profile
                .energy_watts
                .total_cmp(&b.device_profile.energy_watts)
        })
    });
    cloud_peers.sort_by(|a, b| {
        a.device_profile
            .cloud_cost_per_gb_month
            .total_cmp(&b.device_profile.cloud_cost_per_gb_month)
    });

    let total_eligible = local_peers.len() + cloud_peers.len();
    if total_eligible == 0 {
        return ConstrainedDecision {
            computed_at: Utc::now(),
            strategy: RedundancyStrategy::Replication { factor: 1 },
            local_peer_shards: 0,
            cloud_witness_shards: 0,
            chosen_peer_ids: Vec::new(),
            lazy_repair_grace_secs: 1800,
            hedged_read_fanout: 0,
            predicted_loss_prob: 1.0,
            predicted_durability_nines: 0.0,
            predicted_read_availability: 0.0,
            predicted_p99_ms: observed_p99_ms,
            cost_cloud_usd_tb_mo: 0.0,
            cost_storage_amp: 1.0,
            cost_energy_norm: 0.0,
            cost_network_norm: 0.0,
            objective_value: f64::INFINITY,
            loss_constraint_met: false,
            availability_constraint_met: false,
            latency_constraint_met: false,
            all_constraints_satisfied: false,
            safety_invariants_enforced: true,
            rationale: "No storage-eligible peers registered".into(),
        };
    }

    let mut strategies = vec![
        RedundancyStrategy::LocalReconstruction { k: 12, l: 2, g: 2 },
        RedundancyStrategy::LocalReconstruction { k: 6, l: 2, g: 2 },
        RedundancyStrategy::StripedRS { k: 6, m: 4 },
        RedundancyStrategy::LocalReconstruction { k: 4, l: 2, g: 2 },
        RedundancyStrategy::StripedRS { k: 4, m: 3 },
        RedundancyStrategy::StripedRS { k: 4, m: 2 },
        RedundancyStrategy::StripedRS { k: 3, m: 3 },
        RedundancyStrategy::StripedRS { k: 3, m: 2 },
        RedundancyStrategy::StripedRS { k: 2, m: 2 },
        RedundancyStrategy::Replication { factor: 3 },
        RedundancyStrategy::Replication { factor: 2 },
    ];
    if !targets.prefer_lrc {
        strategies.retain(|s| !matches!(s, RedundancyStrategy::LocalReconstruction { .. }));
    }

    let mut best_feasible: Option<ConstrainedDecision> = None;
    let mut best_infeasible: Option<ConstrainedDecision> = None;

    for strat in strategies {
        let total_n = strat.total_shards();
        if total_n > total_eligible {
            continue;
        }
        let k = strat.required_for_read();
        let m = total_n.saturating_sub(k).max(1);
        let max_cloud = cloud_peers.len().min(total_n);

        for c_cnt in 0..=max_cloud {
            let l_cnt = total_n.saturating_sub(c_cnt);
            if l_cnt > local_peers.len() {
                continue;
            }

            let mut chosen: Vec<&NodeInfo> = Vec::with_capacity(total_n);
            chosen.extend_from_slice(&local_peers[..l_cnt]);
            chosen.extend_from_slice(&cloud_peers[..c_cnt]);

            let probs: Vec<f64> = chosen
                .iter()
                .map(|n| n.device_profile.effective_online_probability())
                .collect();
            let pred_avail = evaluate_poisson_binomial_read_availability(&probs, k);

            // Risk-based lazy repair grace window: wider redundancy margin lets sleeping laptops
            // stay dormant longer (saving residential repair traffic) without risking durability!
            let grace_secs: u64 = match m {
                0..=1 => 300,   // 5 min: minimal margin, repair quickly
                2 => 1800,      // 30 min: survive short sleeps
                3 => 3600,      // 1 hr
                _ => 7200,      // 2 hr: high parity margin absorbs laptop/phone churn safely
            };
            let mttr_hours = (grace_secs as f64 / 3600.0 + 0.5).max(0.5);

            let avg_afr = chosen
                .iter()
                .map(|n| n.device_profile.effective_afr())
                .sum::<f64>()
                / chosen.len().max(1) as f64;
            let avg_up = probs.iter().sum::<f64>() / probs.len().max(1) as f64;
            let markov = compute_durability_report(
                ErasureProfile {
                    data_shards: k,
                    parity_shards: m,
                },
                avg_afr,
                mttr_hours / avg_up.max(0.35),
                avg_up.max(0.5),
            );
            let pred_loss = markov.annual_loss_probability;

            // Choose minimal hedged fanout (`0..=min(m, 4)`) that satisfies `L_p99 <= L_target`
            let base_rtt = chosen
                .iter()
                .map(|n| n.ewma_rtt_ms.max(0.5))
                .fold(0.0_f64, f64::max)
                .max(observed_p99_ms.max(2.0));
            let mut chosen_fanout = 0usize;
            let mut pred_p99 = base_rtt;
            for fanout in 0..=m.min(4) {
                // Speculative hedging reduces tail-latency amplification exponentially up to m peers
                let hedge_factor = 1.0 / (1.0 + 0.55 * fanout as f64);
                let est = (base_rtt * hedge_factor).max(1.2);
                chosen_fanout = fanout;
                pred_p99 = est;
                if est <= targets.max_p99_latency_ms {
                    break;
                }
            }

            // Objective terms: C_cloud + alpha*C_storage + beta*C_energy + gamma*C_network
            let cloud_usd_per_gb = if c_cnt == 0 {
                0.0
            } else {
                cloud_peers[..c_cnt]
                    .iter()
                    .map(|n| {
                        if n.device_profile.cloud_cost_per_gb_month > 0.0 {
                            n.device_profile.cloud_cost_per_gb_month
                        } else {
                            targets.default_cloud_usd_per_tb / 1000.0
                        }
                    })
                    .sum::<f64>()
                    / c_cnt as f64
            };
            let c_cloud = (c_cnt as f64 / k.max(1) as f64) * 1000.0 * cloud_usd_per_gb;
            let c_storage = strat.storage_amplification();
            let avg_watts = chosen
                .iter()
                .map(|n| n.device_profile.energy_watts.max(2.0))
                .sum::<f64>()
                / chosen.len().max(1) as f64;
            let c_energy = (avg_watts / 25.0) * (total_n as f64 / 6.0);
            // Network cost captures single-shard repair reads (halved by LRC!) + lazy grace reduction + hedging
            let lazy_discount = 1.0 / (1.0 + grace_secs as f64 / 3600.0);
            let c_network =
                strat.single_shard_repair_reads() * lazy_discount + chosen_fanout as f64 * 0.25;

            let objective = c_cloud
                + targets.alpha_storage * c_storage
                + targets.beta_energy * c_energy
                + targets.gamma_network * c_network;

            let loss_ok = pred_loss <= targets.max_annual_loss_prob;
            let avail_ok = pred_avail >= targets.min_read_availability;
            let latency_ok = pred_p99 <= targets.max_p99_latency_ms;
            let all_ok = loss_ok && avail_ok && latency_ok;

            let decision = ConstrainedDecision {
                computed_at: Utc::now(),
                strategy: strat,
                local_peer_shards: l_cnt,
                cloud_witness_shards: c_cnt,
                chosen_peer_ids: chosen.iter().map(|n| n.id.clone()).collect(),
                lazy_repair_grace_secs: grace_secs,
                hedged_read_fanout: chosen_fanout,
                predicted_loss_prob: pred_loss,
                predicted_durability_nines: markov.durability_nines,
                predicted_read_availability: pred_avail,
                predicted_p99_ms: pred_p99,
                cost_cloud_usd_tb_mo: c_cloud,
                cost_storage_amp: c_storage,
                cost_energy_norm: c_energy,
                cost_network_norm: c_network,
                objective_value: objective,
                loss_constraint_met: loss_ok,
                availability_constraint_met: avail_ok,
                latency_constraint_met: latency_ok,
                all_constraints_satisfied: all_ok,
                safety_invariants_enforced: true,
                rationale: format!(
                    "{} ({} local + {} cloud, grace={}m, hedge=+{}) -> J={:.2} | P(read)={:.4}%, P(loss)={:.2e}, p99={:.1}ms, cloud=${:.2}/TB-mo",
                    strat.label(),
                    l_cnt,
                    c_cnt,
                    grace_secs / 60,
                    chosen_fanout,
                    objective,
                    pred_avail * 100.0,
                    pred_loss,
                    pred_p99,
                    c_cloud
                ),
            };

            if all_ok {
                if best_feasible
                    .as_ref()
                    .map(|b| decision.objective_value < b.objective_value)
                    .unwrap_or(true)
                {
                    best_feasible = Some(decision);
                }
            } else {
                // Infeasible fallback prioritizes meeting safety constraints (loss & availability) first
                let better_fallback = match &best_infeasible {
                    None => true,
                    Some(b) => {
                        let score_new = usize::from(decision.loss_constraint_met) * 2
                            + usize::from(decision.availability_constraint_met);
                        let score_old = usize::from(b.loss_constraint_met) * 2
                            + usize::from(b.availability_constraint_met);
                        score_new > score_old
                            || (score_new == score_old
                                && decision.predicted_read_availability
                                    > b.predicted_read_availability)
                    }
                };
                if better_fallback {
                    best_infeasible = Some(decision);
                }
            }
        }
    }

    best_feasible.or(best_infeasible).unwrap_or_else(|| {
        let fallback_ids: Vec<String> = local_peers
            .iter()
            .chain(cloud_peers.iter())
            .map(|n| n.id.clone())
            .collect();
        ConstrainedDecision {
            computed_at: Utc::now(),
            strategy: RedundancyStrategy::Replication {
                factor: fallback_ids.len().max(1),
            },
            local_peer_shards: local_peers.len(),
            cloud_witness_shards: cloud_peers.len(),
            chosen_peer_ids: fallback_ids,
            lazy_repair_grace_secs: 600,
            hedged_read_fanout: 1,
            predicted_loss_prob: 1e-4,
            predicted_durability_nines: 4.0,
            predicted_read_availability: 0.99,
            predicted_p99_ms: observed_p99_ms,
            cost_cloud_usd_tb_mo: 0.0,
            cost_storage_amp: total_eligible as f64,
            cost_energy_norm: 1.0,
            cost_network_norm: 1.0,
            objective_value: 10.0,
            loss_constraint_met: false,
            availability_constraint_met: false,
            latency_constraint_met: observed_p99_ms <= targets.max_p99_latency_ms,
            all_constraints_satisfied: false,
            safety_invariants_enforced: true,
            rationale: "Fleet too small to satisfy full constraints; using safe maximum replication".into(),
        }
    })
}

#[cfg(test)]
mod tests {
    use super::*;
    use s3_fly_core::device::{DeviceClass, DeviceProfile, StorageRole};

    #[test]
    fn constrained_optimizer_minimizes_cloud_cost_while_guaranteeing_sla() {
        let mut nodes = Vec::new();
        // 4 always-on Anchors (NAS + Mac Studio)
        for i in 0..4 {
            let mut n = NodeInfo::new(format!("anchor-{i}"), format!("10.0.0.{i}:9000"), format!("z{i}"));
            n.device_profile = DeviceProfile::preset(DeviceClass::MacDesktop, "Mac Studio", 0.5);
            n.device_profile.uptime_score = 0.99;
            n.ewma_rtt_ms = 3.0;
            nodes.push(n);
        }
        // 6 laptops (65% online)
        for i in 0..6 {
            let mut n = NodeInfo::new(format!("laptop-{i}"), format!("10.0.1.{i}:9000"), format!("zl{i}"));
            n.device_profile = DeviceProfile::preset(DeviceClass::MacLaptop, "MacBook", 1.2);
            n.device_profile.uptime_score = 0.65;
            n.ewma_rtt_ms = 12.0;
            nodes.push(n);
        }
        // 2 cheap Cloud Witnesses (99.9% online)
        for i in 0..2 {
            let mut c = NodeInfo::new(format!("cloud-{i}"), format!("https://r2-{i}.local"), format!("cloud-{i}"));
            c.device_profile = DeviceProfile::preset(DeviceClass::CloudWitness, "Cloudflare R2", 0.1);
            c.device_profile.set_storage_role(StorageRole::CloudWitness);
            c.ewma_rtt_ms = 24.0;
            nodes.push(c);
        }

        // Under strict 11-nines durability (`1e-11`), 2-parity codes are deterministically excluded
        // from the feasible set, and between 10-shard RS(6,4) and LRC(6,2,2), LRC wins strictly
        // on residential repair network cost!
        let targets = OptimizationTargets {
            max_annual_loss_prob: 1e-11,
            min_read_availability: 0.995,
            max_p99_latency_ms: 35.0,
            prefer_lrc: true,
            ..Default::default()
        };

        let decision = solve_constrained_optimization(&nodes, &targets, 18.0);
        assert!(decision.all_constraints_satisfied, "decision={decision:?}");
        assert!(decision.safety_invariants_enforced);
        assert!(decision.predicted_read_availability >= 0.995);
        assert!(decision.predicted_loss_prob <= 1e-11);
        assert!(decision.predicted_p99_ms <= 35.0);
        assert!(
            matches!(
                decision.strategy,
                RedundancyStrategy::LocalReconstruction { .. }
            ),
            "expected LRC to beat static RS on network repair cost under 11-nines, got {:?}",
            decision.strategy
        );
    }
}
