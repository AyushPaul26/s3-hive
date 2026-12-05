mod state;
mod theme;
mod views;

use crate::state::DesktopCore;
use crate::theme::*;
use gpui::{
    div, prelude::*, px, rgb, size, App, Application, Bounds, Context, FontWeight, SharedString,
    Window, WindowBounds, WindowOptions,
};
use s3_fly_core::{BucketConfig, NodeInfo, NodeState, ObjectMetadata, OrganismEvent, OrganismEventKind};
use s3_fly_swarm::OrganismStatus;
use std::time::Duration;

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum NavTab {
    Buckets,
    Hive,
    Cortex,
    Immune,
    Api,
}

pub struct S3FlyDesktopApp {
    pub core: DesktopCore,
    pub active_tab: NavTab,
    pub selected_bucket: String,
    pub status: OrganismStatus,
    pub nodes: Vec<NodeInfo>,
    pub buckets: Vec<BucketConfig>,
    pub objects: Vec<ObjectMetadata>,
    pub events: Vec<OrganismEvent>,
    pub banner_message: String,
    pub last_presigned_url: Option<String>,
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

        let endpoint = core.endpoint_url.clone();
        let app = Self {
            core,
            active_tab: NavTab::Buckets,
            selected_bucket,
            status,
            nodes,
            buckets,
            objects,
            events,
            banner_message: format!(
                "Organism online on {endpoint} — 100% pure Rust + GPUI Metal GPU rendering (Discord Project Phoenix architecture)"
            ),
            last_presigned_url: None,
        };

