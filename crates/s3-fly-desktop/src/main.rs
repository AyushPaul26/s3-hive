mod hive_canvas;
mod state;
mod theme;
mod views;

use crate::hive_canvas::{render_mini_bee_emblem, HiveCellSnapshot};
use crate::state::DesktopCore;
use crate::theme::*;
use gpui::{
    div, point, prelude::*, px, rgb, rgba, size, App, Application, Bounds, ClipboardItem, Context,
    ExternalPaths, FontWeight, PathPromptOptions, SharedString, TitlebarOptions, Window,
    WindowBounds, WindowOptions,
};
use s3_fly_core::{BucketConfig, NodeInfo, NodeState, ObjectMetadata, OrganismEvent};
use s3_fly_swarm::{GroupOverview, OrganismStatus};
use std::path::PathBuf;
use std::time::{Duration, Instant};

/// Experience mode controlled by the Settings knob:
/// - `Simple`: Calm, jargon-free everyday cloud drive + living bee hive
/// - `Tech`: Full distributed S3, RS(k,m) telemetry, Chaos Lab, AI Cortex, Immune & REST API workbench
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum UserMode {
    Simple,
    Tech,
}

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum NavTab {
    Buckets,
    Groups,
    Hive,
    Cortex,
    Immune,
    Api,
    Settings,
}

#[derive(Debug, Clone)]
pub struct ActiveShareLink {
    pub key: String,
    pub download_url: String,
    pub preview_url: String,
}

pub struct S3FlyDesktopApp {
    pub core: DesktopCore,
    pub mode: UserMode,
    pub active_tab: NavTab,
    pub selected_bucket: String,
    pub show_bucket_settings: bool,
    pub status: OrganismStatus,
    pub nodes: Vec<NodeInfo>,
    pub buckets: Vec<BucketConfig>,
    pub objects: Vec<ObjectMetadata>,
    pub groups: Vec<GroupOverview>,
    pub events: Vec<OrganismEvent>,
    pub toast_message: String,
    pub toast_is_error: bool,
    pub share_link: Option<ActiveShareLink>,
    pub anim_start: Instant,
    pub burst_until: Option<Instant>,
}

impl S3FlyDesktopApp {
    fn new(cx: &mut Context<Self>) -> Self {
        let core = DesktopCore::boot();
        let (status, nodes, buckets, events) = core.snapshot();
        let selected_bucket = buckets
            .first()
            .map(|b| b.name.clone())
            .unwrap_or_else(|| "hive-media".to_string());
        let objects = core.list_objects(&selected_bucket);
        let groups = core.list_groups();

        let app = Self {
            core,
            mode: UserMode::Simple,
            active_tab: NavTab::Buckets,
            selected_bucket,
            show_bucket_settings: false,
            status,
            nodes,
            buckets,
            objects,
            groups,
            events,
            toast_message: "Your hive is online and protecting your files".to_string(),
            toast_is_error: false,
            share_link: None,
            anim_start: Instant::now(),
            burst_until: Some(Instant::now() + Duration::from_secs(3)),
        };

        // Background telemetry refresh every 2 seconds on the GPUI UI thread
        let entity = cx.entity().downgrade();
        cx.spawn(async move |_, cx| loop {
            cx.background_executor().timer(Duration::from_secs(2)).await;
            let res = entity.update(cx, |this, cx| {
                this.refresh();
                cx.notify();
            });
            if res.is_err() {
                break;
            }
        })
        .detach();

        app
    }

    pub fn is_tech(&self) -> bool {
        self.mode == UserMode::Tech
    }

    pub fn set_mode(&mut self, mode: UserMode, cx: &mut Context<Self>) {
        if self.mode == mode {
            return;
        }
        self.mode = mode;
        if mode == UserMode::Simple
            && matches!(self.active_tab, NavTab::Cortex | NavTab::Immune | NavTab::Api)
        {
            self.active_tab = NavTab::Buckets;
        }
        let msg = match mode {
            UserMode::Simple => "Switched to Simple mode — clean everyday file storage",
            UserMode::Tech => "Switched to Pro / Tech mode — Swarm, AI Cortex, Immune & S3 API unlocked",
        };
        self.set_toast(msg, false);
        self.refresh();
        cx.notify();
    }

    pub fn toggle_mode(&mut self, cx: &mut Context<Self>) {
        let next = match self.mode {
            UserMode::Simple => UserMode::Tech,
            UserMode::Tech => UserMode::Simple,
        };
        self.set_mode(next, cx);
    }

    pub fn refresh(&mut self) {
        let (status, nodes, buckets, events) = self.core.snapshot();
        self.status = status;
        self.nodes = nodes;
        self.buckets = buckets;
        if !self.buckets.iter().any(|b| b.name == self.selected_bucket) {
            if let Some(first) = self.buckets.first() {
                self.selected_bucket = first.name.clone();
            }
        }
        self.objects = self.core.list_objects(&self.selected_bucket);
        self.groups = self.core.list_groups();
        self.events = events;
    }

