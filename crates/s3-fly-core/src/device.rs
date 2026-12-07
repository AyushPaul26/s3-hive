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

/// Dynamic storage participation role for heterogeneous personal, mobile, and cloud peers.
///
/// Unlike static client/server tiers, nodes can transition cleanly at runtime (for example,
/// a phone moves between `Mobile` while charging/active and `Dormant` while pocketed, retaining
/// its encrypted shards safely during TotalRecall lazy-repair grace windows).
#[derive(Debug, Clone, Copy, PartialEq, Eq, Serialize, Deserialize, Default)]
#[serde(rename_all = "snake_case")]
pub enum StorageRole {
    /// Always-on desktop, Mac Studio, NAS, or server anchoring quorum availability.
    #[default]
    Anchor,
    /// Phone or battery laptop contributing encrypted shard capacity opportunistically
    /// while charging or while the app is foreground-active.
    Mobile,
    /// Temporarily unreachable peer that still retains its shards safely on disk
    /// (prevents unnecessary rebuild storms during brief laptop sleep or phone lock).
    Dormant,
    /// Offsite encrypted S3/VPS witness providing 99.9% availability and site independence.
    CloudWitness,
    /// Fast peer caching frequently accessed hot objects and Viral Mitosis edge clones.
    EdgeCache,
    /// Browses and uploads without contributing storage shards.
    ClientOnly,
}

impl StorageRole {
    pub fn label(&self) -> &'static str {
        match self {
            Self::Anchor => "Anchor",
            Self::Mobile => "Mobile Peer",
            Self::Dormant => "Dormant",
            Self::CloudWitness => "Cloud Witness",
            Self::EdgeCache => "Edge Cache",
            Self::ClientOnly => "Client Only",
        }
    }

    /// True if this role is allowed to hold encrypted storage shards (even if temporarily dormant).
    pub fn holds_shards(&self) -> bool {
        !matches!(self, Self::ClientOnly)
    }

    pub fn is_cloud(&self) -> bool {
        matches!(self, Self::CloudWitness)
    }

    pub fn from_str_loose(raw: &str) -> Option<Self> {
        match raw.trim().to_ascii_lowercase().as_str() {
            "anchor" | "always_on" | "server" | "nas" => Some(Self::Anchor),
            "mobile" | "mobile_node" | "opportunistic" | "phone_peer" => Some(Self::Mobile),
            "dormant" | "sleeping" | "standby" => Some(Self::Dormant),
            "cloud_witness" | "cloud-witness" | "witness" | "cloud" => Some(Self::CloudWitness),
            "edge_cache" | "edge-cache" | "cache" | "edge" => Some(Self::EdgeCache),
            "client_only" | "client-only" | "client" => Some(Self::ClientOnly),
            _ => None,
        }
    }

    pub fn default_for_class(class: DeviceClass) -> Self {
        match class {
            DeviceClass::MacDesktop | DeviceClass::LinuxServerNas | DeviceClass::WindowsDesktop => {
                Self::Anchor
            }
            DeviceClass::MacLaptop | DeviceClass::EdgeVirtual => Self::Anchor,
            DeviceClass::CloudWitness => Self::CloudWitness,
            DeviceClass::Phone => Self::ClientOnly,
        }
    }
}