        // Live 1.5s background telemetry refresh timer on GPUI UI thread
        let entity = cx.entity().downgrade();
        cx.spawn(async move |_, cx| loop {
            cx.background_executor().timer(Duration::from_millis(1500)).await;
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
        self.events = events;
    }

    pub(crate) fn action_create_bucket(&mut self, cx: &mut Context<Self>) {
        match self.core.create_next_bucket() {
            Ok(name) => {
                self.selected_bucket = name.clone();
                self.banner_message = format!("Created bucket '{name}' with active Cortex RS profile");
            }
            Err(e) => self.banner_message = format!("Error: {e}"),
        }
        self.refresh();
        cx.notify();
    }

    pub(crate) fn action_upload_object(&mut self, bucket: &str, cx: &mut Context<Self>) {
        match self.core.upload_demo_object(bucket) {
            Ok(msg) => self.banner_message = msg,
            Err(e) => self.banner_message = format!("Upload failed: {e}"),
        }
        self.refresh();
        cx.notify();
    }

    pub(crate) fn action_read_object(&mut self, bucket: &str, key: &str, cx: &mut Context<Self>) {
        match self.core.read_and_verify_object(bucket, key) {
            Ok(msg) => self.banner_message = msg,
            Err(e) => self.banner_message = format!("Read error: {e}"),
        }
        self.refresh();
        cx.notify();
    }

    pub(crate) fn action_hedged_burst(&mut self, bucket: &str, cx: &mut Context<Self>) {
        match self.core.run_hedged_read_burst(bucket) {
            Ok(msg) => self.banner_message = msg,
            Err(e) => self.banner_message = format!("Burst error: {e}"),
        }
        self.refresh();
        cx.notify();
    }

    pub(crate) fn action_delete_object(&mut self, bucket: &str, key: &str, cx: &mut Context<Self>) {
        match self.core.delete_object(bucket, key) {
            Ok(msg) => self.banner_message = msg,
            Err(e) => self.banner_message = format!("Delete error: {e}"),
        }
        self.refresh();
        cx.notify();
    }

    pub(crate) fn action_toggle_versioning(&mut self, bucket: &str, cx: &mut Context<Self>) {
        match self.core.toggle_versioning(bucket) {
            Ok(msg) => self.banner_message = msg,
            Err(e) => self.banner_message = format!("Error: {e}"),
        }
        self.refresh();
        cx.notify();
    }

    pub(crate) fn action_toggle_encryption(&mut self, bucket: &str, cx: &mut Context<Self>) {
        match self.core.toggle_encryption(bucket) {
            Ok(msg) => self.banner_message = msg,
            Err(e) => self.banner_message = format!("Error: {e}"),
        }
        self.refresh();
        cx.notify();
    }

    pub(crate) fn action_presign(&mut self, bucket: &str, key: &str, cx: &mut Context<Self>) {
        let url = self.core.presign_object(bucket, key);
        self.last_presigned_url = Some(url);
        self.banner_message = format!("Generated AWS SigV4 presigned URL for {bucket}/{key}");
        cx.notify();
    }

    pub(crate) fn action_hot_add_host(&mut self, cx: &mut Context<Self>) {
        match self.core.hot_add_host() {
            Ok(msg) => self.banner_message = msg,
            Err(e) => self.banner_message = format!("Join failed: {e}"),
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
            Ok(msg) => self.banner_message = msg,
            Err(e) => self.banner_message = format!("Chaos error: {e}"),
        }
        self.refresh();
        cx.notify();
    }

    pub(crate) fn action_inject_bit_rot(&mut self, cx: &mut Context<Self>) {
        match self.core.inject_bit_rot() {
            Ok(msg) => self.banner_message = msg,
            Err(e) => self.banner_message = format!("Bit-rot error: {e}"),
        }
        self.refresh();
        cx.notify();
    }

    pub(crate) fn action_heal_swarm(&mut self, cx: &mut Context<Self>) {
        match self.core.heal_swarm() {
            Ok(msg) => self.banner_message = msg,
            Err(e) => self.banner_message = format!("Heal error: {e}"),
        }
        self.refresh();
        cx.notify();
    }

    pub(crate) fn action_evolve_cortex(&mut self, cx: &mut Context<Self>) {
        self.banner_message = self.core.evolve_cortex();
        self.refresh();
        cx.notify();
    }

    pub(crate) fn action_simulate_ransomware(&mut self, bucket: &str, cx: &mut Context<Self>) {
        self.banner_message = self.core.simulate_ransomware_burst(bucket);
        self.refresh();
        cx.notify();
    }

    /// Far-Left Discord-Style Server/Organism Rail (72px)
    fn render_rail(&self, cx: &mut Context<Self>) -> impl IntoElement {
        let items = [
            (NavTab::Buckets, "S3", "Buckets", BLURPLE),
            (NavTab::Hive, "HIVE", "Swarm", GREEN),
            (NavTab::Cortex, "AI", "Cortex", PURPLE),
            (NavTab::Immune, "SEC", "Immune", RED),
            (NavTab::Api, "API", "REST", CYAN),
        ];

        let mut rail = div()
            .flex()
            .flex_col()
            .items_center()
            .w(px(72.0))
            .h_full()
            .py_3()
            .gap_3()
            .bg(rgb(BG_RAIL))
            .border_r_1()
            .border_color(rgb(BORDER))
            .child(
                div()
                    .w(px(48.0))
                    .h(px(48.0))
                    .rounded(px(16.0))
                    .bg(rgb(BLURPLE))
                    .flex()
                    .items_center()
                    .justify_center()
                    .text_sm()
                    .font_weight(FontWeight::EXTRA_BOLD)
                    .text_color(rgb(TEXT_PRIMARY))
                    .child("FLY"),
            )
            .child(div().w(px(32.0)).h(px(2.0)).rounded_full().bg(rgb(BG_ELEVATED)));

        for (tab, short, _title, accent) in items {
            let active = self.active_tab == tab;
            rail = rail.child(
                div()
                    .flex()
                    .flex_row()
                    .items_center()
                    .w_full()
                    .justify_center()
                    .relative()
                    .child(
                        div()
                            .id(SharedString::from(format!("rail-{short}")))
                            .cursor_pointer()
                            .w(px(48.0))
                            .h(px(48.0))
                            .rounded(px(if active { 14.0 } else { 24.0 }))
                            .bg(rgb(if active { accent } else { BG_SIDEBAR }))
                            .hover(|s| s.bg(rgb(accent)))
                            .flex()
                            .items_center()
                            .justify_center()
                            .text_xs()
                            .font_weight(FontWeight::BOLD)
                            .text_color(rgb(TEXT_PRIMARY))
                            .on_click(cx.listener(move |this, _, _, cx| {
                                this.active_tab = tab;
                                this.refresh();
                                cx.notify();
                            }))
                            .child(short),
                    ),
            );
        }

        rail
    }

    /// Middle Discord-Style Channel/Bucket Sidebar (240px)
    fn render_sidebar(&self, cx: &mut Context<Self>) -> impl IntoElement {
        let mut bucket_list = div().flex().flex_col().gap_1().w_full();
        for (idx, b) in self.buckets.iter().enumerate() {
            let active = self.selected_bucket == b.name && self.active_tab == NavTab::Buckets;
            let bname = b.name.clone();
            bucket_list = bucket_list.child(
                div()
                    .id(SharedString::from(format!("sb-bucket-{idx}")))
                    .cursor_pointer()
                    .px_2()
                    .py(px(6.0))
                    .rounded_md()
                    .bg(rgb(if active { BG_HOVER } else { BG_SIDEBAR }))
                    .hover(|s| s.bg(rgb(BG_ELEVATED)))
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
                            .text_sm()
                            .font_weight(if active {
                                FontWeight::SEMIBOLD
                            } else {
                                FontWeight::NORMAL
                            })
                            .text_color(rgb(if active { TEXT_PRIMARY } else { TEXT_SECONDARY }))
                            .child(format!("# {}", b.name)),
                    )
                    .child(
                        div()
                            .text_xs()
                            .text_color(rgb(TEXT_MUTED))
                            .child(b.erasure_profile.label()),
                    ),
            );
        }

        div()
            .flex()
            .flex_col()
            .justify_between()
            .w(px(244.0))
            .h_full()
            .bg(rgb(BG_SIDEBAR))
            .border_r_1()
            .border_color(rgb(BORDER))
            .child(
                // Top Hive Header + Buckets + Quick Actions
                div()
                    .flex()
                    .flex_col()
                    .flex_1()
                    .min_h_0()
                    .child(
                        div()
                            .h(px(48.0))
                            .px_4()
                            .border_b_1()
                            .border_color(rgb(BORDER))
                            .flex()
                            .flex_row()
                            .items_center()
                            .justify_between()
                            .child(
                                div()
                                    .text_sm()
                                    .font_weight(FontWeight::BOLD)
                                    .text_color(rgb(TEXT_PRIMARY))
                                    .child("S3-Fly Organism"),
                            )
                            .child(pill("GPUI", BLURPLE, TEXT_PRIMARY)),
                    )
                    .child(
                        div()
                            .id("sidebar-scroll")
                            .flex()
                            .flex_col()
                            .flex_1()
                            .overflow_y_scroll()
                            .p_3()
                            .gap_4()
                            .child(
                                div()
                                    .flex()
                                    .flex_col()
                                    .gap_2()
                                    .child(
                                        div()
                                            .flex()
                                            .flex_row()
                                            .items_center()
                                            .justify_between()
                                            .child(
                                                div()
                                                    .text_xs()
                                                    .font_weight(FontWeight::BOLD)
                                                    .text_color(rgb(TEXT_MUTED))
                                                    .child("S3 BUCKETS"),
                                            )
                                            .child(
                                                div()
                                                    .id("btn-new-bucket")
                                                    .cursor_pointer()
                                                    .px_2()
                                                    .py(px(1.0))
                                                    .rounded_sm()
                                                    .bg(rgb(BG_ELEVATED))
                                                    .hover(|s| s.bg(rgb(BLURPLE)))
                                                    .text_xs()
                                                    .text_color(rgb(TEXT_PRIMARY))
                                                    .on_click(cx.listener(|this, _, _, cx| {
                                                        this.action_create_bucket(cx);
                                                    }))
                                                    .child("+ New"),
                                            ),
                                    )
                                    .child(bucket_list),
                            )
                            .child(
                                div()
                                    .flex()
                                    .flex_col()
                                    .gap_2()
                                    .child(
                                        div()
                                            .text_xs()
                                            .font_weight(FontWeight::BOLD)
                                            .text_color(rgb(TEXT_MUTED))
                                            .child("ORGANISM CONTROLS"),
                                    )
                                    .child(
                                        div()
                                            .id("sb-add-host")
                                            .cursor_pointer()
                                            .px_2()
                                            .py(px(6.0))
                                            .rounded_md()
                                            .bg(rgb(BG_CARD))
                                            .hover(|s| s.bg(rgb(BG_HOVER)))
                                            .text_xs()
                                            .text_color(rgb(TEXT_PRIMARY))
                                            .on_click(cx.listener(|this, _, _, cx| {
                                                this.action_hot_add_host(cx);
                                            }))
                                            .child("+ Join New Host to Hive"),
                                    )
                                    .child(
                                        div()
                                            .id("sb-heal")
                                            .cursor_pointer()
                                            .px_2()
                                            .py(px(6.0))
                                            .rounded_md()
                                            .bg(rgb(BG_CARD))
                                            .hover(|s| s.bg(rgb(GREEN)))
                                            .text_xs()
                                            .text_color(rgb(TEXT_PRIMARY))
                                            .on_click(cx.listener(|this, _, _, cx| {
                                                this.action_heal_swarm(cx);
                                            }))
                                            .child("Run Macrophage Self-Heal"),
                                    )
                                    .child(
                                        div()
                                            .id("sb-evolve")
                                            .cursor_pointer()
                                            .px_2()
                                            .py(px(6.0))
                                            .rounded_md()
                                            .bg(rgb(BG_CARD))
                                            .hover(|s| s.bg(rgb(PURPLE)))
                                            .text_xs()
                                            .text_color(rgb(TEXT_PRIMARY))
                                            .on_click(cx.listener(|this, _, _, cx| {
                                                this.action_evolve_cortex(cx);
                                            }))
                                            .child("Evolve AI Cortex DNA"),
                                    ),
                            ),
                    ),
            )
            .child(
                // Discord-style bottom-left node identity card
                div()
                    .p_3()
                    .bg(rgb(BG_CARD))
                    .border_t_1()
                    .border_color(rgb(BORDER))
                    .flex()
                    .flex_col()
                    .gap(px(3.0))
                    .child(
                        div()
                            .flex()
                            .flex_row()
                            .items_center()
                            .gap_2()
                            .child(div().w(px(8.0)).h(px(8.0)).rounded_full().bg(rgb(GREEN)))
                            .child(
                                div()
                                    .text_xs()
                                    .font_weight(FontWeight::BOLD)
                                    .text_color(rgb(TEXT_PRIMARY))
                                    .child(self.status.local_node_id.clone()),
                            ),
                    )
                    .child(
                        div()
                            .text_xs()
                            .text_color(rgb(TEXT_MUTED))
                            .child(self.core.endpoint_url.clone()),
                    ),
            )
    }