    fn set_toast(&mut self, msg: impl Into<String>, is_error: bool) {
        self.toast_message = msg.into();
        self.toast_is_error = is_error;
        if !is_error {
            self.trigger_hive_burst();
        }
    }

    pub fn trigger_hive_burst(&mut self) {
        self.burst_until = Some(Instant::now() + Duration::from_millis(3500));
    }

    pub fn anim_time(&self) -> f32 {
        self.anim_start.elapsed().as_secs_f32()
    }

    pub fn burst_intensity(&self) -> f32 {
        if self.core.active_transfer().is_some() {
            return 0.85;
        }
        match self.burst_until {
            Some(until) => {
                let now = Instant::now();
                if until > now {
                    (until.duration_since(now).as_secs_f32() / 3.5).clamp(0.0, 1.0)
                } else {
                    0.0
                }
            }
            None => 0.0,
        }
    }

    pub fn hive_cells(&self) -> Vec<HiveCellSnapshot> {
        HiveCellSnapshot::from_nodes(&self.nodes, &self.status.local_node_id)
    }

    // =========================================================================
    // Native macOS File Dialogs (Upload / Download) & Clipboard Actions
    // =========================================================================

    pub(crate) fn action_pick_and_upload_files(&mut self, cx: &mut Context<Self>) {
        let bucket = self.selected_bucket.clone();
        let rx = cx.prompt_for_paths(PathPromptOptions {
            files: true,
            directories: true,
            multiple: true,
            prompt: Some(SharedString::from(format!("Upload to {bucket}"))),
        });
        let entity = cx.entity().downgrade();
        cx.spawn(async move |_, cx| {
            if let Ok(Ok(Some(paths))) = rx.await {
                let _ = entity.update(cx, |this, cx| {
                    this.action_upload_paths(paths, cx);
                });
            }
        })
        .detach();
    }

    pub(crate) fn action_upload_paths(&mut self, paths: Vec<PathBuf>, cx: &mut Context<Self>) {
        if paths.is_empty() {
            return;
        }
        let bucket = self.selected_bucket.clone();
        let rx = self
            .core
            .spawn_upload_local_paths(bucket, paths, self.is_tech());
        self.set_toast("Uploading in background — hive bees distributing shards...", false);
        cx.notify();

        let entity = cx.entity().downgrade();
        cx.spawn(async move |_, cx| {
            if let Ok(result) = rx.await {
                let _ = entity.update(cx, |this, cx| {
                    match result {
                        Ok(msg) => this.set_toast(msg, false),
                        Err(e) => this.set_toast(e, true),
                    }
                    this.refresh();
                    cx.notify();
                });
            }
        })
        .detach();
    }

    pub(crate) fn action_download_object(
        &mut self,
        bucket: &str,
        key: &str,
        cx: &mut Context<Self>,
    ) {
        let suggested = key.rsplit('/').next().unwrap_or(key).to_string();
        let default_dir = std::env::var("HOME")
            .map(|h| PathBuf::from(h).join("Downloads"))
            .unwrap_or_else(|_| PathBuf::from("."));

        let rx = cx.prompt_for_new_path(&default_dir, Some(&suggested));
        let b = bucket.to_string();
        let k = key.to_string();
        let entity = cx.entity().downgrade();

        cx.spawn(async move |_, cx| {
            if let Ok(Ok(Some(dest))) = rx.await {
                let done_rx = entity
                    .update(cx, |this, cx| {
                        let rx = this.core.spawn_download_object(b.clone(), k.clone(), dest);
                        this.set_toast(format!("Downloading '{k}' in background..."), false);
                        cx.notify();
                        rx
                    })
                    .ok();

                if let Some(done_rx) = done_rx {
                    if let Ok(res) = done_rx.await {
                        let _ = entity.update(cx, |this, cx| {
                            match res {
                                Ok(msg) => this.set_toast(msg, false),
                                Err(e) => this.set_toast(e, true),
                            }
                            this.refresh();
                            cx.notify();
                        });
                    }
                }
            }
        })
        .detach();
    }

    pub(crate) fn action_copy_presign(
        &mut self,
        bucket: &str,
        key: &str,
        cx: &mut Context<Self>,
    ) {
        let (download_url, preview_url) = self.core.presign_object_links(bucket, key);
        cx.write_to_clipboard(ClipboardItem::new_string(download_url.clone()));
        self.share_link = Some(ActiveShareLink {
            key: key.to_string(),
            download_url,
            preview_url,
        });
        let msg = if self.is_tech() {
            format!("Copied 5-min signed download URL for '{key}' (preview link also available above)")
        } else {
            format!("Download link for '{key}' copied to clipboard (valid 5 min)")
        };
        self.set_toast(msg, false);
        cx.notify();
    }

    pub(crate) fn action_copy_text(
        &mut self,
        text: String,
        feedback: &str,
        cx: &mut Context<Self>,
    ) {
        cx.write_to_clipboard(ClipboardItem::new_string(text));
        self.set_toast(feedback, false);
        cx.notify();
    }