/// Hardware class, age, dynamic storage role, and live disk/uptime profile for a single device.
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
    /// Dynamic participation role (`Anchor`, `Mobile`, `Dormant`, `CloudWitness`, `EdgeCache`, `ClientOnly`).
    #[serde(default)]
    pub storage_role: StorageRole,
    /// Whether this device accepts durability-critical Reed-Solomon shards (`false` for ClientOnly phones).
    #[serde(default = "default_true")]
    pub storage_eligible: bool,
    /// For `Mobile` peers: only accept new shard writes while charging or foreground-active.
    #[serde(default = "default_true")]
    pub mobile_charging_only: bool,
    /// Whether the mobile/desktop app is currently foreground-active.
    #[serde(default)]
    pub app_active: bool,
    /// Timestamp when this peer entered `Dormant` mode (drives TotalRecall lazy-repair grace window).
    #[serde(default)]
    pub dormant_since: Option<chrono::DateTime<Utc>>,
    /// Estimated monthly cloud storage cost in USD per GB (`0.0` for owned personal hardware).
    #[serde(default)]
    pub cloud_cost_per_gb_month: f64,
    /// Estimated active power draw in Watts (used by Constrained Cortex energy cost term).
    #[serde(default)]
    pub energy_watts: f64,
    /// Detected total physical disk bytes (0 if unknown / virtual).
    #[serde(default)]
    pub disk_total_bytes: u64,
    /// Detected available physical disk bytes (0 if unknown / virtual).
    #[serde(default)]
    pub disk_free_bytes: u64,
    /// Live AC power state (`true` when plugged in / desktop / server).
    #[serde(default = "default_true")]
    pub on_ac_power: bool,
    /// Live battery percentage [0..=100] when battery-powered (`None` on desktops/servers).
    #[serde(default)]
    pub battery_percent: Option<u8>,
    /// Live OS continuous uptime in hours (`/proc/uptime` on Linux, `kern.boottime` on macOS).
    #[serde(default)]
    pub os_uptime_hours: f64,
    /// Optional NVMe / SMART SSD wear percentage [0..=100] (`>= 75%` triggers Youth Migration!).
    #[serde(default)]
    pub smart_wear_percent: Option<u8>,
    /// Rolling observed successful heartbeats (drives real availability tracking).
    #[serde(default)]
    pub heartbeat_ok: u64,
    /// Rolling total heartbeat probes observed.
    #[serde(default)]
    pub heartbeat_total: u64,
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
            storage_role: StorageRole::Anchor,
            storage_eligible: true,
            mobile_charging_only: true,
            app_active: true,
            dormant_since: None,
            cloud_cost_per_gb_month: 0.0,
            energy_watts: 15.0,
            disk_total_bytes: 0,
            disk_free_bytes: 0,
            on_ac_power: true,
            battery_percent: None,
            os_uptime_hours: 0.0,
            smart_wear_percent: None,
            heartbeat_ok: 0,
            heartbeat_total: 0,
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
            DeviceClass::Phone => 0.45, // iOS/Android background suspension reality
            DeviceClass::EdgeVirtual => 0.90,
        };
        let storage_role = StorageRole::default_for_class(device_class);
        let cloud_cost_per_gb_month = if device_class == DeviceClass::CloudWitness {
            0.006 // ~$6/TB-month (Backblaze B2 / Cloudflare R2 / Hetzner)
        } else {
            0.0
        };
        let energy_watts = match device_class {
            DeviceClass::Phone => 2.5,
            DeviceClass::MacLaptop => 14.0,
            DeviceClass::MacDesktop => 22.0,
            DeviceClass::LinuxServerNas => 38.0,
            DeviceClass::WindowsDesktop => 85.0,
            DeviceClass::CloudWitness | DeviceClass::EdgeVirtual => 10.0,
        };
        Self {
            device_class,
            model_name: model_name.into(),
            manufacture_year,
            age_years: age_clamped,
            battery_powered,
            uptime_score,
            storage_role,
            storage_eligible: device_class.default_storage_eligible(),
            mobile_charging_only: true,
            app_active: !matches!(device_class, DeviceClass::Phone),
            dormant_since: None,
            cloud_cost_per_gb_month,
            energy_watts,
            disk_total_bytes: 0,
            disk_free_bytes: 0,
            on_ac_power: !matches!(device_class, DeviceClass::Phone),
            battery_percent: None,
            os_uptime_hours: 0.0,
            smart_wear_percent: None,
            heartbeat_ok: 0,
            heartbeat_total: 0,
        }
    }

    /// Update this peer's dynamic storage role (e.g., upgrading an iPhone/Android from `ClientOnly`
    /// to an opportunistic `Mobile` storage peer, or marking a sleeping laptop `Dormant`).
    pub fn set_storage_role(&mut self, role: StorageRole) {
        self.storage_role = role;
        match role {
            StorageRole::ClientOnly => {
                self.storage_eligible = false;
                self.dormant_since = None;
            }
            StorageRole::Dormant => {
                // Dormant peers stop receiving *new* primary writes, while keeping existing shards safe!
                self.storage_eligible = false;
                if self.dormant_since.is_none() {
                    self.dormant_since = Some(Utc::now());
                }
            }
            StorageRole::Mobile => {
                self.dormant_since = None;
                self.storage_eligible = self.can_accept_opportunistic_writes();
            }
            StorageRole::Anchor | StorageRole::CloudWitness | StorageRole::EdgeCache => {
                self.dormant_since = None;
                self.storage_eligible = true;
            }
        }
    }

    /// True when a `Mobile` peer is permitted to accept opportunistic shard writes (charging,
    /// foreground-active, or unconstrained by `mobile_charging_only` with healthy battery >= 30%).
    pub fn can_accept_opportunistic_writes(&self) -> bool {
        if self.storage_role != StorageRole::Mobile {
            return self.storage_eligible;
        }
        let battery_ok = self.battery_percent.map(|b| b >= 30).unwrap_or(true);
        if self.mobile_charging_only {
            self.on_ac_power || (self.app_active && battery_ok)
        } else {
            battery_ok
        }
    }

    /// Update mobile power/foreground telemetry and automatically transition between `Mobile`
    /// (accepting opportunistic encrypted shards while charging/active) and `Dormant`.
    pub fn update_mobile_state(
        &mut self,
        is_charging: bool,
        app_active: bool,
        battery_percent: Option<u8>,
    ) {
        self.on_ac_power = is_charging;
        self.app_active = app_active;
        if let Some(pct) = battery_percent {
            self.battery_percent = Some(pct.min(100));
        }
        if matches!(self.storage_role, StorageRole::Mobile | StorageRole::Dormant) {
            if is_charging || app_active {
                self.storage_role = StorageRole::Mobile;
                self.dormant_since = None;
                self.storage_eligible = self.can_accept_opportunistic_writes();
            } else {
                self.storage_role = StorageRole::Dormant;
                if self.dormant_since.is_none() {
                    self.dormant_since = Some(Utc::now());
                }
                self.storage_eligible = false;
            }
        }
    }

    /// Effective instantaneous online probability in `[0.05, 0.9999]` used by availability-aware placement.
    pub fn effective_online_probability(&self) -> f64 {
        let base = self.uptime_score.clamp(0.10, 0.9999);
        match self.storage_role {
            StorageRole::CloudWitness => base.max(0.995),
            StorageRole::Anchor => base,
            StorageRole::EdgeCache => base,
            StorageRole::Mobile => {
                if self.on_ac_power {
                    (base + 0.15).clamp(0.35, 0.85)
                } else {
                    base.clamp(0.25, 0.65)
                }
            }
            StorageRole::Dormant => (base * 0.5).clamp(0.05, 0.45),
            StorageRole::ClientOnly => 0.0,
        }
    }

    /// Probe actual OS filesystem capacity/free bytes for `path` (pure std, zero unsafe).
    pub fn probe_disk_telemetry(path: &std::path::Path) -> (u64, u64) {
        #[cfg(all(unix, not(any(target_os = "ios", target_os = "android"))))]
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
        #[cfg(any(not(unix), target_os = "ios", target_os = "android"))]
        {
            let _ = path;
        }
        (0, 0)
    }

    /// Probe live AC power & battery percentage (`pmset -g batt` on macOS, `/sys/class/power_supply` on Linux).
    pub fn probe_power_state() -> (bool, Option<u8>) {
        #[cfg(target_os = "macos")]
        {
            if let Ok(out) = std::process::Command::new("pmset")
                .args(["-g", "batt"])
                .output()
            {
                if out.status.success() {
                    let txt = String::from_utf8_lossy(&out.stdout);
                    let on_ac = txt.contains("AC Power") || !txt.contains("Battery Power");
                    let pct = txt
                        .split(|c: char| !c.is_ascii_digit() && c != '%')
                        .find_map(|tok| tok.strip_suffix('%').and_then(|n| n.parse::<u8>().ok()))
                        .map(|p| p.min(100));
                    return (on_ac, pct);
                }
            }
            (true, None)
        }
        #[cfg(target_os = "linux")]
        {
            let mut on_ac = true;
            let mut pct = None;
            if let Ok(entries) = std::fs::read_dir("/sys/class/power_supply") {
                for entry in entries.flatten() {
                    let p = entry.path();
                    if let Ok(online) = std::fs::read_to_string(p.join("online")) {
                        if online.trim() == "0" {
                            on_ac = false;
                        } else if online.trim() == "1" {
                            on_ac = true;
                        }
                    }
                    if let Ok(cap) = std::fs::read_to_string(p.join("capacity")) {
                        if let Ok(v) = cap.trim().parse::<u8>() {
                            pct = Some(v.min(100));
                        }
                    }
                }
            }
            (on_ac, pct)
        }
        #[cfg(not(any(target_os = "macos", target_os = "linux")))]
        {
            (true, None)
        }
    }

    /// Probe live continuous OS uptime in hours.
    pub fn probe_os_uptime_hours() -> f64 {
        #[cfg(target_os = "linux")]
        {
            if let Ok(raw) = std::fs::read_to_string("/proc/uptime") {
                if let Some(first) = raw.split_whitespace().next() {
                    if let Ok(secs) = first.parse::<f64>() {
                        return (secs / 3600.0).max(0.0);
                    }
                }
            }
            0.0
        }
        #[cfg(target_os = "macos")]
        {
            if let Ok(out) = std::process::Command::new("sysctl")
                .args(["-n", "kern.boottime"])
                .output()
            {
                if out.status.success() {
                    let txt = String::from_utf8_lossy(&out.stdout);
                    // format: `{ sec = 1765000000, usec = 123456 } ...`
                    if let Some(after) = txt.split("sec =").nth(1) {
                        let digits: String = after
                            .trim()
                            .chars()
                            .take_while(|c| c.is_ascii_digit())
                            .collect();
                        if let Ok(boot_sec) = digits.parse::<i64>() {
                            let now_sec = Utc::now().timestamp();
                            return ((now_sec - boot_sec).max(0) as f64) / 3600.0;
                        }
                    }
                }
            }
            0.0
        }
        #[cfg(not(any(target_os = "macos", target_os = "linux")))]
        {
            0.0
        }
    }

    /// Refresh live disk capacity, power/battery state, and OS uptime onto this profile.
    pub fn refresh_live_telemetry(&mut self, data_dir: &std::path::Path) {
        let (tot, free) = Self::probe_disk_telemetry(data_dir);
        if tot > 0 {
            self.disk_total_bytes = tot;
            self.disk_free_bytes = free;
        }
        let (ac, pct) = Self::probe_power_state();
        self.on_ac_power = ac;
        if pct.is_some() {
            self.battery_percent = pct;
        }
        let up_h = Self::probe_os_uptime_hours();
        if up_h > 0.0 {
            self.os_uptime_hours = (up_h * 100.0).round() / 100.0;
        }
    }

    /// Record a live SWIM heartbeat probe outcome to update rolling observed uptime organically.
    pub fn record_heartbeat(&mut self, ok: bool) {
        self.heartbeat_total = self.heartbeat_total.saturating_add(1);
        if ok {
            self.heartbeat_ok = self.heartbeat_ok.saturating_add(1);
        }
        if self.heartbeat_total >= 10 {
            let observed = (self.heartbeat_ok as f64 / self.heartbeat_total as f64).clamp(0.25, 0.999);
            self.uptime_score = (self.uptime_score * 0.8 + observed * 0.2).clamp(0.25, 0.999);
        }
    }

    /// Disk utilization percentage [0.0..=100.0] based on real OS filesystem telemetry.
    pub fn disk_used_percent(&self) -> f64 {
        if self.disk_total_bytes == 0 {
            return 0.0;
        }
        let used = self.disk_total_bytes.saturating_sub(self.disk_free_bytes);
        ((used as f64 / self.disk_total_bytes as f64) * 100.0).clamp(0.0, 100.0)
    }

    /// Auto-detect local hardware class, model name, and live OS hardware telemetry.
    pub fn detect_local() -> Self {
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
                let model = std::fs::read_to_string("/sys/class/dmi/id/product_name")
                    .ok()
                    .map(|s| s.trim().to_string())
                    .filter(|s| !s.is_empty() && !s.eq_ignore_ascii_case("to be filled by o.e.m."))
                    .unwrap_or_else(|| "Linux Workstation".to_string());
                Self::preset(DeviceClass::LinuxServerNas, model, 1.0)
            }
            #[cfg(target_os = "windows")]
            {
                let model = std::env::var("COMPUTERNAME")
                    .ok()
                    .map(|s| s.trim().to_string())
                    .filter(|s| !s.is_empty())
                    .map(|h| format!("Windows ({h})"))
                    .unwrap_or_else(|| "Windows Workstation".to_string());
                Self::preset(DeviceClass::WindowsDesktop, model, 1.0)
            }
            #[cfg(target_os = "android")]
            {
                Self::preset(DeviceClass::Phone, "Android Device", 0.5)
            }
            #[cfg(not(any(
                target_os = "macos",
                target_os = "linux",
                target_os = "windows",
                target_os = "android"
            )))]
            {
                Self::preset(DeviceClass::EdgeVirtual, "Hive Node", 1.0)
            }
        };
        prof.refresh_live_telemetry(std::path::Path::new("."));
        prof
    }

    /// Hardware wear-out factor modeled after the reliability bathtub curve PLUS live NVMe SMART wear:
    /// newer devices (<= 1.5 yr) carry full weight; aging hardware (>= 4 yr) or high SSD wear decays steeply
    /// so S3-Hive shifts shards toward fresher hardware before drives wear out.
    pub fn age_factor(&self) -> f64 {
        let age = self.age_years.max(0.0);
        let base = if age <= 1.5 {
            1.00
        } else if age <= 3.0 {
            1.00 - (age - 1.5) * 0.06 // 1.00 -> 0.91
        } else if age <= 5.0 {
            0.91 - (age - 3.0) * 0.17 // 0.91 -> 0.57
        } else if age <= 7.0 {
            0.57 - (age - 5.0) * 0.14 // 0.57 -> 0.29
        } else {
            0.22
        };
        // Factor in real NVMe SMART wear percentage when reported!
        let wear_mult = match self.smart_wear_percent {
            Some(w) if w >= 90 => 0.25,
            Some(w) if w >= 75 => 0.45,
            Some(w) if w >= 50 => 0.78,
            _ => 1.0,
        };
        (base * wear_mult).clamp(0.15, 1.0)
    }

    /// Composite device reliability weightage [0.05, 1.0] used directly in HRW shard placement.
    /// Reflects hardware class, age/SMART wear, observed uptime, AC power state, and free disk headroom.
    pub fn health_weight(&self) -> f64 {
        let power_mult = if self.battery_powered && !self.on_ac_power {
            0.85
        } else {
            1.0
        };
        let disk_mult = if self.disk_used_percent() >= 92.0 {
            0.35
        } else if self.disk_used_percent() >= 85.0 {
            0.70
        } else {
            1.0
        };
        (self.device_class.base_weight()
            * self.age_factor()
            * self.uptime_score.clamp(0.3, 1.0)
            * power_mult
            * disk_mult)
            .clamp(0.05, 1.0)
    }

    /// Effective Annual Failure Rate adjusted for device class & wear-out age.
    pub fn effective_afr(&self) -> f64 {
        (self.device_class.base_afr() / self.age_factor().max(0.22)).clamp(0.004, 0.35)
    }

    /// True when this device is aging, showing high NVMe SMART wear (>=75%), or critically full (>=90%)
    /// and S3-Hive should proactively migrate shards onto newer, higher-weight devices ("Youth Migration").
    pub fn is_aging(&self) -> bool {
        self.age_years >= 4.0
            || self.smart_wear_percent.map(|w| w >= 75).unwrap_or(false)
            || self.disk_used_percent() >= 90.0
            || self.health_weight() < 0.60
    }

    /// True when this device is fresh, healthy, and has disk headroom to receive migrated shards.
    pub fn is_youth_target(&self) -> bool {
        self.storage_eligible
            && !self.is_aging()
            && self.age_years <= 2.5
            && self.health_weight() >= 0.65
            && self.disk_used_percent() < 85.0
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

        // High NVMe SMART wear (>=75%) triggers proactive Youth Migration even on a young machine!
        let mut worn_ssd = DeviceProfile::preset(DeviceClass::MacDesktop, "Worn NVMe Mac", 1.2);
        assert!(!worn_ssd.is_aging());
        worn_ssd.smart_wear_percent = Some(82);
        assert!(worn_ssd.is_aging());
        assert!(!worn_ssd.is_youth_target());
    }
}
