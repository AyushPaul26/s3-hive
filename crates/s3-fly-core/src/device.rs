use chrono::{Datelike, Utc};
use serde::{Deserialize, Serialize};

/// Hardware reliability tier used by S3-Hive's Device-Aware Weighted Replication.
///
/// Solid-state Apple Silicon Macs, NAS servers, and modern phones fail far less often
/// than aging spinning disks or transient VMs, so S3-Hive assigns each device a hardware
/// reliability weightage and continuously models device wear-out by age.
#[derive(Debug, Clone, Copy, PartialEq, Eq, Serialize, Deserialize, Default)]
#[serde(rename_all = "snake_case")]
pub enum DeviceClass {
    /// Mac Studio, Mac mini, iMac — always-on Apple Silicon desktop NVMe.
    MacDesktop,
    /// MacBook Pro / MacBook Air — reliable Apple Silicon NVMe laptop.
    #[default]
    MacLaptop,
    /// Always-on Linux / BSD server or home NAS.
    LinuxServerNas,
    /// Windows desktop or workstation.
    WindowsDesktop,
    /// iPhone / Android phone (flash storage, mobile battery & iOS/Android background suspension).
    /// Defaults to `storage_eligible = false` (Client-Only role) so sleeping phones never break RS quorum.
    Phone,
    /// Always-on encrypted parity witness node (e.g. cheap VPS / cloud witness holding 1-2 encrypted shards).
    CloudWitness,
    /// Generic cloud VM / edge container / virtual lab node.
    EdgeVirtual,
}

impl DeviceClass {
    pub fn label(&self) -> &'static str {
        match self {
            Self::MacDesktop => "Mac Desktop",
            Self::MacLaptop => "MacBook",
            Self::LinuxServerNas => "Linux / NAS",
            Self::WindowsDesktop => "Windows PC",
            Self::Phone => "Phone (Client)",
            Self::CloudWitness => "Cloud Witness",
            Self::EdgeVirtual => "Edge / VM",
        }
    }

    pub fn icon(&self) -> &'static str {
        match self {
            Self::MacDesktop => "🖥",
            Self::MacLaptop => "💻",
            Self::LinuxServerNas => "🗄",
            Self::WindowsDesktop => "🪟",
            Self::Phone => "📱",
            Self::CloudWitness => "🛰",
            Self::EdgeVirtual => "☁",
        }
    }

    /// Baseline placement weightage [0.0, 1.0] reflecting hardware reliability & stability.
    pub fn base_weight(&self) -> f64 {
        match self {
            Self::MacDesktop => 1.00,
            Self::CloudWitness => 0.99,
            Self::LinuxServerNas => 0.96,
            Self::MacLaptop => 0.92,
            Self::WindowsDesktop => 0.80,
            Self::Phone => 0.72,
            Self::EdgeVirtual => 0.60,
        }
    }

    /// Baseline Annual Failure Rate (AFR) for a new (< 1.5 yr) device of this class.
    pub fn base_afr(&self) -> f64 {
        match self {
            Self::CloudWitness => 0.005,
            Self::MacDesktop => 0.008,
            Self::MacLaptop => 0.011,
            Self::LinuxServerNas => 0.014,
            Self::WindowsDesktop => 0.022,
            Self::Phone => 0.026,
            Self::EdgeVirtual => 0.038,
        }
    }

    /// Whether this device class is eligible to host durability-critical RS shards by default.
    /// Phones (`iOS` / `Android`) suspend background daemons after ~30 seconds, so they default
    /// to `ClientOnly` (`false`) to prevent false-dead churn and repair storms.
    pub fn default_storage_eligible(&self) -> bool {
        !matches!(self, Self::Phone)
    }

    pub fn from_str_loose(raw: &str) -> Option<Self> {
        match raw.trim().to_ascii_lowercase().as_str() {
            "mac_desktop" | "mac-desktop" | "macstudio" | "macmini" | "imac" | "mac desktop" => {
                Some(Self::MacDesktop)
            }
            "mac_laptop" | "mac-laptop" | "macbook" | "mac" | "laptop" => Some(Self::MacLaptop),
            "linux_server_nas" | "linux" | "nas" | "server" => Some(Self::LinuxServerNas),
            "windows_desktop" | "windows" | "pc" => Some(Self::WindowsDesktop),
            "phone" | "iphone" | "android" | "mobile" => Some(Self::Phone),
            "cloud_witness" | "cloud-witness" | "witness" | "vps" => Some(Self::CloudWitness),
            "edge_virtual" | "edge" | "vm" | "virtual" => Some(Self::EdgeVirtual),
            _ => None,
        }
    }
}

