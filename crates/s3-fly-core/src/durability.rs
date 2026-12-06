use crate::types::{ErasureProfile, NodeInfo};
use serde::{Deserialize, Serialize};
use std::collections::HashSet;

/// Real-time mathematical SLA report for a given erasure profile & cluster conditions,
/// reporting BOTH theoretical IID Markov durability and realistic correlated-failure durability.
#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct DurabilityReport {
    pub profile: ErasureProfile,
    pub annual_node_failure_rate: f64,
    pub mttr_hours: f64,
    pub single_node_availability: f64,
    pub mttdl_years: f64,
    pub annual_loss_probability: f64,
    pub durability_percent: f64,
    /// Theoretical IID Markov nines of durability: `-log10(annual_loss_probability)`.
    pub durability_nines: f64,
    /// Realistic durability nines accounting for correlated outages, failure-domain diversity, and sleep churn.
    #[serde(default)]
    pub effective_durability_nines: f64,
    /// Count of distinct physical/zone failure domains among storage-eligible hosts.
    #[serde(default)]
    pub distinct_failure_domains: usize,
    /// Count of storage-eligible hosts (excludes ClientOnly phones and full-quota peers).
    #[serde(default)]
    pub storage_eligible_nodes: usize,
    /// Correlated-failure coupling factor (`1.0` = ideal independent zones, `< 1.0` = shared failure risk).
    #[serde(default)]
    pub correlated_risk_factor: f64,
    /// Honest operational warning when correlated outages or sleeping laptops threaten quorum.
    #[serde(default)]
    pub quorum_warning: Option<String>,
    pub availability_percent: f64,
    /// Number of nines of read availability: `-log10(1 - availability)`.
    pub availability_nines: f64,
    pub storage_overhead_ratio: f64,
    pub max_simultaneous_losses: usize,
    pub meets_eleven_nines: bool,
    pub meets_four_nines_availability: bool,
}

/// Computes continuous-time Markov birth-death durability (MTTDL) and binomial quorum availability
/// for Reed-Solomon `RS(k, m)` across independent failure domains.
///
/// - `annual_failure_rate`: per-host/disk annual failure rate (e.g. `0.02` = 2%/year)
/// - `mttr_hours`: mean time to self-repair a missing shard in hours (e.g. `1.0` hr)
/// - `single_node_availability`: probability an individual host is online (e.g. `0.99`)
pub fn compute_durability_report(
    profile: ErasureProfile,
    annual_failure_rate: f64,
    mttr_hours: f64,
    single_node_availability: f64,
) -> DurabilityReport {
    let n = profile.total_shards();
    let m = profile.parity_shards;
    let hours_per_year = 8760.0_f64;

    let afr = annual_failure_rate.clamp(1e-6, 0.99);
    let mttr = mttr_hours.clamp(0.01, 720.0);
    let node_avail = single_node_availability.clamp(0.5, 0.999999);

    // Failure rate per shard per hour, repair rate per hour
    let lambda = afr / hours_per_year;
    let mu = 1.0 / mttr;

    // Continuous-time Markov chain approximation for MTTDL (in hours):
    // MTTDL_hours = mu^m / (lambda^(m+1) * product_{i=0..=m} (n - i))
    let mut falling_factorial = 1.0_f64;
    for i in 0..=m {
        falling_factorial *= (n.saturating_sub(i)).max(1) as f64;
    }

    // Compute in log10 space to prevent f64 overflow/underflow at 15+ nines!
    let log10_mttdl_hours = (m as f64) * mu.log10()
        - ((m + 1) as f64) * lambda.log10()
        - falling_factorial.log10();

    let log10_mttdl_years = log10_mttdl_hours - hours_per_year.log10();
    let mttdl_years = 10.0_f64.powf(log10_mttdl_years.min(300.0));

    // P(loss in 1 year) = 1 - exp(-1 / MTTDL_years) ~= 1 / MTTDL_years for large MTTDL
    let annual_loss_probability = if log10_mttdl_years > 6.0 {
        10.0_f64.powf(-log10_mttdl_years)
    } else {
        1.0 - (-1.0 / mttdl_years).exp()
    }
    .clamp(1e-30, 1.0);

    let durability_nines = -annual_loss_probability.log10();
    let durability_percent = (1.0 - annual_loss_probability) * 100.0;

    // Binomial unavailability: P(more than m hosts unavailable simultaneously)
    let q = 1.0 - node_avail;
    let mut unavail_prob = 0.0_f64;
    for failed in (m + 1)..=n {
        unavail_prob += binomial(n, failed) * q.powi(failed as i32) * node_avail.powi((n - failed) as i32);
    }
    let unavail_prob = unavail_prob.clamp(1e-30, 1.0);
    let availability_nines = -unavail_prob.log10();
    let availability_percent = (1.0 - unavail_prob) * 100.0;

    DurabilityReport {
        profile,
        annual_node_failure_rate: afr,
        mttr_hours: mttr,
        single_node_availability: node_avail,
        mttdl_years,
        annual_loss_probability,
        durability_percent,
        durability_nines,
        effective_durability_nines: durability_nines,
        distinct_failure_domains: n,
        storage_eligible_nodes: n,
        correlated_risk_factor: 1.0,
        quorum_warning: None,
        availability_percent,
        availability_nines,
        storage_overhead_ratio: profile.overhead_ratio(),
        max_simultaneous_losses: m,
        meets_eleven_nines: durability_nines >= 11.0,
        meets_four_nines_availability: availability_nines >= 4.0,
    }
}