    // =========================================================================
    // Bucket, Object & Organism Actions
    // =========================================================================

    pub(crate) fn action_create_bucket(&mut self, cx: &mut Context<Self>) {
        match self.core.create_next_bucket() {
            Ok(name) => {
                self.selected_bucket = name.clone();
                self.active_tab = NavTab::Buckets;
                let msg = if self.is_tech() {
                    format!("Created S3 bucket '{name}'")
                } else {
                    format!("Created new space '{name}'")
                };
                self.set_toast(msg, false);
            }
            Err(e) => self.set_toast(e, true),
        }
        self.refresh();
        cx.notify();
    }

    pub(crate) fn action_upload_demo(&mut self, bucket: &str, cx: &mut Context<Self>) {
        let rx = self.core.spawn_upload_demo(bucket.to_string());
        let entity = cx.entity().downgrade();
        cx.spawn(async move |_, cx| {
            if let Ok(res) = rx.await {
                let _ = entity.update(cx, |this, cx| {
                    match res {
                        Ok(msg) => this.set_toast(msg, false),
                        Err(e) => this.set_toast(e, true),
                    }
                    this.refresh();
                    cx.notify();
                });
            }
        })
        .detach();
    }

    pub(crate) fn action_verify_object(&mut self, bucket: &str, key: &str, cx: &mut Context<Self>) {
        let rx = self
            .core
            .spawn_verify_object(bucket.to_string(), key.to_string());
        self.set_toast(format!("Verifying '{key}' across hive shards..."), false);
        cx.notify();
        let entity = cx.entity().downgrade();
        cx.spawn(async move |_, cx| {
            if let Ok(res) = rx.await {
                let _ = entity.update(cx, |this, cx| {
                    match res {
                        Ok(msg) => this.set_toast(msg, false),
                        Err(e) => this.set_toast(e, true),
                    }
                    this.refresh();
                    cx.notify();
                });
            }
        })
        .detach();
    }

    pub(crate) fn action_delete_object(&mut self, bucket: &str, key: &str, cx: &mut Context<Self>) {
        match self.core.delete_object(bucket, key) {
            Ok(msg) => self.set_toast(msg, false),
            Err(e) => self.set_toast(e, true),
        }
        self.refresh();
        cx.notify();
    }

    pub(crate) fn action_toggle_versioning(&mut self, bucket: &str, cx: &mut Context<Self>) {
        match self.core.toggle_versioning(bucket) {
            Ok(msg) => self.set_toast(msg, false),
            Err(e) => self.set_toast(e, true),
        }
        self.refresh();
        cx.notify();
    }

    pub(crate) fn action_toggle_encryption(&mut self, bucket: &str, cx: &mut Context<Self>) {
        match self.core.toggle_encryption(bucket) {
            Ok(msg) => self.set_toast(msg, false),
            Err(e) => self.set_toast(e, true),
        }
        self.refresh();
        cx.notify();
    }

    pub(crate) fn action_hot_add_host(&mut self, cx: &mut Context<Self>) {
        match self.core.hot_add_host() {
            Ok(msg) => self.set_toast(msg, false),
            Err(e) => self.set_toast(e, true),
        }
        self.refresh();
        cx.notify();
    }

    pub(crate) fn action_toggle_node(
        &mut self,
        node_id: &str,
        current: NodeState,
        cx: &mut Context<Self>,
    ) {
        match self.core.toggle_node_state(node_id, current) {
            Ok(msg) => self.set_toast(msg, false),
            Err(e) => self.set_toast(e, true),
        }
        self.refresh();
        cx.notify();
    }

    pub(crate) fn action_inject_bit_rot(&mut self, cx: &mut Context<Self>) {
        match self.core.inject_bit_rot() {
            Ok(msg) => self.set_toast(msg, false),
            Err(e) => self.set_toast(e, true),
        }
        self.refresh();
        cx.notify();
    }

    pub(crate) fn action_heal_swarm(&mut self, cx: &mut Context<Self>) {
        let rx = self.core.spawn_heal_swarm(self.is_tech());
        self.set_toast("Running hive health & self-repair sweep...", false);
        cx.notify();
        let entity = cx.entity().downgrade();
        cx.spawn(async move |_, cx| {
            if let Ok(res) = rx.await {
                let _ = entity.update(cx, |this, cx| {
                    match res {
                        Ok(msg) => this.set_toast(msg, false),
                        Err(e) => this.set_toast(e, true),
                    }
                    this.refresh();
                    cx.notify();
                });
            }
        })
        .detach();
    }

    pub(crate) fn action_evolve_cortex(&mut self, cx: &mut Context<Self>) {
        let msg = self.core.evolve_cortex();
        self.set_toast(msg, false);
        self.refresh();
        cx.notify();
    }

    pub(crate) fn action_simulate_ransomware(&mut self, bucket: &str, cx: &mut Context<Self>) {
        let msg = self.core.simulate_ransomware_burst(bucket);
        self.set_toast(msg, false);
        self.refresh();
        cx.notify();
    }