fn default_true() -> bool {
    true
}

/// Hardware class, age, storage eligibility, and live disk/uptime profile for a single device.
#[derive(Debug, Clone, Serialize, Deserialize)]
#[serde(default)]
pub struct DeviceProfile {
    pub device_class: DeviceClass,
    pub model_name: String,
    pub manufacture_year: u16,
    /// Estimated hardware age in years (drives bathtub wear-out decay & Youth Migration).
    pub age_years: f64,
    pub battery_powered: bool,
    /// Rolling online availability factor [0.2, 1.0].
    pub uptime_score: f64,
    /// Whether this device accepts durability-critical Reed-Solomon shards (`false` for ClientOnly phones).
    #[serde(default = "default_true")]
    pub storage_eligible: bool,
    /// Detected total physical disk bytes (0 if unknown / virtual).
    #[serde(default)]
    pub disk_total_bytes: u64,
    /// Detected available physical disk bytes (0 if unknown / virtual).
    #[serde(default)]
    pub disk_free_bytes: u64,
}

impl Default for DeviceProfile {
    fn default() -> Self {
        let year = Utc::now().year().max(2024) as u16;
        Self {
            device_class: DeviceClass::MacLaptop,
            model_name: "MacBook Pro".to_string(),
            manufacture_year: year.saturating_sub(1),
            age_years: 0.8,
            battery_powered: true,
            uptime_score: 0.96,
            storage_eligible: true,
            disk_total_bytes: 0,
            disk_free_bytes: 0,
        }
    }
}

impl DeviceProfile {
    pub fn preset(
        device_class: DeviceClass,
        model_name: impl Into<String>,
        age_years: f64,
    ) -> Self {
        let now_year = Utc::now().year().max(2024) as u16;
        let age_clamped = age_years.clamp(0.0, 15.0);
        let manufacture_year = now_year.saturating_sub(age_clamped.round() as u16);
        let battery_powered = matches!(device_class, DeviceClass::MacLaptop | DeviceClass::Phone);
        let uptime_score = match device_class {
            DeviceClass::CloudWitness => 0.999,
            DeviceClass::MacDesktop | DeviceClass::LinuxServerNas => 0.99,
            DeviceClass::MacLaptop => 0.72, // Realistic laptop sleep duty-cycle!
            DeviceClass::WindowsDesktop => 0.88,
            DeviceClass::Phone => 0.35, // iOS/Android background suspension reality
            DeviceClass::EdgeVirtual => 0.90,
        };
        Self {
            device_class,
            model_name: model_name.into(),
            manufacture_year,
            age_years: age_clamped,
            battery_powered,
            uptime_score,
            storage_eligible: device_class.default_storage_eligible(),
            disk_total_bytes: 0,
            disk_free_bytes: 0,
        }
    }

    /// Probe actual OS filesystem capacity/free bytes for `path` (pure std, zero unsafe).
    pub fn probe_disk_telemetry(path: &std::path::Path) -> (u64, u64) {
        #[cfg(unix)]
        {
            if let Ok(out) = std::process::Command::new("df")
                .args(["-k", &path.to_string_lossy()])
                .output()
            {
                if out.status.success() {
                    let txt = String::from_utf8_lossy(&out.stdout);
                    if let Some(line) = txt.lines().nth(1) {
                        let cols: Vec<&str> = line.split_whitespace().collect();
                        if cols.len() >= 4 {
                            let total_kb = cols[1].parse::<u64>().unwrap_or(0);
                            let avail_kb = cols[3].parse::<u64>().unwrap_or(0);
                            return (total_kb.saturating_mul(1024), avail_kb.saturating_mul(1024));
                        }
                    }
                }
            }
        }
        #[cfg(not(unix))]
        {
            let _ = path;
        }
        (0, 0)
    }