    /// Bottom Live Biological Activity Feed
    fn render_event_strip(&self) -> impl IntoElement {
        let mut feed = div()
            .flex()
            .flex_col()
            .h(px(148.0))
            .bg(rgb(BG_CARD))
            .border_t_1()
            .border_color(rgb(BORDER))
            .px_4()
            .py_2()
            .gap_1()
            .child(
                div()
                    .flex()
                    .flex_row()
                    .items_center()
                    .justify_between()
                    .child(
                        div()
                            .text_xs()
                            .font_weight(FontWeight::BOLD)
                            .text_color(rgb(TEXT_MUTED))
                            .child("LIVE ORGANISM TELEMETRY & SELF-REPAIR STREAM"),
                    )
                    .child(
                        div()
                            .text_xs()
                            .text_color(rgb(CYAN))
                            .child(self.banner_message.clone()),
                    ),
            );

        let mut list = div()
            .id("events-scroll")
            .flex()
            .flex_col()
            .flex_1()
            .overflow_y_scroll()
            .gap(px(3.0));

        for ev in self.events.iter().take(12) {
            let color = match ev.kind {
                OrganismEventKind::NodeJoined | OrganismEventKind::NodeRevived => GREEN,
                OrganismEventKind::ShardHealed | OrganismEventKind::ViralMitosis => CYAN,
                OrganismEventKind::CortexMutation => PURPLE,
                OrganismEventKind::CortexRollback | OrganismEventKind::NodeSuspected => AMBER,
                OrganismEventKind::NodeDead
                | OrganismEventKind::BitRotDetected
                | OrganismEventKind::ByzantineQuarantine
                | OrganismEventKind::RansomwareShield
                | OrganismEventKind::ImmuneThrottle => RED,
                OrganismEventKind::LifecycleReaped => TEXT_MUTED,
            };
            list = list.child(
                div()
                    .flex()
                    .flex_row()
                    .items_center()
                    .gap_2()
                    .text_xs()
                    .child(
                        div()
                            .text_color(rgb(TEXT_MUTED))
                            .child(ev.timestamp.format("%H:%M:%S").to_string()),
                    )
                    .child(pill(format!("{:?}", ev.kind), color, TEXT_PRIMARY))
                    .child(
                        div()
                            .text_color(rgb(TEXT_SECONDARY))
                            .child(ev.message.clone()),
                    ),
            );
        }

        feed = feed.child(list);
        feed
    }
}

