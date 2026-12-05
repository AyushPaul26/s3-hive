use crate::types::ErasureProfile;
use serde::{Deserialize, Serialize};

/// Real-time mathematical SLA report for a given erasure profile & cluster conditions.
#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct DurabilityReport {
    pub profile: ErasureProfile,
    pub annual_node_failure_rate: f64,
    pub mttr_hours: f64,
    pub single_node_availability: f64,
    pub mttdl_years: f64,
    pub annual_loss_probability: f64,
    pub durability_percent: f64,
    /// Number of nines of durability: `-log10(annual_loss_probability)`.
    pub durability_nines: f64,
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
        availability_percent,
        availability_nines,
        storage_overhead_ratio: profile.overhead_ratio(),
        max_simultaneous_losses: m,
        meets_eleven_nines: durability_nines >= 11.0,
        meets_four_nines_availability: availability_nines >= 4.0,
    }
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
}