    // =========================================================================
    // BitTorrent Swarm Group Actions
    // =========================================================================

    pub(crate) fn action_create_group(&mut self, cx: &mut Context<Self>) {
        match self.core.create_next_group() {
            Ok(ov) => {
                cx.write_to_clipboard(ClipboardItem::new_string(ov.magnet_uri.clone()));
                self.set_toast(
                    format!(
                        "Created group '{}' & copied s3fly:// invite link to clipboard",
                        ov.group.name
                    ),
                    false,
                );
            }
            Err(e) => self.set_toast(e, true),
        }
        self.refresh();
        cx.notify();
    }

    pub(crate) fn action_join_group_from_clipboard(&mut self, cx: &mut Context<Self>) {
        let clip_text = cx
            .read_from_clipboard()
            .and_then(|item| item.text())
            .unwrap_or_default();
        let trimmed = clip_text.trim().to_string();
        if !trimmed.starts_with("s3fly://join?") && !trimmed.starts_with("magnet:?") {
            self.set_toast(
                "Copy a 's3fly://join?...' group invite link from another device first, then click Join",
                true,
            );
            cx.notify();
            return;
        }
        let rx = self.core.spawn_join_group_magnet(trimmed);
        self.set_toast("Connecting to group peers & pulling BitTorrent metadata...", false);
        cx.notify();
        let entity = cx.entity().downgrade();
        cx.spawn(async move |_, cx| {
            if let Ok(res) = rx.await {
                let _ = entity.update(cx, |this, cx| {
                    match res {
                        Ok(msg) => this.set_toast(msg, false),
                        Err(e) => this.set_toast(e, true),
                    }
                    this.refresh();
                    cx.notify();
                });
            }
        })
        .detach();
    }

    pub(crate) fn action_add_group_device(&mut self, group_id: &str, cx: &mut Context<Self>) {
        let rx = self.core.spawn_add_group_device(group_id.to_string());
        self.set_toast("Connecting new device & syncing group pieces...", false);
        cx.notify();
        let entity = cx.entity().downgrade();
        cx.spawn(async move |_, cx| {
            if let Ok(res) = rx.await {
                let _ = entity.update(cx, |this, cx| {
                    match res {
                        Ok(msg) => this.set_toast(msg, false),
                        Err(e) => this.set_toast(e, true),
                    }
                    this.refresh();
                    cx.notify();
                });
            }
        })
        .detach();
    }

    pub(crate) fn action_sync_group(&mut self, group_id: &str, cx: &mut Context<Self>) {
        let rx = self.core.spawn_sync_group(group_id.to_string());
        let entity = cx.entity().downgrade();
        cx.spawn(async move |_, cx| {
            if let Ok(res) = rx.await {
                let _ = entity.update(cx, |this, cx| {
                    match res {
                        Ok(msg) => this.set_toast(msg, false),
                        Err(e) => this.set_toast(e, true),
                    }
                    this.refresh();
                    cx.notify();
                });
            }
        })
        .detach();
    }

    // =========================================================================
    // Unified Sleek macOS Sidebar (adapts cleanly between Simple & Tech modes)
    // =========================================================================