impl Render for S3FlyDesktopApp {
    fn render(&mut self, _window: &mut Window, cx: &mut Context<Self>) -> impl IntoElement {
        let view_title = match self.active_tab {
            NavTab::Buckets => format!("Buckets / {}", self.selected_bucket),
            NavTab::Hive => "Distributed Hive Organism Topology".to_string(),
            NavTab::Cortex => "Neuro-Endocrine AI Cortex Evolution".to_string(),
            NavTab::Immune => "Adaptive Immune System & Self-Defense".to_string(),
            NavTab::Api => "S3 REST XML & Swarm JSON API Console".to_string(),
        };

        let header = div()
            .h(px(48.0))
            .px_4()
            .border_b_1()
            .border_color(rgb(BORDER))
            .bg(rgb(BG_CANVAS))
            .flex()
            .flex_row()
            .items_center()
            .justify_between()
            .child(
                div()
                    .text_sm()
                    .font_weight(FontWeight::BOLD)
                    .text_color(rgb(TEXT_PRIMARY))
                    .child(view_title),
            )
            .child(
                div()
                    .flex()
                    .flex_row()
                    .items_center()
                    .gap_2()
                    .child(pill(
                        format!("DURABILITY {:.1} NINES", self.status.durability.durability_nines),
                        if self.status.durability.meets_eleven_nines {
                            GREEN
                        } else {
                            AMBER
                        },
                        TEXT_PRIMARY,
                    ))
                    .child(pill(
                        format!("AVAIL {:.1} NINES", self.status.durability.availability_nines),
                        CYAN,
                        TEXT_PRIMARY,
                    ))
                    .child(pill(
                        format!("{}/{} HOSTS", self.status.alive_nodes, self.status.total_nodes),
                        BG_ELEVATED,
                        TEXT_PRIMARY,
                    ))
                    .child(pill(
                        format!("AI GEN #{}", self.status.cortex.generation),
                        PURPLE,
                        TEXT_PRIMARY,
                    )),
            );

        let body_scroll = div()
            .id("main-canvas-scroll")
            .flex()
            .flex_col()
            .flex_1()
            .min_h_0()
            .overflow_y_scroll()
            .p_5();

        let body_scroll = match self.active_tab {
            NavTab::Buckets => body_scroll.child(self.render_buckets_view(cx)),
            NavTab::Hive => body_scroll.child(self.render_hive_view(cx)),
            NavTab::Cortex => body_scroll.child(self.render_cortex_view(cx)),
            NavTab::Immune => body_scroll.child(self.render_immune_view(cx)),
            NavTab::Api => body_scroll.child(self.render_api_view()),
        };

        div()
            .flex()
            .flex_row()
            .size_full()
            .bg(rgb(BG_CANVAS))
            .text_color(rgb(TEXT_PRIMARY))
            .child(self.render_rail(cx))
            .child(self.render_sidebar(cx))
            .child(
                div()
                    .flex()
                    .flex_col()
                    .flex_1()
                    .min_w_0()
                    .h_full()
                    .child(header)
                    .child(body_scroll)
                    .child(self.render_event_strip()),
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
        let bounds = Bounds::centered(None, size(px(1360.0), px(860.0)), cx);
        cx.open_window(
            WindowOptions {
                window_bounds: Some(WindowBounds::Windowed(bounds)),
                ..Default::default()
            },
            |_, cx| cx.new(S3FlyDesktopApp::new),
        )
        .expect("failed to open S3-Fly GPUI window");
    });
}
