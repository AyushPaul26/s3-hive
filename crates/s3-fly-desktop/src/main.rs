mod hive_canvas;
mod icons_3d;
mod state;
mod theme;
mod views;

use crate::hive_canvas::HiveCellSnapshot;
use crate::icons_3d::{render_3d_hive_cube, render_top_aurora_wash};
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
            toast_message: "Your 3D hive is online and protecting every file".to_string(),
            toast_is_error: false,
            share_link: None,
            anim_start: Instant::now(),
            burst_until: Some(Instant::now() + Duration::from_secs(3)),
        };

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
            UserMode::Simple => "Switched to Simple mode — clean personal cloud drive",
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
    // Non-Blocking File & Transfer Actions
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
            format!("Copied 5-min signed download URL for '{key}'")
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

    pub(crate) fn action_create_bucket(&mut self, cx: &mut Context<Self>) {
        match self.core.create_next_bucket() {
            Ok(name) => {
                self.selected_bucket = name.clone();
                self.active_tab = NavTab::Buckets;
                self.set_toast(
                    if self.is_tech() {
                        format!("Created S3 bucket '{name}'")
                    } else {
                        format!("Created new space '{name}'")
                    },
                    false,
                );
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

    pub(crate) fn action_revive_all_and_heal(&mut self, cx: &mut Context<Self>) {
        match self.core.revive_all_offline_nodes() {
            Ok(msg) => self.set_toast(msg, false),
            Err(e) => self.set_toast(e, true),
        }
        self.refresh();
        self.action_heal_swarm(cx);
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
    // Apple Arcade–Style Floating Frosted Glass Top Bar + 3D Cube Brand Lockup
    // =========================================================================

    fn render_top_chrome(&self, cx: &mut Context<Self>) -> impl IntoElement {
        let tabs: Vec<(NavTab, &'static str)> = if self.is_tech() {
            vec![
                (NavTab::Buckets, "Files"),
                (NavTab::Groups, "Groups"),
                (NavTab::Hive, "Hive 3D"),
                (NavTab::Cortex, "Cortex"),
                (NavTab::Immune, "Immune"),
                (NavTab::Api, "API"),
                (NavTab::Settings, "Settings"),
            ]
        } else {
            vec![
                (NavTab::Buckets, "Files"),
                (NavTab::Groups, "Groups"),
                (NavTab::Hive, "Hive 3D"),
                (NavTab::Settings, "Settings"),
            ]
        };

        // Centered Apple Arcade–inspired Floating Translucent Glass Pill
        let mut glass_pill = div()
            .flex()
            .flex_row()
            .items_center()
            .gap(px(4.0))
            .p(px(4.0))
            .rounded_full()
            .bg(rgba(GLASS_NAV_BG))
            .border_1()
            .border_color(rgba(RIM_MEDIUM))
            .shadow(float_shadows())
            .flex_shrink_0();

        for (tab, label) in tabs {
            let active = self.active_tab == tab;
            glass_pill = glass_pill.child(
                div()
                    .id(SharedString::from(format!("pill-nav-{label}")))
                    .cursor_pointer()
                    .px(px(14.0))
                    .py(px(6.0))
                    .rounded_full()
                    .bg(if active {
                        rgba(GLASS_ACTIVE_PILL)
                    } else {
                        rgba(0x00000000)
                    })
                    .hover(|s| s.bg(rgba(GLASS_BTN_HOVER)))
                    .text_xs()
                    .whitespace_nowrap()
                    .font_weight(if active {
                        FontWeight::SEMIBOLD
                    } else {
                        FontWeight::MEDIUM
                    })
                    .text_color(rgb(if active { INK_PRIMARY } else { INK_SECONDARY }))
                    .on_click(cx.listener(move |this, _, _, cx| {
                        this.active_tab = tab;
                        this.refresh();
                        cx.notify();
                    }))
                    .child(label),
            );
        }

        // Right-side Quick Mode Pill + Contextual Primary Action (JetBrains Electric Blue)
        let mut right = div().flex().flex_row().items_center().gap_2().flex_shrink_0();

        right = right.child(
            div()
                .id("top-mode-pill")
                .cursor_pointer()
                .on_click(cx.listener(|this, _, _, cx| {
                    this.toggle_mode(cx);
                }))
                .child(if self.is_tech() {
                    soft_chip("Pro Mode", TINT_BLUE_BG, TINT_BLUE_BD, ACCENT_BLUE)
                } else {
                    soft_chip("Simple", TINT_GOLD_BG, TINT_GOLD_BD, ACCENT_HONEY)
                }),
        );

        match self.active_tab {
            NavTab::Buckets => {
                right = right.child(
                    div()
                        .id("top-upload-cta")
                        .cursor_pointer()
                        .px(px(14.0))
                        .py(px(7.0))
                        .rounded(px(9.0))
                        .bg(rgb(ACCENT_BLUE))
                        .hover(|s| s.bg(rgb(ACCENT_BLUE_HOVER)))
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
                right = right.child(
                    div()
                        .id("top-new-group-cta")
                        .cursor_pointer()
                        .px(px(14.0))
                        .py(px(7.0))
                        .rounded(px(9.0))
                        .bg(rgb(ACCENT_BLUE))
                        .hover(|s| s.bg(rgb(ACCENT_BLUE_HOVER)))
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
                    right = right.child(
                        div()
                            .id("top-add-host-cta")
                            .cursor_pointer()
                            .px(px(14.0))
                            .py(px(7.0))
                            .rounded(px(9.0))
                            .bg(rgb(ACCENT_BLUE))
                            .hover(|s| s.bg(rgb(ACCENT_BLUE_HOVER)))
                            .text_xs()
                            .font_weight(FontWeight::SEMIBOLD)
                            .text_color(rgb(INK_PRIMARY))
                            .on_click(cx.listener(|this, _, _, cx| {
                                this.action_hot_add_host(cx);
                            }))
                            .child("+ Add Host"),
                    );
                } else {
                    right = right.child(
                        div()
                            .id("top-heal-cta")
                            .cursor_pointer()
                            .px(px(14.0))
                            .py(px(7.0))
                            .rounded(px(9.0))
                            .bg(rgb(ACCENT_BLUE))
                            .hover(|s| s.bg(rgb(ACCENT_BLUE_HOVER)))
                            .text_xs()
                            .font_weight(FontWeight::SEMIBOLD)
                            .text_color(rgb(INK_PRIMARY))
                            .on_click(cx.listener(|this, _, _, cx| {
                                this.action_heal_swarm(cx);
                            }))
                            .child("Heal Hive"),
                    );
                }
            }
            NavTab::Cortex => {
                right = right.child(
                    div()
                        .id("top-evolve-cta")
                        .cursor_pointer()
                        .px(px(14.0))
                        .py(px(7.0))
                        .rounded(px(9.0))
                        .bg(rgb(ACCENT_BLUE))
                        .hover(|s| s.bg(rgb(ACCENT_BLUE_HOVER)))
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
            .relative()
            .w_full()
            .h(px(64.0))
            .flex_shrink_0()
            .bg(rgb(SURFACE_RAIL))
            .border_b_1()
            .border_color(rgba(RIM_SUBTLE))
            .overflow_hidden()
            // Subtle atmospheric velvet aurora painted behind the unified chrome
            .child(
                div()
                    .absolute()
                    .inset_0()
                    .child(render_top_aurora_wash(self.anim_time())),
            )
            // Interactive foreground row
            .child(
                div()
                    .relative()
                    .size_full()
                    .pl(px(82.0)) // Clean clearance for native macOS traffic lights!
                    .pr_5()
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
                            .flex_shrink_0()
                            .child(render_3d_hive_cube(self.anim_time()))
                            .child(
                                div()
                                    .flex()
                                    .flex_col()
                                    .child(
                                        div()
                                            .text_sm()
                                            .font_weight(FontWeight::BOLD)
                                            .text_color(rgb(INK_PRIMARY))
                                            .child("S3-Fly"),
                                    )
                                    .child(
                                        div()
                                            .text_xs()
                                            .text_color(rgb(INK_MUTED))
                                            .child(if self.is_tech() {
                                                "Bio-S3 Swarm"
                                            } else {
                                                "Hive Drive"
                                            }),
                                    ),
                            ),
                    )
                    .child(glass_pill)
                    .child(right),
            )
    }

    // =========================================================================
    // MongoDB Compass × JetBrains Toolbox Left Rail (Spaces, Groups & Alert Card)
    // =========================================================================

    fn render_left_rail(&self, cx: &mut Context<Self>) -> impl IntoElement {
        let mut spaces_list = div().flex().flex_col().gap(px(3.0));
        for (idx, b) in self.buckets.iter().enumerate() {
            let active = self.active_tab == NavTab::Buckets && self.selected_bucket == b.name;
            let bname = b.name.clone();
            let count = self.core.object_count(&b.name);

            spaces_list = spaces_list.child(
                div()
                    .id(SharedString::from(format!("rail-space-{idx}")))
                    .cursor_pointer()
                    .px_3()
                    .py(px(7.0))
                    .rounded(px(9.0))
                    .bg(if active {
                        rgba(TINT_BLUE_BG)
                    } else {
                        rgba(0x00000000)
                    })
                    .hover(|s| s.bg(rgba(GLASS_BTN_BG)))
                    .border_1()
                    .border_color(if active {
                        rgba(TINT_BLUE_BD)
                    } else {
                        rgba(0x00000000)
                    })
                    .flex()
                    .flex_row()
                    .items_center()
                    .justify_between()
                    .flex_shrink_0()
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
                            .flex_1()
                            .min_w_0()
                            .child(
                                div()
                                    .w(px(7.0))
                                    .h(px(7.0))
                                    .rounded(px(3.0))
                                    .bg(rgb(if active { ACCENT_BLUE } else { INK_MUTED }))
                                    .flex_shrink_0(),
                            )
                            .child(
                                div()
                                    .flex_1()
                                    .min_w_0()
                                    .truncate()
                                    .text_sm()
                                    .font_weight(if active {
                                        FontWeight::SEMIBOLD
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
                            .flex_shrink_0()
                            .child(format!("{count}")),
                    ),
            );
        }

        let mut groups_list = div().flex().flex_col().gap(px(3.0));
        for (idx, ov) in self.groups.iter().enumerate() {
            let active = self.active_tab == NavTab::Groups;
            let primary_bucket = ov.group.buckets.first().cloned();
            groups_list = groups_list.child(
                div()
                    .id(SharedString::from(format!("rail-grp-{idx}")))
                    .cursor_pointer()
                    .px_3()
                    .py(px(7.0))
                    .rounded(px(9.0))
                    .hover(|s| s.bg(rgba(GLASS_BTN_BG)))
                    .flex()
                    .flex_row()
                    .items_center()
                    .justify_between()
                    .flex_shrink_0()
                    .on_click(cx.listener(move |this, _, _, cx| {
                        if let Some(b) = &primary_bucket {
                            this.selected_bucket = b.clone();
                        }
                        this.active_tab = NavTab::Groups;
                        this.refresh();
                        cx.notify();
                    }))
                    .child(
                        div()
                            .flex()
                            .flex_row()
                            .items_center()
                            .gap_2()
                            .flex_1()
                            .min_w_0()
                            .child(
                                div()
                                    .w(px(7.0))
                                    .h(px(7.0))
                                    .rounded_full()
                                    .bg(rgb(ACCENT_HONEY))
                                    .flex_shrink_0(),
                            )
                            .child(
                                div()
                                    .flex_1()
                                    .min_w_0()
                                    .truncate()
                                    .text_sm()
                                    .text_color(rgb(if active { INK_PRIMARY } else { INK_SECONDARY }))
                                    .child(ov.group.name.clone()),
                            ),
                    )
                    .child(
                        div()
                            .text_xs()
                            .text_color(rgb(INK_MUTED))
                            .flex_shrink_0()
                            .child(format!("{}d", ov.group.devices.len())),
                    ),
            );
        }

        // JetBrains Toolbox–inspired bottom status / amber alert banner
        let offline = self.status.total_nodes.saturating_sub(self.status.alive_nodes);
        let bottom_card = if offline > 0 {
            div()
                .m_3()
                .p_3()
                .rounded(px(12.0))
                .bg(rgba(TINT_GOLD_BG))
                .border_1()
                .border_color(rgba(TINT_GOLD_BD))
                .flex()
                .flex_col()
                .gap_2()
                .child(
                    div()
                        .text_xs()
                        .font_weight(FontWeight::SEMIBOLD)
                        .text_color(rgb(ACCENT_HONEY))
                        .child(format!("{offline} hive cell(s) offline")),
                )
                .child(
                    div()
                        .text_xs()
                        .text_color(rgb(INK_SECONDARY))
                        .child("Your files remain protected. Restore full 10-cell redundancy:"),
                )
                .child(
                    div()
                        .id("rail-revive-all")
                        .cursor_pointer()
                        .px_3()
                        .py(px(6.0))
                        .rounded(px(7.0))
                        .bg(rgb(ACCENT_BLUE))
                        .hover(|s| s.bg(rgb(ACCENT_BLUE_HOVER)))
                        .flex()
                        .justify_center()
                        .text_xs()
                        .font_weight(FontWeight::SEMIBOLD)
                        .text_color(rgb(INK_PRIMARY))
                        .on_click(cx.listener(|this, _, _, cx| {
                            this.action_revive_all_and_heal(cx);
                        }))
                        .child("Revive & Heal All"),
                )
        } else {
            div()
                .m_3()
                .p_3()
                .rounded(px(12.0))
                .bg(rgb(SURFACE_CARD))
                .border_1()
                .border_color(rgba(RIM_SUBTLE))
                .flex()
                .flex_col()
                .gap(px(4.0))
                .child(
                    div()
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
                                .child(div().w(px(7.0)).h(px(7.0)).rounded_full().bg(rgb(ACCENT_EMERALD)))
                                .child(
                                    div()
                                        .text_xs()
                                        .font_weight(FontWeight::SEMIBOLD)
                                        .text_color(rgb(INK_PRIMARY))
                                        .child(format!(
                                            "{}/{} Cells Online",
                                            self.status.alive_nodes, self.status.total_nodes
                                        )),
                                ),
                        )
                        .child(
                            div()
                                .text_xs()
                                .font_weight(FontWeight::SEMIBOLD)
                                .text_color(rgb(ACCENT_EMERALD))
                                .child(if self.is_tech() {
                                    format!("{:.1}x9", self.status.durability.durability_nines)
                                } else {
                                    "Safe".to_string()
                                }),
                        ),
                )
                .child(
                    div()
                        .text_xs()
                        .text_color(rgb(INK_MUTED))
                        .child(if self.is_tech() {
                            format!(
                                "{} · {}",
                                self.status.durability.profile.label(),
                                self.core.endpoint_url.trim_start_matches("http://")
                            )
                        } else {
                            "Encrypted · Self-Healing".to_string()
                        }),
                )
        };

        div()
            .flex()
            .flex_col()
            .justify_between()
            .w(px(232.0))
            .h_full()
            .flex_shrink_0()
            .bg(rgb(SURFACE_RAIL))
            .border_r_1()
            .border_color(rgba(RIM_SUBTLE))
            .child(
                div()
                    .id("left-rail-scroll")
                    .flex()
                    .flex_col()
                    .flex_1()
                    .min_h_0()
                    .overflow_y_scroll()
                    .p_3()
                    .gap_5()
                    .child(
                        div()
                            .flex()
                            .flex_col()
                            .flex_shrink_0()
                            .gap_1()
                            .child(
                                div()
                                    .px_2()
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
                                            .id("rail-new-space")
                                            .cursor_pointer()
                                            .px_2()
                                            .py(px(2.0))
                                            .rounded(px(6.0))
                                            .hover(|s| s.bg(rgba(GLASS_BTN_HOVER)))
                                            .text_xs()
                                            .text_color(rgb(ACCENT_BLUE))
                                            .on_click(cx.listener(|this, _, _, cx| {
                                                this.action_create_bucket(cx);
                                            }))
                                            .child("+ New"),
                                    ),
                            )
                            .child(spaces_list),
                    )
                    .child(
                        div()
                            .flex()
                            .flex_col()
                            .flex_shrink_0()
                            .gap_1()
                            .child(
                                div()
                                    .px_2()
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
                                            .child("SWARM GROUPS"),
                                    )
                                    .child(
                                        div()
                                            .id("rail-new-grp")
                                            .cursor_pointer()
                                            .px_2()
                                            .py(px(2.0))
                                            .rounded(px(6.0))
                                            .hover(|s| s.bg(rgba(GLASS_BTN_HOVER)))
                                            .text_xs()
                                            .text_color(rgb(ACCENT_HONEY))
                                            .on_click(cx.listener(|this, _, _, cx| {
                                                this.action_create_group(cx);
                                            }))
                                            .child("+ New"),
                                    ),
                            )
                            .child(groups_list),
                    ),
            )
            .child(bottom_card.flex_shrink_0())
    }

    fn render_status_bar(&self) -> impl IntoElement {
        div()
            .h(px(34.0))
            .flex_shrink_0()
            .px_6()
            .bg(rgb(VOID_BASE))
            .border_t_1()
            .border_color(rgba(RIM_SUBTLE))
            .flex()
            .flex_row()
            .items_center()
            .justify_between()
            .gap_4()
            .child(
                div()
                    .flex()
                    .flex_row()
                    .items_center()
                    .gap_2()
                    .flex_1()
                    .min_w_0()
                    .child(
                        div()
                            .w(px(6.0))
                            .h(px(6.0))
                            .rounded_full()
                            .flex_shrink_0()
                            .bg(rgb(if self.toast_is_error {
                                ACCENT_ROSE
                            } else {
                                ACCENT_EMERALD
                            })),
                    )
                    .child(
                        div()
                            .flex_1()
                            .min_w_0()
                            .truncate()
                            .text_xs()
                            .text_color(rgb(if self.toast_is_error {
                                ACCENT_ROSE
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
                    .whitespace_nowrap()
                    .flex_shrink_0()
                    .child(if self.is_tech() {
                        format!(
                            "p99 {:.2}ms  ·  {} heals  ·  Metal 3D",
                            self.status.latency.p99_ms, self.status.total_heals
                        )
                    } else {
                        "Aero Hive 3D  ·  Encrypted & Self-Healing".to_string()
                    }),
            )
    }
}

impl Render for S3FlyDesktopApp {
    fn render(&mut self, window: &mut Window, cx: &mut Context<Self>) -> impl IntoElement {
        window.request_animation_frame();
        cx.on_next_frame(window, |_, _, cx| {
            cx.notify();
        });

        let inner_content = div().w_full().flex().flex_col().flex_shrink_0().pb_10();
        let inner_content = match self.active_tab {
            NavTab::Buckets => inner_content.child(self.render_buckets_view(cx)),
            NavTab::Groups => inner_content.child(self.render_groups_view(cx)),
            NavTab::Hive => inner_content.child(self.render_hive_view(cx)),
            NavTab::Cortex => inner_content.child(self.render_cortex_view(cx)),
            NavTab::Immune => inner_content.child(self.render_immune_view(cx)),
            NavTab::Api => inner_content.child(self.render_api_view(cx)),
            NavTab::Settings => inner_content.child(self.render_settings_view(cx)),
        };

        let stage = div()
            .id(SharedString::from(format!(
                "main-stage-scroll-{:?}",
                self.active_tab
            )))
            .flex()
            .flex_col()
            .flex_1()
            .min_w_0()
            .min_h_0()
            .overflow_y_scroll()
            .px_7()
            .py_6()
            .child(inner_content);

        div()
            .flex()
            .flex_col()
            .size_full()
            .bg(rgb(SURFACE_CANVAS))
            .text_color(rgb(INK_PRIMARY))
            .on_drop(cx.listener(|this, paths: &ExternalPaths, _, cx| {
                this.action_upload_paths(paths.paths().to_vec(), cx);
            }))
            // Top Unified Velvet Aurora Chrome + Floating Apple-Style Glass Navigation Pill
            .child(self.render_top_chrome(cx))
            // Main Body: Compass/Toolbox Left Rail + Spacious Stage
            .child(
                div()
                    .flex()
                    .flex_row()
                    .flex_1()
                    .min_w_0()
                    .min_h_0()
                    .child(self.render_left_rail(cx))
                    .child(
                        div()
                            .flex()
                            .flex_col()
                            .flex_1()
                            .min_w_0()
                            .min_h_0()
                            .child(stage)
                            .child(self.render_status_bar()),
                    ),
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
        let bounds = Bounds::centered(None, size(px(1280.0), px(820.0)), cx);
        cx.open_window(
            WindowOptions {
                window_bounds: Some(WindowBounds::Windowed(bounds)),
                titlebar: Some(TitlebarOptions {
                    title: Some(SharedString::from("S3-Fly")),
                    appears_transparent: true,
                    traffic_light_position: Some(point(px(16.0), px(22.0))),
                }),
                ..Default::default()
            },
            |_, cx| cx.new(S3FlyDesktopApp::new),
        )
        .expect("failed to open S3-Fly GPUI window");
    });
}