    fn render_sidebar(&self, cx: &mut Context<Self>) -> impl IntoElement {
        let nav_items: Vec<(NavTab, &'static str, String)> = if self.is_tech() {
            vec![
                (NavTab::Buckets, "Files & Buckets", format!("{}", self.status.object_count)),
                (NavTab::Groups, "Swarm Groups", format!("{}", self.groups.len())),
                (
                    NavTab::Hive,
                    "Swarm Colony",
                    format!("{}/{}", self.status.alive_nodes, self.status.total_nodes),
                ),
                (
                    NavTab::Cortex,
                    "AI Cortex",
                    format!("G{}", self.status.cortex.generation),
                ),
                (
                    NavTab::Immune,
                    "Immune Defense",
                    format!("{}", self.status.immune.bit_rot_neutralized),
                ),
                (NavTab::Api, "S3 & REST API", "9000".into()),
                (NavTab::Settings, "Settings", "Pro".into()),
            ]
        } else {
            vec![
                (NavTab::Buckets, "My Files", format!("{}", self.status.object_count)),
                (NavTab::Groups, "Groups & Devices", format!("{}", self.groups.len())),
                (
                    NavTab::Hive,
                    "Live Hive",
                    format!("{}/{}", self.status.alive_nodes, self.status.total_nodes),
                ),
                (NavTab::Settings, "Settings", "Simple".into()),
            ]
        };

        let mut nav_group = div().flex().flex_col().gap(px(2.0));
        for (tab, label, count) in nav_items {
            let active = self.active_tab == tab;
            nav_group = nav_group.child(
                div()
                    .id(SharedString::from(format!("nav-{label}")))
                    .cursor_pointer()
                    .px_3()
                    .py(px(7.0))
                    .rounded(px(8.0))
                    .bg(if active {
                        rgb(SURFACE_RAISED)
                    } else {
                        rgb(SURFACE_SIDEBAR)
                    })
                    .hover(|s| s.bg(rgb(SURFACE_CARD)))
                    .flex()
                    .flex_row()
                    .items_center()
                    .justify_between()
                    .on_click(cx.listener(move |this, _, _, cx| {
                        this.active_tab = tab;
                        this.refresh();
                        cx.notify();
                    }))
                    .child(
                        div()
                            .text_sm()
                            .font_weight(if active {
                                FontWeight::MEDIUM
                            } else {
                                FontWeight::NORMAL
                            })
                            .text_color(rgb(if active { INK_PRIMARY } else { INK_SECONDARY }))
                            .child(label),
                    )
                    .child(
                        div()
                            .text_xs()
                            .text_color(rgb(INK_MUTED))
                            .child(count),
                    ),
            );
        }

        let mut buckets_group = div().flex().flex_col().gap(px(2.0));
        for (idx, b) in self.buckets.iter().enumerate() {
            let active = self.active_tab == NavTab::Buckets && self.selected_bucket == b.name;
            let bname = b.name.clone();
            let obj_count = self.core.object_count(&b.name);
            buckets_group = buckets_group.child(
                div()
                    .id(SharedString::from(format!("sb-bucket-{idx}")))
                    .cursor_pointer()
                    .px_3()
                    .py(px(6.0))
                    .rounded(px(8.0))
                    .bg(if active {
                        rgba(TINT_INDIGO_BG)
                    } else {
                        rgb(SURFACE_SIDEBAR).into()
                    })
                    .hover(|s| s.bg(rgb(SURFACE_CARD)))
                    .flex()
                    .flex_row()
                    .items_center()
                    .justify_between()
                    .on_click(cx.listener(move |this, _, _, cx| {
                        this.selected_bucket = bname.clone();
                        this.active_tab = NavTab::Buckets;
                        this.refresh();
                        cx.notify();
                    }))
                    .child(
                        div()
                            .flex()
                            .flex_row()
                            .items_center()
                            .gap_2()
                            .child(
                                div()
                                    .w(px(6.0))
                                    .h(px(6.0))
                                    .rounded_full()
                                    .bg(rgb(if active { ACCENT_PRIMARY } else { BORDER_STRONG })),
                            )
                            .child(
                                div()
                                    .text_sm()
                                    .font_weight(if active {
                                        FontWeight::MEDIUM
                                    } else {
                                        FontWeight::NORMAL
                                    })
                                    .text_color(rgb(if active { INK_PRIMARY } else { INK_SECONDARY }))
                                    .child(b.name.clone()),
                            ),
                    )
                    .child(
                        div()
                            .text_xs()
                            .text_color(rgb(INK_MUTED))
                            .child(format!("{obj_count}")),
                    ),
            );
        }

        let mode_badge = if self.is_tech() {
            soft_chip("Pro / Tech", TINT_INDIGO_BG, TINT_INDIGO_BD, 0x818cf8)
        } else {
            soft_chip("Simple", TINT_AMBER_BG, TINT_AMBER_BD, SEM_AMBER)
        };

        div()
            .flex()
            .flex_col()
            .justify_between()
            .w(px(248.0))
            .h_full()
            .bg(rgb(SURFACE_SIDEBAR))
            .border_r_1()
            .border_color(rgb(BORDER_SUBTLE))
            .child(
                div()
                    .flex()
                    .flex_col()
                    .flex_1()
                    .min_h_0()
                    .pt(px(42.0))
                    .px_3()
                    .gap_5()
                    // Brand Lockup with Animated Bee Emblem
                    .child(
                        div()
                            .px_2()
                            .flex()
                            .flex_row()
                            .items_center()
                            .justify_between()
                            .child(
                                div()
                                    .flex()
                                    .flex_row()
                                    .items_center()
                                    .gap_2()
                                    .child(render_mini_bee_emblem(self.anim_time()))
                                    .child(
                                        div()
                                            .text_base()
                                            .font_weight(FontWeight::SEMIBOLD)
                                            .text_color(rgb(INK_PRIMARY))
                                            .child("S3-Fly"),
                                    ),
                            )
                            .child(if self.is_tech() {
                                soft_chip(
                                    format!("{:.1} Nines", self.status.durability.durability_nines),
                                    TINT_GREEN_BG,
                                    TINT_GREEN_BD,
                                    SEM_GREEN,
                                )
                            } else {
                                soft_chip("Protected", TINT_GREEN_BG, TINT_GREEN_BD, SEM_GREEN)
                            }),
                    )
                    // Navigation + Buckets/Spaces
                    .child(
                        div()
                            .id("sidebar-scroll")
                            .flex()
                            .flex_col()
                            .flex_1()
                            .overflow_y_scroll()
                            .gap_5()
                            .child(
                                div()
                                    .flex()
                                    .flex_col()
                                    .gap_1()
                                    .child(
                                        div()
                                            .px_3()
                                            .pb_1()
                                            .text_xs()
                                            .font_weight(FontWeight::SEMIBOLD)
                                            .text_color(rgb(INK_MUTED))
                                            .child(if self.is_tech() { "WORKBENCH" } else { "MENU" }),
                                    )
                                    .child(nav_group),
                            )
                            .child(
                                div()
                                    .flex()
                                    .flex_col()
                                    .gap_1()
                                    .child(
                                        div()
                                            .px_3()
                                            .pb_1()
                                            .flex()
                                            .flex_row()
                                            .items_center()
                                            .justify_between()
                                            .child(
                                                div()
                                                    .text_xs()
                                                    .font_weight(FontWeight::SEMIBOLD)
                                                    .text_color(rgb(INK_MUTED))
                                                    .child(if self.is_tech() {
                                                        "S3 BUCKETS"
                                                    } else {
                                                        "SPACES"
                                                    }),
                                            )
                                            .child(
                                                div()
                                                    .id("btn-new-bucket")
                                                    .cursor_pointer()
                                                    .px_2()
                                                    .py(px(1.0))
                                                    .rounded(px(5.0))
                                                    .hover(|s| s.bg(rgb(SURFACE_RAISED)))
                                                    .text_xs()
                                                    .text_color(rgb(INK_SECONDARY))
                                                    .on_click(cx.listener(|this, _, _, cx| {
                                                        this.action_create_bucket(cx);
                                                    }))
                                                    .child("+ New"),
                                            ),
                                    )
                                    .child(buckets_group),
                            ),
                    ),
            )
            // Compact Bottom Mode Switcher & Node Health Strip
            .child(
                div()
                    .id("sidebar-mode-footer")
                    .cursor_pointer()
                    .px_4()
                    .py_3()
                    .border_t_1()
                    .border_color(rgb(BORDER_SUBTLE))
                    .hover(|s| s.bg(rgb(SURFACE_CARD)))
                    .flex()
                    .flex_row()
                    .items_center()
                    .justify_between()
                    .on_click(cx.listener(|this, _, _, cx| {
                        this.toggle_mode(cx);
                    }))
                    .child(
                        div()
                            .flex()
                            .flex_row()
                            .items_center()
                            .gap_2()
                            .child(div().w(px(7.0)).h(px(7.0)).rounded_full().bg(rgb(SEM_GREEN)))
                            .child(
                                div()
                                    .text_xs()
                                    .text_color(rgb(INK_SECONDARY))
                                    .child(if self.is_tech() {
                                        self.core
                                            .endpoint_url
                                            .trim_start_matches("http://")
                                            .to_string()
                                    } else {
                                        "Switch View Mode".to_string()
                                    }),
                            ),
                    )
                    .child(mode_badge),
            )
    }