/// Compute an honest real-world durability report from live fleet topology, accounting for:
/// 1. Storage-eligible hosts only (excluding ClientOnly sleeping phones and quota-exhausted nodes)
/// 2. Correlated failure domains (shared Wi-Fi/house/rack zones collapse effective parity)
/// 3. Actual device sleep/uptime duty cycles and hardware bathtub-curve wear-out AFR.
pub fn compute_realistic_durability_report(
    profile: ErasureProfile,
    nodes: &[NodeInfo],
    mttr_hours: f64,
) -> DurabilityReport {
    let eligible: Vec<&NodeInfo> = nodes.iter().filter(|n| n.is_storage_eligible()).collect();
    let eligible_count = eligible.len();
    let distinct_zones: HashSet<&str> = eligible.iter().map(|n| n.zone.as_str()).collect();
    let distinct_domains = distinct_zones.len();

    let (avg_afr, avg_uptime) = if eligible.is_empty() {
        (0.05, 0.5)
    } else {
        let afr = eligible
            .iter()
            .map(|n| n.device_profile.effective_afr())
            .sum::<f64>()
            / eligible.len() as f64;
        let up = eligible
            .iter()
            .map(|n| n.device_profile.uptime_score.clamp(0.25, 0.9999))
            .sum::<f64>()
            / eligible.len() as f64;
        (afr, up)
    };

    // Realistic repair time slows down when nodes sleep part of the day
    let effective_mttr = (mttr_hours / avg_uptime.max(0.35)).clamp(0.25, 720.0);
    let mut base = compute_durability_report(profile, avg_afr, effective_mttr, avg_uptime);

    // Exact Poisson-Binomial heterogeneous availability across the top `n = k + m` storage-eligible
    // hosts (accounts accurately for mixing always-on Macs/NAS/Witnesses with sleeping laptops!).
    let total_needed = profile.total_shards().max(1);
    if eligible_count >= profile.data_shards {
        let mut sorted_up: Vec<f64> = eligible
            .iter()
            .map(|n| n.device_profile.uptime_score.clamp(0.25, 0.9999))
            .collect();
        sorted_up.sort_by(|a, b| b.total_cmp(a));
        let active_n = sorted_up.len().min(total_needed);
        let fleet_slice = &sorted_up[..active_n];
        // DP: dp[f] = probability that exactly `f` of the `active_n` hosts are offline simultaneously
        let mut dp = vec![0.0_f64; active_n + 1];
        dp[0] = 1.0;
        for &up in fleet_slice {
            let down = 1.0 - up;
            for f in (1..=active_n).rev() {
                dp[f] = dp[f] * up + dp[f - 1] * down;
            }
            dp[0] *= up;
        }
        // Unavailability occurs when fewer than `k` hosts are online (i.e. `offline > active_n - k`)
        let max_tolerable_down = active_n.saturating_sub(profile.data_shards);
        let unavail_prob: f64 = dp
            .iter()
            .skip(max_tolerable_down + 1)
            .sum::<f64>()
            .clamp(1e-30, 1.0);
        base.availability_nines = -unavail_prob.log10();
        base.availability_percent = (1.0 - unavail_prob) * 100.0;
        base.meets_four_nines_availability = base.availability_nines >= 4.0;
    }

    let domain_coverage = (distinct_domains as f64 / total_needed as f64).clamp(0.15, 1.0);
    // Even across distinct zones, shared software bugs / correlated regional events cap real-world nines
    // proportional to real independent failure domains (Tahoe-LAFS correlated-failure adjustment).
    let correlated_loss_floor = if distinct_domains <= 1 {
        1e-2 // Single site/machine: fire/theft/power failure dominates (~2 nines max!)
    } else if distinct_domains == 2 {
        1e-4 // Two sites: ~4 nines realistic ceiling
    } else if distinct_domains < profile.data_shards {
        1e-5
    } else {
        10.0_f64.powf(-(base.durability_nines * (0.65 + 0.35 * domain_coverage)).min(12.5))
    };

    let realistic_loss = base.annual_loss_probability.max(correlated_loss_floor);
    let effective_nines = (-realistic_loss.log10()).min(base.durability_nines);

    let warning = if eligible_count < profile.data_shards {
        Some(format!(
            "Only {eligible_count} storage-eligible host(s) online (need {} for {} quorum) — add a Mac, NAS, or Cloud Witness",
            profile.data_shards,
            profile.label()
        ))
    } else if distinct_domains <= 1 {
        Some(
            "All shards share 1 failure domain — correlated site/disk loss caps real durability near ~2 nines; add an offsite peer or Cloud Witness".into(),
        )
    } else if distinct_domains < total_needed {
        Some(format!(
            "Only {distinct_domains}/{total_needed} distinct failure domains — co-located hosts share correlated outage risk"
        ))
    } else if avg_uptime < 0.85 {
        Some(format!(
            "Fleet average uptime is {:.0}% (sleeping laptops) — add an always-on NAS or Cloud Witness for 24/7 read quorum",
            avg_uptime * 100.0
        ))
    } else {
        None
    };

    let real_max_losses = if eligible_count <= 1 || profile.parity_shards == 0 {
        0
    } else if eligible_count >= total_needed {
        profile.parity_shards.min(eligible_count - 1)
    } else {
        // When shards wrap onto fewer physical hosts, losing 1 host loses ceil(total/eligible) shards
        let shards_per_host = total_needed.div_ceil(eligible_count);
        (profile.parity_shards / shards_per_host).min(eligible_count - 1)
    };

    base.effective_durability_nines = effective_nines;
    base.max_simultaneous_losses = real_max_losses;
    base.meets_eleven_nines = base.durability_nines >= 11.0 && eligible_count >= total_needed;
    base.distinct_failure_domains = distinct_domains;
    base.storage_eligible_nodes = eligible_count;
    base.correlated_risk_factor = domain_coverage;
    base.quorum_warning = warning;
    base
}

