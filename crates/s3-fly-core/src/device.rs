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
    /// iPhone / Android phone (flash storage, mobile battery & intermittent Wi-Fi).
    Phone,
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
            Self::Phone => "Phone",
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
            Self::EdgeVirtual => "☁",
        }
    }

    /// Baseline placement weightage [0.0, 1.0] reflecting hardware reliability & stability.
    pub fn base_weight(&self) -> f64 {
        match self {
            Self::MacDesktop => 1.00,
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
            Self::MacDesktop => 0.008,
            Self::MacLaptop => 0.011,
            Self::LinuxServerNas => 0.014,
            Self::WindowsDesktop => 0.022,
            Self::Phone => 0.026,
            Self::EdgeVirtual => 0.038,
        }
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
            "edge_virtual" | "edge" | "vm" | "virtual" => Some(Self::EdgeVirtual),
            _ => None,
        }
    }
}

/// Hardware class, age, and reliability profile for a single device in the S3-Hive colony.
#[derive(Debug, Clone, Serialize, Deserialize)]
#[serde(default)]
pub struct DeviceProfile {
    pub device_class: DeviceClass,
    pub model_name: String,
    pub manufacture_year: u16,
    /// Estimated hardware age in years (drives bathtub wear-out decay & Youth Migration).
    pub age_years: f64,
    pub battery_powered: bool,
    /// Rolling online availability factor [0.3, 1.0].
    pub uptime_score: f64,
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
            DeviceClass::MacDesktop | DeviceClass::LinuxServerNas => 0.99,
            DeviceClass::MacLaptop => 0.96,
            DeviceClass::WindowsDesktop => 0.92,
            DeviceClass::Phone => 0.86,
            DeviceClass::EdgeVirtual => 0.90,
        };
        Self {
            device_class,
            model_name: model_name.into(),
            manufacture_year,
            age_years: age_clamped,
            battery_powered,
            uptime_score,
        }
    }

    /// Auto-detect local hardware class & model name (macOS `sysctl -n hw.model` aware).
    pub fn detect_local() -> Self {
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
                    return Self::preset(class, model, 0.5);
                }
            }
            Self::preset(DeviceClass::MacLaptop, "MacBook Pro (Local)", 0.5)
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
        self.age_years <= 2.5 && self.health_weight() >= 0.72
    }

    /// Human-readable tier badge for UI display.
    pub fn lifecycle_badge(&self) -> &'static str {
        if self.age_years <= 1.5 && self.health_weight() >= 0.80 {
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
        let old_laptop = DeviceProfile::preset(DeviceClass::WindowsDesktop, "Old Laptop 2019", 6.5);

        assert!(new_mac.health_weight() > new_iphone.health_weight());
        assert!(new_iphone.health_weight() > old_laptop.health_weight());
        assert!(new_mac.is_youth_target());
        assert!(!new_mac.is_aging());
        assert!(old_laptop.is_aging());
        assert!(old_laptop.effective_afr() > new_mac.effective_afr() * 4.0);
    }
}
