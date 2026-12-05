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

    base.effective_durability_nines = effective_nines;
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

#[cfg(test)]
mod tests {
    use super::*;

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
}