/// Recommends the lowest-overhead `ErasureProfile` that fits within `cluster_nodes`
/// while meeting `target_durability_nines` (default 11.0) and `target_availability_nines` (default 4.0).
pub fn recommend_profile(
    cluster_nodes: usize,
    target_durability_nines: f64,
    target_availability_nines: f64,
    annual_failure_rate: f64,
    mttr_hours: f64,
    single_node_availability: f64,
) -> ErasureProfile {
    if cluster_nodes <= 1 {
        return ErasureProfile {
            data_shards: 1,
            parity_shards: 0,
        };
    }
    if cluster_nodes == 2 {
        return ErasureProfile {
            data_shards: 1,
            parity_shards: 1,
        };
    }
    if cluster_nodes == 3 {
        return ErasureProfile {
            data_shards: 2,
            parity_shards: 1,
        };
    }
    let candidates = [
        ErasureProfile { data_shards: 10, parity_shards: 4 },
        ErasureProfile { data_shards: 8, parity_shards: 4 },
        ErasureProfile { data_shards: 6, parity_shards: 4 },
        ErasureProfile { data_shards: 6, parity_shards: 3 },
        ErasureProfile { data_shards: 4, parity_shards: 3 },
        ErasureProfile { data_shards: 4, parity_shards: 2 },
        ErasureProfile { data_shards: 3, parity_shards: 2 },
        ErasureProfile { data_shards: 2, parity_shards: 2 },
        ErasureProfile { data_shards: 2, parity_shards: 1 },
        ErasureProfile { data_shards: 1, parity_shards: 1 },
    ];

    let mut best: Option<(ErasureProfile, f64)> = None;
    for profile in candidates {
        if profile.total_shards() > cluster_nodes.max(2) {
            continue;
        }
        let report = compute_durability_report(
            profile,
            annual_failure_rate,
            mttr_hours,
            single_node_availability,
        );
        if report.durability_nines >= target_durability_nines
            && report.availability_nines >= target_availability_nines
        {
            match best {
                None => best = Some((profile, profile.overhead_ratio())),
                Some((_, ratio)) if profile.overhead_ratio() < ratio => {
                    best = Some((profile, profile.overhead_ratio()));
                }
                _ => {}
            }
        }
    }

    best.map(|(p, _)| p).unwrap_or_else(|| {
        if cluster_nodes >= 10 {
            ErasureProfile::eleven_nines()
        } else if cluster_nodes >= 6 {
            ErasureProfile::compact()
        } else {
            ErasureProfile {
                data_shards: 2,
                parity_shards: 1,
            }
        }
    })
}