    /// Auto-detect local hardware class, model name, and live disk telemetry.
    pub fn detect_local() -> Self {
        let (disk_total_bytes, disk_free_bytes) = Self::probe_disk_telemetry(std::path::Path::new("."));
        let mut prof = {
            #[cfg(target_os = "macos")]
            {
                if let Ok(out) = std::process::Command::new("sysctl")
                    .args(["-n", "hw.model"])
                    .output()
                {
                    if out.status.success() {
                        let raw = String::from_utf8_lossy(&out.stdout).trim().to_string();
                        let lower = raw.to_ascii_lowercase();
                        let class = if lower.contains("macbook") {
                            DeviceClass::MacLaptop
                        } else if lower.contains("mac") || lower.contains("imac") {
                            DeviceClass::MacDesktop
                        } else {
                            DeviceClass::MacLaptop
                        };
                        let model = if raw.is_empty() {
                            "Apple Silicon Mac".to_string()
                        } else {
                            raw
                        };
                        Self::preset(class, model, 0.5)
                    } else {
                        Self::preset(DeviceClass::MacLaptop, "MacBook Pro (Local)", 0.5)
                    }
                } else {
                    Self::preset(DeviceClass::MacLaptop, "MacBook Pro (Local)", 0.5)
                }
            }
            #[cfg(target_os = "linux")]
            {
                Self::preset(DeviceClass::LinuxServerNas, "Linux Host", 1.0)
            }
            #[cfg(target_os = "windows")]
            {
                Self::preset(DeviceClass::WindowsDesktop, "Windows Workstation", 1.2)
            }
            #[cfg(not(any(target_os = "macos", target_os = "linux", target_os = "windows")))]
            {
                Self::preset(DeviceClass::EdgeVirtual, "Hive Node", 1.0)
            }
        };
        prof.disk_total_bytes = disk_total_bytes;
        prof.disk_free_bytes = disk_free_bytes;
        prof
    }

    /// Hardware wear-out factor modeled after the reliability bathtub curve:
    /// newer devices (<= 1.5 yr) carry full weight; aging hardware (>= 4 yr) decays steeply
    /// so S3-Hive shifts shards toward fresher hardware before drives wear out.
    pub fn age_factor(&self) -> f64 {
        let age = self.age_years.max(0.0);
        if age <= 1.5 {
            1.00
        } else if age <= 3.0 {
            1.00 - (age - 1.5) * 0.06 // 1.00 -> 0.91
        } else if age <= 5.0 {
            0.91 - (age - 3.0) * 0.17 // 0.91 -> 0.57
        } else if age <= 7.0 {
            0.57 - (age - 5.0) * 0.14 // 0.57 -> 0.29
        } else {
            0.22
        }
    }

    /// Composite device reliability weightage [0.05, 1.0] used directly in HRW shard placement.
    pub fn health_weight(&self) -> f64 {
        (self.device_class.base_weight() * self.age_factor() * self.uptime_score.clamp(0.3, 1.0))
            .clamp(0.05, 1.0)
    }

    /// Effective Annual Failure Rate adjusted for device class & wear-out age.
    pub fn effective_afr(&self) -> f64 {
        (self.device_class.base_afr() / self.age_factor().max(0.22)).clamp(0.004, 0.35)
    }

    /// True when this device is aging and S3-Hive should proactively migrate shards
    /// onto newer, higher-weight devices ("Youth Migration").
    pub fn is_aging(&self) -> bool {
        self.age_years >= 4.0 || self.health_weight() < 0.60
    }

    /// True when this device is fresh & reliable enough to receive migrated shards from aging peers.
    pub fn is_youth_target(&self) -> bool {
        self.storage_eligible && self.age_years <= 2.5 && self.health_weight() >= 0.65
    }

    /// Human-readable tier badge for UI display.
    pub fn lifecycle_badge(&self) -> &'static str {
        if !self.storage_eligible {
            "Client Only"
        } else if self.age_years <= 1.5 && self.health_weight() >= 0.72 {
            "Prime"
        } else if self.is_aging() {
            "Aging · Migrate"
        } else {
            "Healthy"
        }
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn newer_mac_outweighs_aging_device_and_triggers_youth_migration_flag() {
        let new_mac = DeviceProfile::preset(DeviceClass::MacDesktop, "Mac Studio M4", 0.4);
        let new_iphone = DeviceProfile::preset(DeviceClass::Phone, "iPhone 16 Pro", 0.5);
        let witness = DeviceProfile::preset(DeviceClass::CloudWitness, "Hetzner Witness", 0.2);
        let old_laptop = DeviceProfile::preset(DeviceClass::WindowsDesktop, "Old Laptop 2019", 6.5);

        assert!(new_mac.health_weight() > old_laptop.health_weight());
        assert!(witness.health_weight() > old_laptop.health_weight());
        assert!(new_mac.storage_eligible);
        assert!(witness.storage_eligible);
        assert!(!new_iphone.storage_eligible, "phones default to ClientOnly");
        assert!(new_mac.is_youth_target());
        assert!(!new_iphone.is_youth_target());
        assert!(!new_mac.is_aging());
        assert!(old_laptop.is_aging());
        assert!(old_laptop.effective_afr() > new_mac.effective_afr() * 4.0);
    }
}