    // =========================================================================
    // Clean Single-Purpose Top Header (64px)
    // =========================================================================

    fn render_header(&self, cx: &mut Context<Self>) -> impl IntoElement {
        let (title, subtitle) = match self.active_tab {
            NavTab::Buckets => (
                self.selected_bucket.clone(),
                format!(
                    "{} {} · {}",
                    self.objects.len(),
                    if self.is_tech() { "objects" } else { "files" },
                    format_bytes(self.objects.iter().map(|o| o.size).sum())
                ),
            ),
            NavTab::Groups => (
                if self.is_tech() {
                    "Swarm Groups (BitTorrent-S3)".into()
                } else {
                    "Groups & Devices".into()
                },
                if self.is_tech() {
                    format!(
                        "{} groups · content-addressed 16 KiB MetadataTorrents, PEX & bitfields",
                        self.groups.len()
                    )
                } else {
                    format!(
                        "{} private group(s) · invite any device with a single link to sync automatically",
                        self.groups.len()
                    )
                },
            ),
            NavTab::Hive => {
                if self.is_tech() {
                    (
                        "Swarm Colony".into(),
                        format!(
                            "{}/{} hosts online across 5 failure domains",
                            self.status.alive_nodes, self.status.total_nodes
                        ),
                    )
                } else {
                    (
                        "Live Hive".into(),
                        format!(
                            "{} active bee cells keeping your files safe and self-healing",
                            self.status.alive_nodes
                        ),
                    )
                }
            }
            NavTab::Cortex => (
                "AI Cortex".into(),
                format!(
                    "Generation #{} · {:.1}% fitness",
                    self.status.cortex.generation,
                    self.status.cortex.current_fitness * 100.0
                ),
            ),
            NavTab::Immune => (
                "Immune Defense".into(),
                "Byzantine quarantine · T-Cell limiter · Ransomware shield".into(),
            ),
            NavTab::Api => (
                "S3 & REST API".into(),
                format!(
                    "Compatible with AWS CLI, SDKs & curl on {}",
                    self.core.endpoint_url
                ),
            ),
            NavTab::Settings => (
                "Settings".into(),
                if self.is_tech() {
                    "Pro / Tech workbench enabled · S3 engine & organism preferences".into()
                } else {
                    "Simple mode enabled · Switch to Pro / Tech anytime for engineering tools".into()
                },
            ),
        };

        let mut right_actions = div().flex().flex_row().items_center().gap_2();

        match self.active_tab {
            NavTab::Buckets => {
                if self.is_tech() {
                    right_actions = right_actions.child(
                        div()
                            .id("hdr-settings")
                            .cursor_pointer()
                            .px_3()
                            .py(px(6.0))
                            .rounded(px(8.0))
                            .bg(rgb(if self.show_bucket_settings {
                                SURFACE_HOVER
                            } else {
                                SURFACE_CARD
                            }))
                            .hover(|s| s.bg(rgb(SURFACE_RAISED)))
                            .border_1()
                            .border_color(rgb(BORDER_SUBTLE))
                            .text_xs()
                            .font_weight(FontWeight::MEDIUM)
                            .text_color(rgb(INK_SECONDARY))
                            .on_click(cx.listener(|this, _, _, cx| {
                                this.show_bucket_settings = !this.show_bucket_settings;
                                cx.notify();
                            }))
                            .child("Bucket Rules"),
                    );
                }
                right_actions = right_actions.child(
                    div()
                        .id("hdr-upload-primary")
                        .cursor_pointer()
                        .px_4()
                        .py(px(7.0))
                        .rounded(px(8.0))
                        .bg(rgb(ACCENT_PRIMARY))
                        .hover(|s| s.bg(rgb(ACCENT_PRIMARY_HOVER)))
                        .text_xs()
                        .font_weight(FontWeight::SEMIBOLD)
                        .text_color(rgb(INK_PRIMARY))
                        .on_click(cx.listener(|this, _, _, cx| {
                            this.action_pick_and_upload_files(cx);
                        }))
                        .child("↑ Upload Files"),
                );
            }
            NavTab::Groups => {
                right_actions = right_actions
                    .child(
                        div()
                            .id("hdr-join-clip")
                            .cursor_pointer()
                            .px_3()
                            .py(px(6.0))
                            .rounded(px(8.0))
                            .bg(rgb(SURFACE_CARD))
                            .hover(|s| s.bg(rgb(SURFACE_RAISED)))
                            .border_1()
                            .border_color(rgb(BORDER_STRONG))
                            .text_xs()
                            .font_weight(FontWeight::MEDIUM)
                            .text_color(rgb(INK_PRIMARY))
                            .on_click(cx.listener(|this, _, _, cx| {
                                this.action_join_group_from_clipboard(cx);
                            }))
                            .child("Join from Clipboard"),
                    )
                    .child(
                        div()
                            .id("hdr-create-group")
                            .cursor_pointer()
                            .px_4()
                            .py(px(7.0))
                            .rounded(px(8.0))
                            .bg(rgb(ACCENT_PRIMARY))
                            .hover(|s| s.bg(rgb(ACCENT_PRIMARY_HOVER)))
                            .text_xs()
                            .font_weight(FontWeight::SEMIBOLD)
                            .text_color(rgb(INK_PRIMARY))
                            .on_click(cx.listener(|this, _, _, cx| {
                                this.action_create_group(cx);
                            }))
                            .child("+ Create Group"),
                    );
            }
            NavTab::Hive => {
                if self.is_tech() {
                    right_actions = right_actions.child(
                        div()
                            .id("hdr-add-host")
                            .cursor_pointer()
                            .px_4()
                            .py(px(7.0))
                            .rounded(px(8.0))
                            .bg(rgb(ACCENT_PRIMARY))
                            .hover(|s| s.bg(rgb(ACCENT_PRIMARY_HOVER)))
                            .text_xs()
                            .font_weight(FontWeight::SEMIBOLD)
                            .text_color(rgb(INK_PRIMARY))
                            .on_click(cx.listener(|this, _, _, cx| {
                                this.action_hot_add_host(cx);
                            }))
                            .child("+ Add Host"),
                    );
                } else {
                    right_actions = right_actions.child(
                        div()
                            .id("hdr-simple-heal")
                            .cursor_pointer()
                            .px_4()
                            .py(px(7.0))
                            .rounded(px(8.0))
                            .bg(rgb(ACCENT_PRIMARY))
                            .hover(|s| s.bg(rgb(ACCENT_PRIMARY_HOVER)))
                            .text_xs()
                            .font_weight(FontWeight::SEMIBOLD)
                            .text_color(rgb(INK_PRIMARY))
                            .on_click(cx.listener(|this, _, _, cx| {
                                this.action_heal_swarm(cx);
                            }))
                            .child("Check Hive Health"),
                    );
                }
            }
            NavTab::Cortex => {
                right_actions = right_actions.child(
                    div()
                        .id("hdr-evolve")
                        .cursor_pointer()
                        .px_4()
                        .py(px(7.0))
                        .rounded(px(8.0))
                        .bg(rgb(ACCENT_PRIMARY))
                        .hover(|s| s.bg(rgb(ACCENT_PRIMARY_HOVER)))
                        .text_xs()
                        .font_weight(FontWeight::SEMIBOLD)
                        .text_color(rgb(INK_PRIMARY))
                        .on_click(cx.listener(|this, _, _, cx| {
                            this.action_evolve_cortex(cx);
                        }))
                        .child("Evolve DNA"),
                );
            }
            _ => {}
        }

        div()
            .h(px(64.0))
            .px_6()
            .border_b_1()
            .border_color(rgb(BORDER_SUBTLE))
            .bg(rgb(SURFACE_CANVAS))
            .flex()
            .flex_row()
            .items_center()
            .justify_between()
            .child(
                div()
                    .flex()
                    .flex_col()
                    .gap(px(2.0))
                    .child(
                        div()
                            .text_base()
                            .font_weight(FontWeight::SEMIBOLD)
                            .text_color(rgb(INK_PRIMARY))
                            .child(title),
                    )
                    .child(
                        div()
                            .text_xs()
                            .text_color(rgb(INK_MUTED))
                            .child(subtitle),
                    ),
            )
            .child(right_actions)
    }