fn binomial(n: usize, k: usize) -> f64 {
    if k > n {
        return 0.0;
    }
    let k = k.min(n - k);
    let mut res = 1.0_f64;
    for i in 0..k {
        res *= (n - i) as f64;
        res /= (i + 1) as f64;
    }
    res
}

// =============================================================================
// AVAILABILITY-AWARE ERASURE CODING & HETEROGENEOUS SIMULATOR (S3-HIVE V3)
// =============================================================================

/// Exact Poisson-Binomial dynamic programming: computes the probability that AT LEAST `k`
/// peers are simultaneously online given each peer's heterogeneous online probability `p_i`.
///
/// Crucially, this models **instantaneous read availability** (temporary sleep/churn), which
/// is completely distinct from **permanent data loss** (annual hardware destruction)!
pub fn evaluate_poisson_binomial_read_availability(online_probs: &[f64], k: usize) -> f64 {
    let n = online_probs.len();
    if k == 0 {
        return 1.0;
    }
    if n < k {
        return 0.0;
    }
    // dp[online] = probability that exactly `online` peers are reachable right now
    let mut dp = vec![0.0_f64; n + 1];
    dp[0] = 1.0;
    for &raw_p in online_probs {
        let p = raw_p.clamp(0.0, 1.0);
        let q = 1.0 - p;
        for c in (1..=n).rev() {
            dp[c] = dp[c] * q + dp[c - 1] * p;
        }
        dp[0] *= q;
    }
    dp.iter().skip(k).sum::<f64>().clamp(0.0, 1.0)
}

/// Optional heterogeneous peer descriptor passed into the interactive availability simulator.
#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct SimulatedPeerInput {
    pub name: String,
    pub free_gb: f64,
    pub online_probability: f64,
    #[serde(default)]
    pub is_cloud: bool,
    #[serde(default)]
    pub annual_failure_rate: Option<f64>,
}

/// Input to the interactive erasure-coding & availability simulator (used by both Web UI & GPUI).
#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct ErasureSimulationRequest {
    pub total_peers: usize,
    pub data_shards_k: usize,
    /// Homogeneous individual peer availability in `[0.05, 0.9999]` (used when `heterogeneous_peers` is empty).
    pub peer_availability: f64,
    /// Optional heterogeneous peer list (e.g. Gaming PC 95%, MacBook 65%, iPhone 40%, NAS 99%, Cloud 99.9%).
    #[serde(default)]
    pub heterogeneous_peers: Vec<SimulatedPeerInput>,
    #[serde(default)]
    pub local_groups: usize,
    #[serde(default)]
    pub mttr_hours: Option<f64>,
}

/// Full output returned by `simulate_erasure_availability`.
#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct ErasureSimulationResponse {
    pub total_shards: usize,
    pub data_shards_k: usize,
    pub parity_shards_m: usize,
    pub local_parity_shards: usize,
    pub global_parity_shards: usize,
    pub profile_label: String,
    pub lrc_profile_label: Option<String>,
    /// Exact probability of rebuilding an object right now (`P(online >= k)`).
    pub read_availability_percent: f64,
    pub read_availability_nines: f64,
    /// Distinct permanent annual data-loss probability (hardware destruction during repair window).
    pub permanent_annual_loss_prob: f64,
    pub permanent_durability_nines: f64,
    /// Physical storage required per 100 GB of logical user data.
    pub physical_storage_per_100gb: f64,
    pub storage_overhead_ratio: f64,
    pub failures_tolerated: usize,
    /// Single-shard repair traffic (GB read to reconstruct one 1 GB missing data shard).
    pub rs_repair_gb_per_1gb: f64,
    pub lrc_repair_gb_per_1gb: f64,
    pub repair_bandwidth_savings_percent: f64,
    pub is_heterogeneous: bool,
}

