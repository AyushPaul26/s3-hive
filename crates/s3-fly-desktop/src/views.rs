use crate::theme::*;
use crate::S3FlyDesktopApp;
use gpui::{div, prelude::*, px, rgb, Context, FontWeight, IntoElement, SharedString};
use s3_fly_core::{NodeState, VersioningState};

impl S3FlyDesktopApp {
    /// View 1: S3 Buckets & Objects Explorer
    pub(crate) fn render_buckets_view(&self, cx: &mut Context<Self>) -> impl IntoElement {
        let bucket_name = self.selected_bucket.clone();
        let bucket_cfg = self
            .buckets
            .iter()
            .find(|b| b.name == bucket_name)
            .cloned();

        let versioning_label = bucket_cfg
            .as_ref()
            .map(|b| format!("{:?}", b.versioning))
            .unwrap_or_else(|| "Disabled".into());
        let versioning_on = bucket_cfg
            .as_ref()
            .map(|b| b.versioning == VersioningState::Enabled)
            .unwrap_or(false);
        let sse_on = bucket_cfg
            .as_ref()
            .map(|b| b.encryption.enabled)
            .unwrap_or(true);
        let rs_label = bucket_cfg
            .as_ref()
            .map(|b| b.erasure_profile.label())
            .unwrap_or_else(|| "RS(6,4)".into());

        let mut container = div()
            .flex()
            .flex_col()
            .gap_4()
            .w_full();

        // Top Metric Cards Row
        container = container.child(
            div()
                .flex()
                .flex_row()
                .gap_3()
                .w_full()
                .child(metric_card(
                    "ANNUAL DURABILITY",
                    format!("{:.2} Nines", self.status.durability.durability_nines),
                    if self.status.durability.meets_eleven_nines {
                        format!(
                            "99.999999999%+ • {} survives {} host losses",
                            self.status.durability.profile.label(),
                            self.status.durability.max_simultaneous_losses
                        )
                    } else {
                        "Healing in progress to restore >=11 nines".into()
                    },
                    if self.status.durability.meets_eleven_nines {
                        GREEN
                    } else {
                        AMBER
                    },
                ))
                .child(metric_card(
                    "AVAILABILITY SLA",
                    format!("{:.2} Nines", self.status.durability.availability_nines),
                    format!(
                        "{:.5}% • {}/{} hosts online",
                        self.status.durability.availability_percent,
                        self.status.alive_nodes,
                        self.status.total_nodes
                    ),
                    CYAN,
                ))
                .child(metric_card(
                    "TAIL LATENCY (P99)",
                    format!("{:.2} ms", self.status.latency.p99_ms),
                    format!(
                        "p50 {:.2}ms • L1 cache hit {:.0}% • hedge +{}",
                        self.status.latency.p50_ms,
                        self.status.cache.hit_rate * 100.0,
                        self.status.cortex.active_genome.hedged_read_fanout
                    ),
                    BLURPLE,
                ))
                .child(metric_card(
                    "OBJECTS & SHARDS",
                    format!("{} objs", self.status.object_count),
                    format!(
                        "{} logical • {} shards ({} degraded)",
                        format_bytes(self.status.total_logical_bytes),
                        self.status.total_shards_stored,
                        self.status.degraded_shards
                    ),
                    PURPLE,
                )),
        );

        // Bucket Control & Features Strip
        let b_upload = bucket_name.clone();
        let b_burst = bucket_name.clone();
        let b_ver = bucket_name.clone();
        let b_sse = bucket_name.clone();

        container = container.child(
            card_container()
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
                                .child(
                                    div()
                                        .text_base()
                                        .font_weight(FontWeight::BOLD)
                                        .text_color(rgb(TEXT_PRIMARY))
                                        .child(format!("# {}", bucket_name)),
                                )
                                .child(pill(rs_label, BG_ELEVATED, CYAN))
                                .child(pill(
                                    format!("Versioning: {versioning_label}"),
                                    if versioning_on { GREEN } else { BG_ELEVATED },
                                    TEXT_PRIMARY,
                                ))
                                .child(pill(
                                    if sse_on { "SSE-S3 AES-256-GCM" } else { "SSE: OFF" },
                                    if sse_on { BLURPLE } else { BG_ELEVATED },
                                    TEXT_PRIMARY,
                                )),
                        )
                        .child(
                            div()
                                .flex()
                                .flex_row()
                                .gap_2()
                                .child(
                                    div()
                                        .id("btn-upload-obj")
                                        .cursor_pointer()
                                        .px_3()
                                        .py_1()
                                        .rounded_md()
                                        .bg(rgb(BLURPLE))
                                        .hover(|s| s.bg(rgb(BLURPLE_HOVER)))
                                        .text_xs()
                                        .font_weight(FontWeight::SEMIBOLD)
                                        .text_color(rgb(TEXT_PRIMARY))
                                        .on_click(cx.listener(move |this, _, _, cx| {
                                            this.action_upload_object(&b_upload, cx);
                                        }))
                                        .child("+ Put Erasure Object"),
                                )
                                .child(
                                    div()
                                        .id("btn-burst-read")
                                        .cursor_pointer()
                                        .px_3()
                                        .py_1()
                                        .rounded_md()
                                        .bg(rgb(BG_ELEVATED))
                                        .hover(|s| s.bg(rgb(BG_HOVER)))
                                        .text_xs()
                                        .font_weight(FontWeight::SEMIBOLD)
                                        .text_color(rgb(TEXT_PRIMARY))
                                        .on_click(cx.listener(move |this, _, _, cx| {
                                            this.action_hedged_burst(&b_burst, cx);
                                        }))
                                        .child("8x Hedged Read Burst"),
                                )
                                .child(
                                    div()
                                        .id("btn-toggle-ver")
                                        .cursor_pointer()
                                        .px_3()
                                        .py_1()
                                        .rounded_md()
                                        .bg(rgb(BG_ELEVATED))
                                        .hover(|s| s.bg(rgb(BG_HOVER)))
                                        .text_xs()
                                        .text_color(rgb(TEXT_SECONDARY))
                                        .on_click(cx.listener(move |this, _, _, cx| {
                                            this.action_toggle_versioning(&b_ver, cx);
                                        }))
                                        .child("Toggle Versioning"),
                                )
                                .child(
                                    div()
                                        .id("btn-toggle-sse")
                                        .cursor_pointer()
                                        .px_3()
                                        .py_1()
                                        .rounded_md()
                                        .bg(rgb(BG_ELEVATED))
                                        .hover(|s| s.bg(rgb(BG_HOVER)))
                                        .text_xs()
                                        .text_color(rgb(TEXT_SECONDARY))
                                        .on_click(cx.listener(move |this, _, _, cx| {
                                            this.action_toggle_encryption(&b_sse, cx);
                                        }))
                                        .child("Toggle SSE-S3"),
                                ),
                        ),
                ),
        );

        // Optional Presigned URL Display Banner
        if let Some(url) = &self.last_presigned_url {
            container = container.child(
                div()
                    .p_3()
                    .rounded_md()
                    .bg(rgb(BG_RAIL))
                    .border_1()
                    .border_color(rgb(CYAN))
                    .flex()
                    .flex_col()
                    .gap_1()
                    .child(
                        div()
                            .text_xs()
                            .font_weight(FontWeight::BOLD)
                            .text_color(rgb(CYAN))
                            .child("AWS SigV4 Presigned URL (valid 300s — works directly with curl / browser):"),
                    )
                    .child(
                        div()
                            .text_xs()
                            .text_color(rgb(TEXT_PRIMARY))
                            .child(url.clone()),
                    ),
            );
        }

        // Objects List Table
        let mut table = card_container().child(
            div()
                .flex()
                .flex_row()
                .items_center()
                .justify_between()
                .pb_2()
                .border_b_1()
                .border_color(rgb(BG_ELEVATED))
                .child(
                    div()
                        .text_xs()
                        .font_weight(FontWeight::BOLD)
                        .text_color(rgb(TEXT_MUTED))
                        .child(format!(
                            "OBJECTS IN '{}' ({} items)",
                            bucket_name,
                            self.objects.len()
                        )),
                )
                .child(
                    div()
                        .text_xs()
                        .text_color(rgb(TEXT_MUTED))
                        .child("SHARDS • BLAKE3 MERKLE • ACTIONS"),
                ),
        );

        if self.objects.is_empty() {
            table = table.child(
                div()
                    .py_6()
                    .text_sm()
                    .text_color(rgb(TEXT_MUTED))
                    .child("Bucket is empty. Click '+ Put Erasure Object' or use AWS S3 API / curl to upload."),
            );
        } else {
            for (idx, obj) in self.objects.iter().enumerate() {
                let b1 = obj.bucket.clone();
                let k1 = obj.key.clone();
                let b2 = obj.bucket.clone();
                let k2 = obj.key.clone();
                let b3 = obj.bucket.clone();
                let k3 = obj.key.clone();

                let short_root = &obj.blake3_root[..10.min(obj.blake3_root.len())];
                let short_ver = &obj.version_id[..8.min(obj.version_id.len())];

                table = table.child(
                    div()
                        .flex()
                        .flex_row()
                        .items_center()
                        .justify_between()
                        .p_2()
                        .rounded_md()
                        .bg(rgb(BG_CANVAS))
                        .hover(|s| s.bg(rgb(BG_ELEVATED)))
                        .child(
                            div()
                                .flex()
                                .flex_col()
                                .gap(px(2.0))
                                .child(
                                    div()
                                        .flex()
                                        .flex_row()
                                        .items_center()
                                        .gap_2()
                                        .child(
                                            div()
                                                .text_sm()
                                                .font_weight(FontWeight::SEMIBOLD)
                                                .text_color(rgb(TEXT_PRIMARY))
                                                .child(obj.key.clone()),
                                        )
                                        .child(pill(
                                            format_bytes(obj.size),
                                            BG_CARD,
                                            TEXT_SECONDARY,
                                        ))
                                        .child(pill(
                                            format!("{} shards", obj.shards.len()),
                                            BG_RAIL,
                                            GREEN,
                                        )),
                                )
                                .child(
                                    div()
                                        .text_xs()
                                        .text_color(rgb(TEXT_MUTED))
                                        .child(format!(
                                            "ver:{short_ver} • blake3:{short_root}.. • reads:{} • {}",
                                            obj.access_count,
                                            if obj.encrypted { "AES-256-GCM" } else { "Plain" }
                                        )),
                                ),
                        )
                        .child(
                            div()
                                .flex()
                                .flex_row()
                                .gap_2()
                                .child(
                                    div()
                                        .id(SharedString::from(format!("read-obj-{idx}")))
                                        .cursor_pointer()
                                        .px_2()
                                        .py_1()
                                        .rounded_sm()
                                        .bg(rgb(GREEN))
                                        .text_xs()
                                        .font_weight(FontWeight::SEMIBOLD)
                                        .text_color(rgb(TEXT_PRIMARY))
                                        .on_click(cx.listener(move |this, _, _, cx| {
                                            this.action_read_object(&b1, &k1, cx);
                                        }))
                                        .child("Read & Verify"),
                                )
                                .child(
                                    div()
                                        .id(SharedString::from(format!("presign-obj-{idx}")))
                                        .cursor_pointer()
                                        .px_2()
                                        .py_1()
                                        .rounded_sm()
                                        .bg(rgb(BG_CARD))
                                        .hover(|s| s.bg(rgb(BG_HOVER)))
                                        .text_xs()
                                        .text_color(rgb(CYAN))
                                        .on_click(cx.listener(move |this, _, _, cx| {
                                            this.action_presign(&b2, &k2, cx);
                                        }))
                                        .child("Presign"),
                                )
                                .child(
                                    div()
                                        .id(SharedString::from(format!("del-obj-{idx}")))
                                        .cursor_pointer()
                                        .px_2()
                                        .py_1()
                                        .rounded_sm()
                                        .bg(rgb(BG_CARD))
                                        .hover(|s| s.bg(rgb(RED)))
                                        .text_xs()
                                        .text_color(rgb(TEXT_SECONDARY))
                                        .on_click(cx.listener(move |this, _, _, cx| {
                                            this.action_delete_object(&b3, &k3, cx);
                                        }))
                                        .child("Delete"),
                                ),
                        ),
                );
            }
        }

        container.child(table)
    }

    /// View 2: Distributed Hive Organism Topology & Chaos Lab
    pub(crate) fn render_hive_view(&self, cx: &mut Context<Self>) -> impl IntoElement {
        let mut container = div().flex().flex_col().gap_4().w_full();

        // Chaos & Organism Controls Bar
        container = container.child(
            card_container().child(
                div()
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
                                    .font_weight(FontWeight::BOLD)
                                    .text_color(rgb(TEXT_PRIMARY))
                                    .child("Swarm Organism Colony & Chaos Lab"),
                            )
                            .child(
                                div()
                                    .text_xs()
                                    .text_color(rgb(TEXT_SECONDARY))
                                    .child(format!(
                                        "{} hosts across 5 failure domains • {} total Macrophage heals • {} viral mitosis clones",
                                        self.nodes.len(),
                                        self.status.total_heals,
                                        self.status.viral_mitosis_clones
                                    )),
                            ),
                    )
                    .child(
                        div()
                            .flex()
                            .flex_row()
                            .gap_2()
                            .child(
                                div()
                                    .id("btn-add-host")
                                    .cursor_pointer()
                                    .px_3()
                                    .py_1()
                                    .rounded_md()
                                    .bg(rgb(BLURPLE))
                                    .hover(|s| s.bg(rgb(BLURPLE_HOVER)))
                                    .text_xs()
                                    .font_weight(FontWeight::SEMIBOLD)
                                    .text_color(rgb(TEXT_PRIMARY))
                                    .on_click(cx.listener(|this, _, _, cx| {
                                        this.action_hot_add_host(cx);
                                    }))
                                    .child("+ Hot-Add Host"),
                            )
                            .child(
                                div()
                                    .id("btn-inject-rot")
                                    .cursor_pointer()
                                    .px_3()
                                    .py_1()
                                    .rounded_md()
                                    .bg(rgb(RED))
                                    .text_xs()
                                    .font_weight(FontWeight::SEMIBOLD)
                                    .text_color(rgb(TEXT_PRIMARY))
                                    .on_click(cx.listener(|this, _, _, cx| {
                                        this.action_inject_bit_rot(cx);
                                    }))
                                    .child("Inject Bit-Rot"),
                            )
                            .child(
                                div()
                                    .id("btn-heal-swarm")
                                    .cursor_pointer()
                                    .px_3()
                                    .py_1()
                                    .rounded_md()
                                    .bg(rgb(GREEN))
                                    .text_xs()
                                    .font_weight(FontWeight::SEMIBOLD)
                                    .text_color(rgb(TEXT_PRIMARY))
                                    .on_click(cx.listener(|this, _, _, cx| {
                                        this.action_heal_swarm(cx);
                                    }))
                                    .child("Heal Swarm (Macrophages)"),
                            ),
                    ),
            ),
        );

        // Host Colony Grid (2 columns of living peer cards)
        let mut rows = div().flex().flex_col().gap_3().w_full();
        for pair in self.nodes.chunks(2) {
            let mut row = div().flex().flex_row().gap_3().w_full();
            for node in pair {
                let (state_text, state_color) = match node.state {
                    NodeState::Alive => ("ALIVE", GREEN),
                    NodeState::Suspect => ("SUSPECT", AMBER),
                    NodeState::Dead => ("DEAD", RED),
                    NodeState::Quarantined => ("QUARANTINED", PURPLE),
                };
                let btn_label = if node.state == NodeState::Alive {
                    "Kill Host"
                } else {
                    "Revive"
                };
                let btn_bg = if node.state == NodeState::Alive {
                    BG_ELEVATED
                } else {
                    GREEN
                };
                let nid = node.id.clone();
                let cur_state = node.state;

                row = row.child(
                    div()
                        .flex()
                        .flex_col()
                        .flex_1()
                        .p_3()
                        .rounded_lg()
                        .bg(rgb(BG_CARD))
                        .border_1()
                        .border_color(rgb(if node.state == NodeState::Alive {
                            BORDER
                        } else {
                            state_color
                        }))
                        .gap_2()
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
                                        .child(
                                            div()
                                                .w(px(10.0))
                                                .h(px(10.0))
                                                .rounded(px(99.0))
                                                .bg(rgb(state_color)),
                                        )
                                        .child(
                                            div()
                                                .text_sm()
                                                .font_weight(FontWeight::BOLD)
                                                .text_color(rgb(TEXT_PRIMARY))
                                                .child(node.id.clone()),
                                        )
                                        .child(pill(node.zone.clone(), BG_RAIL, CYAN))
                                        .child(pill(state_text, state_color, TEXT_PRIMARY)),
                                )
                                .child(
                                    div()
                                        .id(SharedString::from(format!("toggle-node-{}", node.id)))
                                        .cursor_pointer()
                                        .px_2()
                                        .py(px(3.0))
                                        .rounded_sm()
                                        .bg(rgb(btn_bg))
                                        .hover(|s| s.bg(rgb(RED)))
                                        .text_xs()
                                        .font_weight(FontWeight::SEMIBOLD)
                                        .text_color(rgb(TEXT_PRIMARY))
                                        .on_click(cx.listener(move |this, _, _, cx| {
                                            this.action_toggle_node(&nid, cur_state, cx);
                                        }))
                                        .child(btn_label),
                                ),
                        )
                        .child(
                            div()
                                .flex()
                                .flex_row()
                                .justify_between()
                                .text_xs()
                                .text_color(rgb(TEXT_SECONDARY))
                                .child(format!(
                                    "RTT: {:.2}ms • Shards: {} ({})",
                                    node.ewma_rtt_ms,
                                    node.shard_count,
                                    format_bytes(node.bytes_stored)
                                ))
                                .child(format!(
                                    "Pheromone {:.0}% • Trust {:.0}%",
                                    node.pheromone_score * 100.0,
                                    node.trust_score * 100.0
                                )),
                        )
                        .child(progress_bar(node.pheromone_score, CYAN))
                        .child(progress_bar(node.trust_score, state_color)),
                );
            }
            rows = rows.child(row);
        }

        container.child(rows)
    }

    /// View 3: AI Cortex Self-Improvement Loop
    pub(crate) fn render_cortex_view(&self, cx: &mut Context<Self>) -> impl IntoElement {
        let cortex = &self.status.cortex;
        let g = &cortex.active_genome;

        let mut container = div().flex().flex_col().gap_4().w_full();

        container = container.child(
            div()
                .flex()
                .flex_row()
                .gap_3()
                .child(metric_card(
                    "EVOLUTION GENERATION",
                    format!("Gen #{}", cortex.generation),
                    format!("{} rollbacks protected SLA", cortex.rollbacks),
                    PURPLE,
                ))
                .child(metric_card(
                    "ACTIVE FITNESS",
                    format!("{:.1}%", cortex.current_fitness * 100.0),
                    format!("Champion best: {:.1}%", cortex.best_fitness * 100.0),
                    GREEN,
                ))
                .child(metric_card(
                    "ERASURE DNA",
                    g.recommended_profile.label(),
                    format!("Overhead {:.2}x • >=11 nines target", g.recommended_profile.overhead_ratio()),
                    CYAN,
                ))
                .child(metric_card(
                    "HEDGED READS / CACHE",
                    format!("+{} peers • {} MiB", g.hedged_read_fanout, g.hot_cache_mb),
                    format!(
                        "Mitosis @ {} reads • Scrub {}s",
                        g.mitosis_access_threshold, g.scrub_interval_secs
                    ),
                    BLURPLE,
                )),
        );

        // Action + Bandit Arms Card
        let mut bandit_card = card_container().child(
            div()
                .flex()
                .flex_row()
                .items_center()
                .justify_between()
                .child(
                    div()
                        .text_base()
                        .font_weight(FontWeight::BOLD)
                        .text_color(rgb(TEXT_PRIMARY))
                        .child("UCB1 Contextual Multi-Armed Bandit & Genome Mutator"),
                )
                .child(
                    div()
                        .id("btn-evolve-now")
                        .cursor_pointer()
                        .px_3()
                        .py_1()
                        .rounded_md()
                        .bg(rgb(PURPLE))
                        .text_xs()
                        .font_weight(FontWeight::SEMIBOLD)
                        .text_color(rgb(TEXT_PRIMARY))
                        .on_click(cx.listener(|this, _, _, cx| {
                            this.action_evolve_cortex(cx);
                        }))
                        .child("Evolve Generation Now"),
                ),
        );

        for arm in &cortex.bandit_arms {
            bandit_card = bandit_card.child(
                div()
                    .flex()
                    .flex_col()
                    .gap_1()
                    .child(
                        div()
                            .flex()
                            .flex_row()
                            .justify_between()
                            .text_xs()
                            .child(
                                div()
                                    .font_weight(FontWeight::SEMIBOLD)
                                    .text_color(rgb(TEXT_PRIMARY))
                                    .child(arm.arm.name()),
                            )
                            .child(
                                div()
                                    .text_color(rgb(TEXT_SECONDARY))
                                    .child(format!(
                                        "pulls: {} • reward: {:.3}",
                                        arm.pulls, arm.mean_reward
                                    )),
                            ),
                    )
                    .child(progress_bar(arm.mean_reward, PURPLE)),
            );
        }
        container = container.child(bandit_card);

        // Evolution Decision History
        let mut hist_card = card_container().child(
            div()
                .text_xs()
                .font_weight(FontWeight::BOLD)
                .text_color(rgb(TEXT_MUTED))
                .child("EVOLUTIONARY MUTATION & ROLLBACK LOG"),
        );
        if cortex.history.is_empty() {
            hist_card = hist_card.child(
                div()
                    .text_xs()
                    .text_color(rgb(TEXT_MUTED))
                    .child("Autonomous evolution fires every 12s — or click 'Evolve Generation Now' above."),
            );
        } else {
            for dec in cortex.history.iter().rev().take(12) {
                hist_card = hist_card.child(
                    div()
                        .p_2()
                        .rounded_md()
                        .bg(rgb(BG_CANVAS))
                        .flex()
                        .flex_col()
                        .gap(px(2.0))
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
                                        .child(pill(
                                            format!("GEN #{}", dec.generation),
                                            if dec.rolled_back { RED } else { PURPLE },
                                            TEXT_PRIMARY,
                                        ))
                                        .child(
                                            div()
                                                .text_xs()
                                                .font_weight(FontWeight::SEMIBOLD)
                                                .text_color(rgb(TEXT_PRIMARY))
                                                .child(dec.arm.name()),
                                        ),
                                )
                                .child(
                                    div()
                                        .text_xs()
                                        .text_color(rgb(GREEN))
                                        .child(format!(
                                            "fitness {:.3} -> {:.3}",
                                            dec.fitness_before, dec.fitness_after
                                        )),
                                ),
                        )
                        .child(
                            div()
                                .text_xs()
                                .text_color(rgb(TEXT_SECONDARY))
                                .child(dec.rationale.clone()),
                        ),
                );
            }
        }
        container.child(hist_card)
    }

    /// View 4: Adaptive Immune System
    pub(crate) fn render_immune_view(&self, cx: &mut Context<Self>) -> impl IntoElement {
        let imm = &self.status.immune;
        let bucket = self.selected_bucket.clone();

        let mut container = div().flex().flex_col().gap_4().w_full();

        container = container.child(
            div()
                .flex()
                .flex_row()
                .gap_3()
                .child(metric_card(
                    "BIT-ROT NEUTRALIZED",
                    format!("{}", imm.bit_rot_neutralized),
                    "Caught via BLAKE3 + healed via RS".to_string(),
                    GREEN,
                ))
                .child(metric_card(
                    "QUARANTINED PEERS",
                    format!("{}", imm.quarantined_nodes.len()),
                    format!("{} Byzantine strikes total", imm.byzantine_strikes_total),
                    if imm.quarantined_nodes.is_empty() {
                        CYAN
                    } else {
                        RED
                    },
                ))
                .child(metric_card(
                    "RANSOMWARE SHIELDS",
                    format!("{}", imm.ransomware_shields_triggered),
                    format!("Auto-version @ {} deletes/10s", imm.ransomware_delete_threshold),
                    AMBER,
                ))
                .child(metric_card(
                    "T-CELL RATE SHIELD",
                    format!("{} req/s", imm.rate_limit_rps),
                    format!("{} floods throttled (429)", imm.throttled_requests),
                    BLURPLE,
                )),
        );

        // Defense Drill Toolbar
        container = container.child(
            card_container().child(
                div()
                    .flex()
                    .flex_row()
                    .items_center()
                    .justify_between()
                    .child(
                        div()
                            .text_base()
                            .font_weight(FontWeight::BOLD)
                            .text_color(rgb(TEXT_PRIMARY))
                            .child("Active Self-Defense & Antigen Drills"),
                    )
                    .child(
                        div()
                            .flex()
                            .flex_row()
                            .gap_2()
                            .child(
                                div()
                                    .id("btn-sim-ransomware")
                                    .cursor_pointer()
                                    .px_3()
                                    .py_1()
                                    .rounded_md()
                                    .bg(rgb(AMBER))
                                    .text_xs()
                                    .font_weight(FontWeight::BOLD)
                                    .text_color(rgb(BG_RAIL))
                                    .on_click(cx.listener(move |this, _, _, cx| {
                                        this.action_simulate_ransomware(&bucket, cx);
                                    }))
                                    .child("Simulate Ransomware Delete Storm"),
                            )
                            .child(
                                div()
                                    .id("btn-imm-bitrot")
                                    .cursor_pointer()
                                    .px_3()
                                    .py_1()
                                    .rounded_md()
                                    .bg(rgb(RED))
                                    .text_xs()
                                    .font_weight(FontWeight::SEMIBOLD)
                                    .text_color(rgb(TEXT_PRIMARY))
                                    .on_click(cx.listener(|this, _, _, cx| {
                                        this.action_inject_bit_rot(cx);
                                    }))
                                    .child("Inject Bit-Rot Attack"),
                            ),
                    ),
            ),
        );

        let mut alerts = card_container().child(
            div()
                .text_xs()
                .font_weight(FontWeight::BOLD)
                .text_color(rgb(TEXT_MUTED))
                .child("ADAPTIVE IMMUNE ALERTS"),
        );

        if imm.recent_alerts.is_empty() {
            alerts = alerts.child(
                div()
                    .text_xs()
                    .text_color(rgb(GREEN))
                    .child("All antibodies green — zero active threats. Run a drill above to test self-defense live."),
            );
        } else {
            for alert in imm.recent_alerts.iter().rev().take(15) {
                alerts = alerts.child(
                    div()
                        .p_2()
                        .rounded_md()
                        .bg(rgb(BG_CANVAS))
                        .flex()
                        .flex_col()
                        .gap(px(2.0))
                        .child(
                            div()
                                .flex()
                                .flex_row()
                                .items_center()
                                .gap_2()
                                .child(pill(alert.kind.clone(), RED, TEXT_PRIMARY))
                                .child(
                                    div()
                                        .text_xs()
                                        .font_weight(FontWeight::SEMIBOLD)
                                        .text_color(rgb(TEXT_PRIMARY))
                                        .child(alert.target.clone()),
                                ),
                        )
                        .child(
                            div()
                                .text_xs()
                                .text_color(rgb(TEXT_SECONDARY))
                                .child(alert.action_taken.clone()),
                        ),
                );
            }
        }
        container.child(alerts)
    }

    /// View 5: S3 & Swarm REST API Console
    pub(crate) fn render_api_view(&self) -> impl IntoElement {
        let ep = &self.core.endpoint_url;
        let snippets = [
            ("List Buckets (S3 XML)", format!("curl {ep}/")),
            ("Create Bucket", format!("curl -X PUT {ep}/my-hive-bucket")),
            (
                "Put Object (SSE-S3 + RS(6,4))",
                format!("curl -X PUT {ep}/hive-media/hello.txt -d '11 nines in Rust!'"),
            ),
            (
                "Get Object with HTTP Range (206)",
                format!("curl -H 'Range: bytes=0-15' {ep}/hive-media/architecture/colony-blueprint.txt"),
            ),
            (
                "AWS CLI v2 Compatible",
                format!("AWS_ACCESS_KEY_ID=s3flyadmin AWS_SECRET_ACCESS_KEY=s3flysecretkey aws --endpoint-url {ep} s3 ls"),
            ),
            (
                "Organism Health & 11-Nines Math (JSON)",
                format!("curl {ep}/_fly/status | jq"),
            ),
            (
                "Hot-Add New Host to Hive",
                format!("curl -X POST {ep}/_fly/nodes/join -H 'Content-Type: application/json' -d '{{\"id\":\"bee-edge-99\",\"zone\":\"az-edge\",\"virtual_host\":true}}'"),
            ),
            (
                "Trigger AI Cortex Evolution",
                format!("curl -X POST {ep}/_fly/cortex/evolve | jq"),
            ),
        ];

        let mut card = card_container().child(
            div()
                .flex()
                .flex_row()
                .items_center()
                .justify_between()
                .child(
                    div()
                        .text_base()
                        .font_weight(FontWeight::BOLD)
                        .text_color(rgb(TEXT_PRIMARY))
                        .child("Live S3-Compatible REST XML API & Organism Control Endpoints"),
                )
                .child(pill(format!("LISTENING: {ep}"), GREEN, TEXT_PRIMARY)),
        );

        for (title, cmd) in snippets {
            card = card.child(
                div()
                    .p_2()
                    .rounded_md()
                    .bg(rgb(BG_RAIL))
                    .flex()
                    .flex_col()
                    .gap(px(2.0))
                    .child(
                        div()
                            .text_xs()
                            .font_weight(FontWeight::BOLD)
                            .text_color(rgb(CYAN))
                            .child(title),
                    )
                    .child(
                        div()
                            .text_xs()
                            .text_color(rgb(TEXT_PRIMARY))
                            .child(cmd),
                    ),
            );
        }

        let features = card_container()
            .child(
                div()
                    .text_xs()
                    .font_weight(FontWeight::BOLD)
                    .text_color(rgb(TEXT_MUTED))
                    .child("SUPPORTED S3 BUCKET & OBJECT CAPABILITIES"),
            )
            .child(
                div()
                    .text_xs()
                    .text_color(rgb(TEXT_SECONDARY))
                    .child("• CreateBucket / DeleteBucket / HeadBucket / ListBuckets  • PutObject / GetObject / HeadObject / DeleteObject / CopyObject\n• ListObjectsV2 (prefix, delimiter, pagination)  • Bucket Versioning & DeleteMarkers  • Multipart Uploads (Initiate, UploadPart, ListParts, Complete, Abort)\n• HTTP Range Requests (206 Partial Content)  • Conditional ETag (If-None-Match / If-Match)  • SSE-S3 AES-256-GCM Encryption\n• Bucket & Object Tagging  • Bucket Policy (JSON)  • Lifecycle Expiration Reaper  • CORS  • AWS SigV4 Presigned URLs  • Batch DeleteObjects"),
            );

        div().flex().flex_col().gap_4().w_full().child(card).child(features)
    }
}