    // =========================================================================
    // Slim Unobtrusive Status Bar (34px)
    // =========================================================================

    fn render_status_bar(&self) -> impl IntoElement {
        div()
            .h(px(34.0))
            .px_6()
            .bg(rgb(SURFACE_SIDEBAR))
            .border_t_1()
            .border_color(rgb(BORDER_SUBTLE))
            .flex()
            .flex_row()
            .items_center()
            .justify_between()
            .child(
                div()
                    .flex()
                    .flex_row()
                    .items_center()
                    .gap_2()
                    .child(
                        div()
                            .w(px(6.0))
                            .h(px(6.0))
                            .rounded_full()
                            .bg(rgb(if self.toast_is_error {
                                SEM_RED
                            } else {
                                SEM_GREEN
                            })),
                    )
                    .child(
                        div()
                            .text_xs()
                            .text_color(rgb(if self.toast_is_error {
                                SEM_RED
                            } else {
                                INK_SECONDARY
                            }))
                            .child(self.toast_message.clone()),
                    ),
            )
            .child(
                div()
                    .text_xs()
                    .text_color(rgb(INK_MUTED))
                    .child(if self.is_tech() {
                        format!(
                            "p99 {:.2}ms  ·  {} heals  ·  GPUI Metal",
                            self.status.latency.p99_ms, self.status.total_heals
                        )
                    } else {
                        format!(
                            "{} cells online  ·  Encrypted & Self-Healing",
                            self.status.alive_nodes
                        )
                    }),
            )
    }
}