/// Run exact availability + permanent durability + repair-bandwidth simulation for UI/optimizer.
pub fn simulate_erasure_availability(req: &ErasureSimulationRequest) -> ErasureSimulationResponse {
    let is_het = !req.heterogeneous_peers.is_empty();
    let probs: Vec<f64> = if is_het {
        let mut p: Vec<f64> = req
            .heterogeneous_peers
            .iter()
            .map(|h| h.online_probability.clamp(0.05, 0.9999))
            .collect();
        p.sort_by(|a, b| b.total_cmp(a));
        if req.total_peers > 0 && req.total_peers < p.len() {
            p.truncate(req.total_peers);
        }
        p
    } else {
        let n = req.total_peers.clamp(2, 32);
        vec![req.peer_availability.clamp(0.05, 0.9999); n]
    };

    let n = probs.len().max(2);
    let k = req.data_shards_k.clamp(1, n - 1);
    let m = n - k;

    let read_avail = evaluate_poisson_binomial_read_availability(&probs, k);
    let unavail = (1.0 - read_avail).clamp(1e-30, 1.0);
    let avail_nines = -unavail.log10();

    let avg_afr = if is_het {
        let sum: f64 = req
            .heterogeneous_peers
            .iter()
            .map(|h| h.annual_failure_rate.unwrap_or(if h.is_cloud { 0.005 } else { 0.02 }))
            .sum();
        sum / req.heterogeneous_peers.len().max(1) as f64
    } else {
        0.02
    };
    let mttr = req.mttr_hours.unwrap_or(2.0).clamp(0.1, 720.0);
    let avg_online = probs.iter().sum::<f64>() / n as f64;
    let markov = compute_durability_report(
        ErasureProfile {
            data_shards: k,
            parity_shards: m,
        },
        avg_afr,
        mttr / avg_online.max(0.35),
        avg_online.max(0.5),
    );

    let overhead = n as f64 / k as f64;
    let phys_100 = overhead * 100.0;

    let local_groups = if req.local_groups >= 2 && req.local_groups <= k && m > req.local_groups {
        req.local_groups
    } else if k >= 4 && m >= 3 {
        2
    } else {
        0
    };
    let global_parity = m.saturating_sub(local_groups);
    let lrc_label = if local_groups >= 2 && global_parity >= 1 {
        Some(format!("LRC({k},{local_groups},{global_parity})"))
    } else {
        None
    };

    let rs_repair_gb = k as f64;
    let lrc_repair_gb = if local_groups >= 2 {
        k as f64 / local_groups as f64
    } else {
        rs_repair_gb
    };
    let savings = if rs_repair_gb > 0.0 {
        ((rs_repair_gb - lrc_repair_gb) / rs_repair_gb) * 100.0
    } else {
        0.0
    };

    ErasureSimulationResponse {
        total_shards: n,
        data_shards_k: k,
        parity_shards_m: m,
        local_parity_shards: local_groups,
        global_parity_shards: global_parity,
        profile_label: format!("RS({k},{m})"),
        lrc_profile_label: lrc_label,
        read_availability_percent: read_avail * 100.0,
        read_availability_nines: avail_nines,
        permanent_annual_loss_prob: markov.annual_loss_probability,
        permanent_durability_nines: markov.durability_nines,
        physical_storage_per_100gb: phys_100,
        storage_overhead_ratio: overhead,
        failures_tolerated: m,
        rs_repair_gb_per_1gb: rs_repair_gb,
        lrc_repair_gb_per_1gb: lrc_repair_gb,
        repair_bandwidth_savings_percent: savings,
        is_heterogeneous: is_het,
    }
}

/// Output of availability-aware erasure selection + minimum-cost cloud witness sizing.
#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct AvailabilityPlacementPlan {
    pub strategy: crate::redundancy::RedundancyStrategy,
    pub chosen_peer_ids: Vec<String>,
    pub cloud_witness_shards: usize,
    pub local_peer_shards: usize,
    pub estimated_read_availability: f64,
    pub estimated_permanent_loss_prob: f64,
    pub storage_overhead_ratio: f64,
    pub estimated_cloud_cost_per_tb_month: f64,
    pub meets_targets: bool,
    pub rationale: String,
}