impl Render for S3FlyDesktopApp {
    fn render(&mut self, window: &mut Window, cx: &mut Context<Self>) -> impl IntoElement {
        // Drive smooth vsync-locked Metal GPU animation frames for the living honeycomb & bees!
        window.request_animation_frame();
        cx.on_next_frame(window, |_, _, cx| {
            cx.notify();
        });

        let mut stage = div()
            .id("main-stage-scroll")
            .flex()
            .flex_col()
            .flex_1()
            .min_h_0()
            .overflow_y_scroll()
            .px_6()
            .py_5();

        stage = match self.active_tab {
            NavTab::Buckets => stage.child(self.render_buckets_view(cx)),
            NavTab::Groups => stage.child(self.render_groups_view(cx)),
            NavTab::Hive => stage.child(self.render_hive_view(cx)),
            NavTab::Cortex => stage.child(self.render_cortex_view(cx)),
            NavTab::Immune => stage.child(self.render_immune_view(cx)),
            NavTab::Api => stage.child(self.render_api_view(cx)),
            NavTab::Settings => stage.child(self.render_settings_view(cx)),
        };

        div()
            .flex()
            .flex_row()
            .size_full()
            .bg(rgb(SURFACE_CANVAS))
            .text_color(rgb(INK_PRIMARY))
            .on_drop(cx.listener(|this, paths: &ExternalPaths, _, cx| {
                this.action_upload_paths(paths.paths().to_vec(), cx);
            }))
            .child(self.render_sidebar(cx))
            .child(
                div()
                    .flex()
                    .flex_col()
                    .flex_1()
                    .min_w_0()
                    .h_full()
                    .child(self.render_header(cx))
                    .child(stage)
                    .child(self.render_status_bar()),
            )
    }
}

fn main() {
    tracing_subscriber::fmt()
        .with_env_filter(
            tracing_subscriber::EnvFilter::try_from_default_env()
                .unwrap_or_else(|_| tracing_subscriber::EnvFilter::new("info")),
        )
        .init();

    Application::new().run(|cx: &mut App| {
        cx.activate(true);
        let bounds = Bounds::centered(None, size(px(1240.0), px(800.0)), cx);
        cx.open_window(
            WindowOptions {
                window_bounds: Some(WindowBounds::Windowed(bounds)),
                titlebar: Some(TitlebarOptions {
                    title: Some(SharedString::from("S3-Fly")),
                    appears_transparent: true,
                    traffic_light_position: Some(point(px(16.0), px(16.0))),
                }),
                ..Default::default()
            },
            |_, cx| cx.new(S3FlyDesktopApp::new),
        )
        .expect("failed to open S3-Fly GPUI window");
    });
}