/// Directly drives erasure-coding configuration, shard count, and minimum-cost cloud witness
/// allocation from the fleet's actual heterogeneous online probabilities!
pub fn plan_availability_aware_storage(
    nodes: &[NodeInfo],
    target_read_availability: f64,
    max_annual_loss_eps: f64,
    prefer_lrc: bool,
    mttr_hours: f64,
) -> AvailabilityPlacementPlan {
    use crate::redundancy::RedundancyStrategy;

    let mut local_peers: Vec<&NodeInfo> = nodes
        .iter()
        .filter(|n| n.is_storage_eligible() && !n.device_profile.storage_role.is_cloud())
        .collect();
    let mut cloud_peers: Vec<&NodeInfo> = nodes
        .iter()
        .filter(|n| n.is_storage_eligible() && n.device_profile.storage_role.is_cloud())
        .collect();

    local_peers.sort_by(|a, b| {
        b.device_profile
            .effective_online_probability()
            .total_cmp(&a.device_profile.effective_online_probability())
    });
    cloud_peers.sort_by(|a, b| {
        a.device_profile
            .cloud_cost_per_gb_month
            .total_cmp(&b.device_profile.cloud_cost_per_gb_month)
    });

    let total_avail = local_peers.len() + cloud_peers.len();
    if total_avail == 0 {
        return AvailabilityPlacementPlan {
            strategy: RedundancyStrategy::Replication { factor: 1 },
            chosen_peer_ids: Vec::new(),
            cloud_witness_shards: 0,
            local_peer_shards: 0,
            estimated_read_availability: 0.0,
            estimated_permanent_loss_prob: 1.0,
            storage_overhead_ratio: 1.0,
            estimated_cloud_cost_per_tb_month: 0.0,
            meets_targets: false,
            rationale: "No storage-eligible peers available".into(),
        };
    }

    // Candidate strategies ordered to evaluate both low-cost local options and high-durability shapes
    let mut candidates: Vec<RedundancyStrategy> = vec![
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
    if !prefer_lrc {
        candidates.retain(|c| !matches!(c, RedundancyStrategy::LocalReconstruction { .. }));
    }

    let mut best_feasible: Option<(f64, AvailabilityPlacementPlan)> = None;
    let mut best_fallback: Option<(f64, AvailabilityPlacementPlan)> = None;

    for strat in candidates {
        let total_n = strat.total_shards();
        if total_n > total_avail {
            continue;
        }
        let k = strat.required_for_read();
        let m = total_n.saturating_sub(k);

        // Sweep cloud witness shard count from 0 up to available cloud peers to find the
        // *minimum-cost* cloud allocation that satisfies both read availability & loss targets!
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
            let read_avail = evaluate_poisson_binomial_read_availability(&probs, k);

            let avg_afr = chosen
                .iter()
                .map(|n| n.device_profile.effective_afr())
                .sum::<f64>()
                / chosen.len().max(1) as f64;
            let avg_up = probs.iter().sum::<f64>() / probs.len().max(1) as f64;
            let markov = compute_durability_report(
                ErasureProfile {
                    data_shards: k,
                    parity_shards: m.max(1),
                },
                avg_afr,
                mttr_hours / avg_up.max(0.35),
                avg_up.max(0.5),
            );
            let loss_prob = markov.annual_loss_probability;

            // Cloud cost for 1 TB of logical data: (c_cnt / k) * 1000 GB * avg_cloud_price
            let cloud_price_gb = if c_cnt == 0 {
                0.0
            } else {
                cloud_peers[..c_cnt]
                    .iter()
                    .map(|n| n.device_profile.cloud_cost_per_gb_month.max(0.005))
                    .sum::<f64>()
                    / c_cnt as f64
            };
            let cloud_cost_tb = (c_cnt as f64 / k.max(1) as f64) * 1000.0 * cloud_price_gb;
            let overhead = strat.storage_amplification();
            let repair_penalty = strat.single_shard_repair_reads() * 0.15;
            // Composite cost favors zero/minimal cloud spend, low amplification, and LRC local repair
            let objective_cost = cloud_cost_tb * 2.5 + overhead * 3.0 + repair_penalty;

            let meets = read_avail >= target_read_availability && loss_prob <= max_annual_loss_eps;
            let plan = AvailabilityPlacementPlan {
                strategy: strat,
                chosen_peer_ids: chosen.iter().map(|n| n.id.clone()).collect(),
                cloud_witness_shards: c_cnt,
                local_peer_shards: l_cnt,
                estimated_read_availability: read_avail,
                estimated_permanent_loss_prob: loss_prob,
                storage_overhead_ratio: overhead,
                estimated_cloud_cost_per_tb_month: cloud_cost_tb,
                meets_targets: meets,
                rationale: format!(
                    "{} across {} local + {} cloud witness peers -> {:.4}% read avail, {:.2e} annual loss, ${:.2}/TB-mo cloud",
                    strat.label(),
                    l_cnt,
                    c_cnt,
                    read_avail * 100.0,
                    loss_prob,
                    cloud_cost_tb
                ),
            };

            if meets {
                if best_feasible.as_ref().map(|(c, _)| objective_cost < *c).unwrap_or(true) {
                    best_feasible = Some((objective_cost, plan));
                }
                break; // First cloud count that hits targets is minimum cloud cost for this strategy
            } else {
                // Fallback ranks by highest availability achieved
                if best_fallback
                    .as_ref()
                    .map(|(a, _)| read_avail > *a)
                    .unwrap_or(true)
                {
                    best_fallback = Some((read_avail, plan));
                }
            }
        }
    }

    best_feasible
        .or(best_fallback)
        .map(|(_, p)| p)
        .unwrap_or_else(|| {
            let chosen: Vec<String> = local_peers
                .iter()
                .chain(cloud_peers.iter())
                .map(|n| n.id.clone())
                .collect();
            AvailabilityPlacementPlan {
                strategy: RedundancyStrategy::Replication {
                    factor: chosen.len().max(1),
                },
                local_peer_shards: local_peers.len(),
                cloud_witness_shards: cloud_peers.len(),
                chosen_peer_ids: chosen,
                estimated_read_availability: 0.99,
                estimated_permanent_loss_prob: 1e-4,
                storage_overhead_ratio: total_avail as f64,
                estimated_cloud_cost_per_tb_month: 0.0,
                meets_targets: false,
                rationale: "Compact fleet fallback".into(),
            }
        })
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn simulator_matches_exact_rs_3_3_80pct_and_heterogeneous_fleet() {
        // Exact verification of 6 peers, k=3, 80% availability -> RS(3,3):
        // P(>=3 online of 6 at 0.8) = 1 - (0.2^6 + 6*0.8*0.2^5 + 15*0.8^2*0.2^4) = 0.98304 = 98.3040%!
        let sim = simulate_erasure_availability(&ErasureSimulationRequest {
            total_peers: 6,
            data_shards_k: 3,
            peer_availability: 0.80,
            heterogeneous_peers: Vec::new(),
            local_groups: 0,
            mttr_hours: Some(2.0),
        });
        assert_eq!(sim.profile_label, "RS(3,3)");
        assert!((sim.read_availability_percent - 98.3040).abs() < 1e-3);
        assert!((sim.physical_storage_per_100gb - 200.0).abs() < 1e-6);
        assert_eq!(sim.failures_tolerated, 3);

        // Heterogeneous fleet from review: Gaming PC 95%, MacBook 65%, iPhone 40%, Android 50%, NAS 99%, Cloud 99.9%
        let het = simulate_erasure_availability(&ErasureSimulationRequest {
            total_peers: 6,
            data_shards_k: 3,
            peer_availability: 0.80,
            heterogeneous_peers: vec![
                SimulatedPeerInput { name: "Gaming PC".into(), free_gb: 2000.0, online_probability: 0.95, is_cloud: false, annual_failure_rate: None },
                SimulatedPeerInput { name: "MacBook".into(), free_gb: 500.0, online_probability: 0.65, is_cloud: false, annual_failure_rate: None },
                SimulatedPeerInput { name: "iPhone".into(), free_gb: 100.0, online_probability: 0.40, is_cloud: false, annual_failure_rate: None },
                SimulatedPeerInput { name: "Android".into(), free_gb: 100.0, online_probability: 0.50, is_cloud: false, annual_failure_rate: None },
                SimulatedPeerInput { name: "NAS".into(), free_gb: 4000.0, online_probability: 0.99, is_cloud: false, annual_failure_rate: None },
                SimulatedPeerInput { name: "Cloud Witness".into(), free_gb: 200.0, online_probability: 0.999, is_cloud: true, annual_failure_rate: Some(0.005) },
            ],
            local_groups: 0,
            mttr_hours: Some(2.0),
        });
        assert!(het.is_heterogeneous);
        assert!(het.read_availability_percent > 99.2, "high-uptime NAS + Cloud + PC anchor quorum");
    }

    #[test]
    fn availability_planner_picks_minimum_cloud_witness_shards() {
        use crate::device::{DeviceClass, DeviceProfile, StorageRole};
        let mut nodes = Vec::new();
        for i in 0..8 {
            let mut n = NodeInfo::new(format!("laptop-{i}"), format!("10.0.0.{i}:9000"), format!("z-{}", i % 4));
            n.device_profile = DeviceProfile::preset(DeviceClass::MacLaptop, "MacBook", 1.0);
            n.device_profile.uptime_score = 0.68;
            nodes.push(n);
        }
        for i in 0..3 {
            let mut c = NodeInfo::new(format!("cloud-{i}"), format!("https://s3-{i}.example"), format!("cloud-{i}"));
            c.device_profile = DeviceProfile::preset(DeviceClass::CloudWitness, "R2 Witness", 0.1);
            c.device_profile.set_storage_role(StorageRole::CloudWitness);
            nodes.push(c);
        }
        let plan = plan_availability_aware_storage(&nodes, 0.995, 1e-4, true, 2.0);
        assert!(plan.meets_targets);
        assert!(plan.estimated_read_availability >= 0.995);
        assert!(plan.cloud_witness_shards <= 3);
    }

    #[test]
    fn rs_6_4_exceeds_eleven_nines_and_four_nines_availability() {
        let report = compute_durability_report(ErasureProfile::eleven_nines(), 0.02, 1.0, 0.99);
        assert!(
            report.durability_nines >= 11.0,
            "expected >= 11 nines, got {:.2}",
            report.durability_nines
        );
        assert!(
            report.availability_nines >= 4.0,
            "expected >= 4 nines availability, got {:.2}",
            report.availability_nines
        );
        assert!(report.meets_eleven_nines);
        assert!(report.meets_four_nines_availability);
    }

    #[test]
    fn recommends_valid_eleven_nines_profile_for_ten_nodes() {
        let profile = recommend_profile(10, 11.0, 4.0, 0.02, 1.0, 0.99);
        assert!(profile.total_shards() <= 10);
        let report = compute_durability_report(profile, 0.02, 1.0, 0.99);
        assert!(report.meets_eleven_nines);
        assert!(report.meets_four_nines_availability);
    }

    #[test]
    fn realistic_durability_penalizes_single_failure_domain_and_warns_honestly() {
        use crate::device::{DeviceClass, DeviceProfile};

        let profile = ErasureProfile {
            data_shards: 3,
            parity_shards: 2,
        };
        // 5 nodes ALL in the same house/zone => single correlated failure domain!
        let mut single_site = Vec::new();
        for i in 0..5 {
            let mut n = NodeInfo::new(format!("home-{i}"), format!("10.0.0.{i}:9000"), "same-house");
            n.device_profile = DeviceProfile::preset(DeviceClass::MacDesktop, "Mac", 0.5);
            single_site.push(n);
        }
        let r_single = compute_realistic_durability_report(profile, &single_site, 1.0);
        assert_eq!(r_single.distinct_failure_domains, 1);
        assert!(r_single.effective_durability_nines <= 2.1);
        assert!(r_single.quorum_warning.is_some());

        // 5 nodes in 5 independent homes/witness zones => high effective durability!
        let mut multi_site = Vec::new();
        for i in 0..5 {
            let mut n = NodeInfo::new(format!("site-{i}"), format!("10.0.{i}.1:9000"), format!("az-{i}"));
            n.device_profile = DeviceProfile::preset(DeviceClass::CloudWitness, "Witness", 0.3);
            multi_site.push(n);
        }
        let r_multi = compute_realistic_durability_report(profile, &multi_site, 1.0);
        assert_eq!(r_multi.distinct_failure_domains, 5);
        assert!(r_multi.effective_durability_nines > 9.0);
        assert!(r_multi.quorum_warning.is_none());
    }

    #[test]
    fn small_cluster_caps_survivable_host_losses_honestly() {
        use crate::device::{DeviceClass, DeviceProfile};

        // 1 device: cannot survive ANY host loss!
        let mut mac = NodeInfo::new("mac", "10.0.0.130:9000", "az-alpha");
        mac.device_profile = DeviceProfile::preset(DeviceClass::MacLaptop, "MacBook", 0.5);
        let p1 = recommend_profile(1, 11.0, 4.0, 0.02, 1.0, 0.99);
        assert_eq!(p1, ErasureProfile { data_shards: 1, parity_shards: 0 });
        let r1 = compute_realistic_durability_report(p1, &[mac.clone()], 1.0);
        assert_eq!(r1.max_simultaneous_losses, 0);
        assert!(r1.effective_durability_nines <= 2.1);

        // 2 devices (Mac + iPhone): RS(1,1) 2x mirror -> can survive AT MOST 1 host loss, NEVER 2!
        let mut iphone = NodeInfo::new("iphone", "iroh://abc", "iroh-peer");
        iphone.device_profile = DeviceProfile::preset(DeviceClass::Phone, "iPhone", 0.5);
        iphone.device_profile.set_storage_role(crate::device::StorageRole::Mobile);
        iphone.device_profile.update_mobile_state(true, true, Some(90));
        let p2 = recommend_profile(2, 11.0, 4.0, 0.02, 1.0, 0.99);
        assert_eq!(p2, ErasureProfile { data_shards: 1, parity_shards: 1 });
        let r2 = compute_realistic_durability_report(p2, &[mac.clone(), iphone.clone()], 1.0);
        assert_eq!(r2.max_simultaneous_losses, 1);
        assert!(r2.effective_durability_nines <= 4.1);

        // Even if someone passes RS(2,2) on only 2 physical hosts, losses MUST still be capped at 1!
        let r2_wrapped = compute_realistic_durability_report(
            ErasureProfile { data_shards: 2, parity_shards: 2 },
            &[mac, iphone],
            1.0,
        );
        assert_eq!(r2_wrapped.max_simultaneous_losses, 1);
    }
}
