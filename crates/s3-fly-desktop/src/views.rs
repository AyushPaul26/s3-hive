use crate::hive_canvas::render_hive_canvas;
use crate::theme::*;
use crate::{NavTab, S3FlyDesktopApp, UserMode};
use gpui::{
    div, prelude::*, px, rgb, rgba, Context, ExternalPaths, FontWeight, IntoElement, SharedString,
};
use s3_fly_core::{NodeState, OrganismEventKind, VersioningState};

/// Reusable tactile macOS-style sliding toggle knob (`off` = slate left, `on` = indigo right).
fn toggle_knob(on: bool, accent: u32) -> gpui::Div {
    let mut track = div()
        .w(px(44.0))
        .h(px(24.0))
        .rounded_full()
        .p(px(3.0))
        .bg(rgb(if on { accent } else { SURFACE_HOVER }))
        .border_1()
        .border_color(rgb(if on { accent } else { BORDER_STRONG }))
        .flex()
        .flex_row()
        .items_center();

    if on {
        track = track.justify_end();
    } else {
        track = track.justify_start();
    }

    track.child(
        div()
            .w(px(16.0))
            .h(px(16.0))
            .rounded_full()
            .bg(rgb(INK_PRIMARY)),
    )
}

impl S3FlyDesktopApp {
    // =========================================================================
    // VIEW 1: Files & Buckets (Simple everyday drive OR Pro S3 Explorer)
    // =========================================================================
    pub(crate) fn render_buckets_view(&self, cx: &mut Context<Self>) -> impl IntoElement {
        let tech = self.is_tech();
        let bucket_name = self.selected_bucket.clone();
        let bucket_cfg = self
            .buckets
            .iter()
            .find(|b| b.name == bucket_name)
            .cloned();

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

        let mut page = div()
            .flex()
            .flex_col()
            .gap_5()
            .w_full()
            .on_drop(cx.listener(|this, paths: &ExternalPaths, _, cx| {
                this.action_upload_paths(paths.paths().to_vec(), cx);
            }));

        // Optional collapsible Bucket Rules bar (Tech mode only)
        if tech && self.show_bucket_settings {
            let b_ver = bucket_name.clone();
            let b_sse = bucket_name.clone();
            let b_demo = bucket_name.clone();
            page = page.child(
                panel()
                    .px_4()
                    .py_3()
                    .flex_row()
                    .items_center()
                    .justify_between()
                    .child(
                        div()
                            .flex()
                            .flex_row()
                            .items_center()
                            .gap_3()
                            .child(
                                div()
                                    .text_xs()
                                    .font_weight(FontWeight::SEMIBOLD)
                                    .text_color(rgb(INK_SECONDARY))
                                    .child("Bucket Protection:"),
                            )
                            .child(neutral_chip(format!("Erasure {rs_label}")))
                            .child(if versioning_on {
                                soft_chip("Versioning On", TINT_GREEN_BG, TINT_GREEN_BD, SEM_GREEN)
                            } else {
                                neutral_chip("Versioning Off")
                            })
                            .child(if sse_on {
                                soft_chip("AES-256-GCM", TINT_INDIGO_BG, TINT_INDIGO_BD, 0x818cf8)
                            } else {
                                neutral_chip("Unencrypted")
                            }),
                    )
                    .child(
                        div()
                            .flex()
                            .flex_row()
                            .items_center()
                            .gap_2()
                            .child(
                                div()
                                    .id("btn-toggle-ver")
                                    .cursor_pointer()
                                    .px_3()
                                    .py(px(5.0))
                                    .rounded(px(7.0))
                                    .bg(rgb(SURFACE_RAISED))
                                    .hover(|s| s.bg(rgb(SURFACE_HOVER)))
                                    .border_1()
                                    .border_color(rgb(BORDER_SUBTLE))
                                    .text_xs()
                                    .text_color(rgb(INK_PRIMARY))
                                    .on_click(cx.listener(move |this, _, _, cx| {
                                        this.action_toggle_versioning(&b_ver, cx);
                                    }))
                                    .child(if versioning_on {
                                        "Suspend Versioning"
                                    } else {
                                        "Enable Versioning"
                                    }),
                            )
                            .child(
                                div()
                                    .id("btn-toggle-sse")
                                    .cursor_pointer()
                                    .px_3()
                                    .py(px(5.0))
                                    .rounded(px(7.0))
                                    .bg(rgb(SURFACE_RAISED))
                                    .hover(|s| s.bg(rgb(SURFACE_HOVER)))
                                    .border_1()
                                    .border_color(rgb(BORDER_SUBTLE))
                                    .text_xs()
                                    .text_color(rgb(INK_PRIMARY))
                                    .on_click(cx.listener(move |this, _, _, cx| {
                                        this.action_toggle_encryption(&b_sse, cx);
                                    }))
                                    .child(if sse_on { "Disable SSE" } else { "Enable SSE" }),
                            )
                            .child(
                                div()
                                    .id("btn-demo-file")
                                    .cursor_pointer()
                                    .px_3()
                                    .py(px(5.0))
                                    .rounded(px(7.0))
                                    .bg(rgb(SURFACE_RAISED))
                                    .hover(|s| s.bg(rgb(SURFACE_HOVER)))
                                    .border_1()
                                    .border_color(rgb(BORDER_SUBTLE))
                                    .text_xs()
                                    .text_color(rgb(INK_SECONDARY))
                                    .on_click(cx.listener(move |this, _, _, cx| {
                                        this.action_upload_demo(&b_demo, cx);
                                    }))
                                    .child("+ Generate Sample"),
                            ),
                    ),
            );
        }

        // First-Class Drag-and-Drop + Click-to-Upload Dropzone
        let drop_sub = if tech {
            format!(
                "Encrypted ({}) & Reed-Solomon encoded ({}) across {} hosts ({:.1} nines durability)",
                if sse_on { "AES-256-GCM" } else { "Plain" },
                rs_label,
                self.status.alive_nodes,
                self.status.durability.durability_nines
            )
        } else {
            format!(
                "Encrypted automatically and safely stored across your {}-cell self-healing hive",
                self.status.alive_nodes
            )
        };

        page = page.child(
            div()
                .id("upload-dropzone")
                .cursor_pointer()
                .w_full()
                .px_5()
                .py_5()
                .rounded(px(12.0))
                .bg(rgb(SURFACE_WELL))
                .hover(|s| s.bg(rgb(SURFACE_CARD)).border_color(rgb(ACCENT_PRIMARY)))
                .border_1()
                .border_color(rgb(BORDER_STRONG))
                .flex()
                .flex_row()
                .items_center()
                .justify_between()
                .on_click(cx.listener(|this, _, _, cx| {
                    this.action_pick_and_upload_files(cx);
                }))
                .child(
                    div()
                        .flex()
                        .flex_row()
                        .items_center()
                        .gap_4()
                        .child(
                            div()
                                .w(px(40.0))
                                .h(px(40.0))
                                .rounded(px(10.0))
                                .bg(rgba(TINT_INDIGO_BG))
                                .border_1()
                                .border_color(rgba(TINT_INDIGO_BD))
                                .flex()
                                .items_center()
                                .justify_center()
                                .text_base()
                                .font_weight(FontWeight::BOLD)
                                .text_color(rgb(0x818cf8))
                                .child("↑"),
                        )
                        .child(
                            div()
                                .flex()
                                .flex_col()
                                .gap(px(3.0))
                                .child(
                                    div()
                                        .text_sm()
                                        .font_weight(FontWeight::SEMIBOLD)
                                        .text_color(rgb(INK_PRIMARY))
                                        .child(format!(
                                            "Drop files or folders into '{}' — or click to browse Finder",
                                            bucket_name
                                        )),
                                )
                                .child(
                                    div()
                                        .text_xs()
                                        .text_color(rgb(INK_MUTED))
                                        .child(drop_sub),
                                ),
                        ),
                )
                .child(
                    div()
                        .px_3()
                        .py(px(6.0))
                        .rounded(px(8.0))
                        .bg(rgb(SURFACE_RAISED))
                        .border_1()
                        .border_color(rgb(BORDER_STRONG))
                        .text_xs()
                        .font_weight(FontWeight::MEDIUM)
                        .text_color(rgb(INK_PRIMARY))
                        .child("Choose Files..."),
                ),
        );

        // Live Non-Blocking Transfer Progress Banner (UI & 60fps bees stay silky smooth!)
        if let Some(tp) = self.core.active_transfer() {
            page = page.child(
                panel()
                    .px_4()
                    .py_3()
                    .gap_2()
                    .border_color(rgba(TINT_INDIGO_BD))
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
                                    .child(div().w(px(7.0)).h(px(7.0)).rounded_full().bg(rgb(SEM_AMBER)))
                                    .child(
                                        div()
                                            .text_sm()
                                            .font_weight(FontWeight::MEDIUM)
                                            .text_color(rgb(INK_PRIMARY))
                                            .child(tp.title),
                                    ),
                            )
                            .child(
                                div()
                                    .text_xs()
                                    .text_color(rgb(INK_MUTED))
                                    .child(format!("{:.0}%", tp.fraction * 100.0)),
                            ),
                    )
                    .child(
                        div()
                            .text_xs()
                            .text_color(rgb(INK_SECONDARY))
                            .child(tp.detail),
                    )
                    .child(progress_meter(tp.fraction, ACCENT_PRIMARY)),
            );
        }

        // Dismissible Share Link Panel (Download Link vs Inline Preview Link)
        if let Some(link) = self.share_link.clone() {
            let dl_u = link.download_url.clone();
            let pv_u = link.preview_url.clone();
            page = page.child(
                panel()
                    .px_4()
                    .py_3()
                    .gap_2()
                    .border_color(rgba(TINT_CYAN_BD))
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
                                    .child(soft_chip("Link Ready · 5m", TINT_CYAN_BG, TINT_CYAN_BD, SEM_CYAN))
                                    .child(
                                        div()
                                            .text_xs()
                                            .font_weight(FontWeight::MEDIUM)
                                            .text_color(rgb(INK_PRIMARY))
                                            .child(link.key.clone()),
                                    ),
                            )
                            .child(
                                div()
                                    .flex()
                                    .flex_row()
                                    .items_center()
                                    .gap_2()
                                    .child(
                                        div()
                                            .id("share-copy-dl")
                                            .cursor_pointer()
                                            .px_2()
                                            .py(px(4.0))
                                            .rounded(px(6.0))
                                            .bg(rgb(ACCENT_PRIMARY))
                                            .hover(|s| s.bg(rgb(ACCENT_PRIMARY_HOVER)))
                                            .text_xs()
                                            .font_weight(FontWeight::MEDIUM)
                                            .text_color(rgb(INK_PRIMARY))
                                            .on_click(cx.listener(move |this, _, _, cx| {
                                                this.action_copy_text(
                                                    dl_u.clone(),
                                                    "Copied download link to clipboard (downloads file in browser)",
                                                    cx,
                                                );
                                            }))
                                            .child("Copy Download Link"),
                                    )
                                    .child(
                                        div()
                                            .id("share-copy-pv")
                                            .cursor_pointer()
                                            .px_2()
                                            .py(px(4.0))
                                            .rounded(px(6.0))
                                            .bg(rgb(SURFACE_RAISED))
                                            .hover(|s| s.bg(rgb(SURFACE_HOVER)))
                                            .border_1()
                                            .border_color(rgb(BORDER_SUBTLE))
                                            .text_xs()
                                            .text_color(rgb(INK_SECONDARY))
                                            .on_click(cx.listener(move |this, _, _, cx| {
                                                this.action_copy_text(
                                                    pv_u.clone(),
                                                    "Copied inline browser preview link to clipboard",
                                                    cx,
                                                );
                                            }))
                                            .child("Copy Preview Link"),
                                    )
                                    .child(
                                        div()
                                            .id("share-dismiss")
                                            .cursor_pointer()
                                            .px_2()
                                            .py(px(4.0))
                                            .rounded(px(6.0))
                                            .hover(|s| s.bg(rgb(SURFACE_HOVER)))
                                            .text_xs()
                                            .text_color(rgb(INK_MUTED))
                                            .on_click(cx.listener(|this, _, _, cx| {
                                                this.share_link = None;
                                                cx.notify();
                                            }))
                                            .child("×"),
                                    ),
                            ),
                    )
                    .child(
                        div()
                            .px_3()
                            .py(px(6.0))
                            .rounded(px(6.0))
                            .bg(rgb(SURFACE_WELL))
                            .text_xs()
                            .text_color(rgb(INK_MUTED))
                            .child(link.download_url),
                    ),
            );
        }

        // Clean File Table
        let action_col_w = if tech { px(236.0) } else { px(190.0) };
        let mut table = panel().overflow_hidden().child(
            div()
                .px_4()
                .py(px(10.0))
                .bg(rgb(SURFACE_WELL))
                .border_b_1()
                .border_color(rgb(BORDER_SUBTLE))
                .flex()
                .flex_row()
                .items_center()
                .justify_between()
                .child(
                    div()
                        .text_xs()
                        .font_weight(FontWeight::SEMIBOLD)
                        .text_color(rgb(INK_MUTED))
                        .child(format!(
                            "NAME  ({} {})",
                            self.objects.len(),
                            if tech { "objects" } else { "files" }
                        )),
                )
                .child(
                    div()
                        .flex()
                        .flex_row()
                        .items_center()
                        .gap_6()
                        .child(
                            div()
                                .w(px(72.0))
                                .text_xs()
                                .font_weight(FontWeight::SEMIBOLD)
                                .text_color(rgb(INK_MUTED))
                                .child("SIZE"),
                        )
                        .child(
                            div()
                                .w(px(104.0))
                                .text_xs()
                                .font_weight(FontWeight::SEMIBOLD)
                                .text_color(rgb(INK_MUTED))
                                .child(if tech { "SHARDS" } else { "STATUS" }),
                        )
                        .child(
                            div()
                                .w(action_col_w)
                                .text_xs()
                                .font_weight(FontWeight::SEMIBOLD)
                                .text_color(rgb(INK_MUTED))
                                .child("ACTIONS"),
                        ),
                ),
        );

        if self.objects.is_empty() {
            table = table.child(
                div()
                    .py_10()
                    .flex()
                    .flex_col()
                    .items_center()
                    .justify_center()
                    .gap_2()
                    .child(
                        div()
                            .text_sm()
                            .font_weight(FontWeight::MEDIUM)
                            .text_color(rgb(INK_SECONDARY))
                            .child("No files here yet"),
                    )
                    .child(
                        div()
                            .text_xs()
                            .text_color(rgb(INK_MUTED))
                            .child("Click 'Upload Files' above or drag anything from Finder onto this window."),
                    ),
            );
        } else {
            for (idx, obj) in self.objects.iter().enumerate() {
                let (kind, kind_color) = file_kind_label(&obj.key);
                let short_hash = &obj.blake3_root[..8.min(obj.blake3_root.len())];
                let modified = obj.created_at.format("%b %d, %H:%M").to_string();
                let meta_line = if tech {
                    format!("{modified}  ·  blake3:{short_hash}  ·  {} reads", obj.access_count)
                } else {
                    format!("Added {modified}")
                };

                let b_dl = obj.bucket.clone();
                let k_dl = obj.key.clone();
                let b_ver = obj.bucket.clone();
                let k_ver = obj.key.clone();
                let b_share = obj.bucket.clone();
                let k_share = obj.key.clone();
                let b_del = obj.bucket.clone();
                let k_del = obj.key.clone();

                let mut actions = div()
                    .w(action_col_w)
                    .flex()
                    .flex_row()
                    .items_center()
                    .gap_1()
                    .child(
                        div()
                            .id(SharedString::from(format!("dl-{idx}")))
                            .cursor_pointer()
                            .px_2()
                            .py(px(4.0))
                            .rounded(px(6.0))
                            .bg(rgb(SURFACE_WELL))
                            .hover(|s| s.bg(rgb(SURFACE_HOVER)))
                            .border_1()
                            .border_color(rgb(BORDER_SUBTLE))
                            .text_xs()
                            .text_color(rgb(INK_PRIMARY))
                            .on_click(cx.listener(move |this, _, _, cx| {
                                this.action_download_object(&b_dl, &k_dl, cx);
                            }))
                            .child("Download"),
                    );

                if tech {
                    actions = actions.child(
                        div()
                            .id(SharedString::from(format!("ver-{idx}")))
                            .cursor_pointer()
                            .px_2()
                            .py(px(4.0))
                            .rounded(px(6.0))
                            .bg(rgb(SURFACE_WELL))
                            .hover(|s| s.bg(rgb(SURFACE_HOVER)))
                            .border_1()
                            .border_color(rgb(BORDER_SUBTLE))
                            .text_xs()
                            .text_color(rgb(SEM_GREEN))
                            .on_click(cx.listener(move |this, _, _, cx| {
                                this.action_verify_object(&b_ver, &k_ver, cx);
                            }))
                            .child("Verify"),
                    );
                }

                actions = actions
                    .child(
                        div()
                            .id(SharedString::from(format!("share-{idx}")))
                            .cursor_pointer()
                            .px_2()
                            .py(px(4.0))
                            .rounded(px(6.0))
                            .bg(rgb(SURFACE_WELL))
                            .hover(|s| s.bg(rgb(SURFACE_HOVER)))
                            .border_1()
                            .border_color(rgb(BORDER_SUBTLE))
                            .text_xs()
                            .text_color(rgb(INK_SECONDARY))
                            .on_click(cx.listener(move |this, _, _, cx| {
                                this.action_copy_presign(&b_share, &k_share, cx);
                            }))
                            .child(if tech { "Link" } else { "Share" }),
                    )
                    .child(
                        div()
                            .id(SharedString::from(format!("del-{idx}")))
                            .cursor_pointer()
                            .px_2()
                            .py(px(4.0))
                            .rounded(px(6.0))
                            .hover(|s| s.bg(rgba(TINT_RED_BG)).text_color(rgb(SEM_RED)))
                            .text_xs()
                            .text_color(rgb(INK_MUTED))
                            .on_click(cx.listener(move |this, _, _, cx| {
                                this.action_delete_object(&b_del, &k_del, cx);
                            }))
                            .child("×"),
                    );

                let mut row = div()
                    .px_4()
                    .py(px(11.0))
                    .hover(|s| s.bg(rgb(SURFACE_RAISED)))
                    .flex()
                    .flex_row()
                    .items_center()
                    .justify_between();

                if idx > 0 {
                    row = row.border_t_1().border_color(rgb(BORDER_SUBTLE));
                }

                row = row
                    .child(
                        div()
                            .flex()
                            .flex_row()
                            .items_center()
                            .gap_3()
                            .min_w_0()
                            .flex_1()
                            .child(
                                div()
                                    .w(px(34.0))
                                    .h(px(34.0))
                                    .rounded(px(8.0))
                                    .bg(rgb(SURFACE_WELL))
                                    .border_1()
                                    .border_color(rgb(BORDER_SUBTLE))
                                    .flex()
                                    .items_center()
                                    .justify_center()
                                    .text_xs()
                                    .font_weight(FontWeight::BOLD)
                                    .text_color(rgb(kind_color))
                                    .child(kind),
                            )
                            .child(
                                div()
                                    .flex()
                                    .flex_col()
                                    .gap(px(2.0))
                                    .min_w_0()
                                    .child(
                                        div()
                                            .text_sm()
                                            .font_weight(FontWeight::MEDIUM)
                                            .text_color(rgb(INK_PRIMARY))
                                            .child(obj.key.clone()),
                                    )
                                    .child(
                                        div()
                                            .text_xs()
                                            .text_color(rgb(INK_MUTED))
                                            .child(meta_line),
                                    ),
                            ),
                    )
                    .child(
                        div()
                            .flex()
                            .flex_row()
                            .items_center()
                            .gap_6()
                            .child(
                                div()
                                    .w(px(72.0))
                                    .text_xs()
                                    .text_color(rgb(INK_SECONDARY))
                                    .child(format_bytes(obj.size)),
                            )
                            .child(
                                div()
                                    .w(px(104.0))
                                    .flex()
                                    .flex_row()
                                    .items_center()
                                    .child(soft_chip(
                                        if tech {
                                            format!("{} shards", obj.shards.len())
                                        } else {
                                            "Protected".to_string()
                                        },
                                        TINT_GREEN_BG,
                                        TINT_GREEN_BD,
                                        SEM_GREEN,
                                    )),
                            )
                            .child(actions),
                    );

                table = table.child(row);
            }
        }

        page = page.child(table);

        // Compact Living Hive Preview Card (60fps Metal GPU honeycomb & animated bees!)
        let cells_compact = self.hive_cells();
        let t = self.anim_time();
        let burst = self.burst_intensity();

        page = page.child(
            div()
                .id("mini-hive-preview")
                .cursor_pointer()
                .rounded(px(12.0))
                .bg(rgb(SURFACE_WELL))
                .border_1()
                .border_color(rgb(BORDER_SUBTLE))
                .hover(|s| s.border_color(rgba(TINT_AMBER_BD)))
                .overflow_hidden()
                .flex()
                .flex_col()
                .on_click(cx.listener(|this, _, _, cx| {
                    this.active_tab = NavTab::Hive;
                    this.refresh();
                    cx.notify();
                }))
                .child(
                    div()
                        .px_4()
                        .py(px(8.0))
                        .border_b_1()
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
                                .child(div().w(px(7.0)).h(px(7.0)).rounded_full().bg(rgb(SEM_AMBER)))
                                .child(
                                    div()
                                        .text_xs()
                                        .font_weight(FontWeight::SEMIBOLD)
                                        .text_color(rgb(INK_PRIMARY))
                                        .child(if tech {
                                            "Live Hive Organism"
                                        } else {
                                            "Your Living Hive"
                                        }),
                                )
                                .child(
                                    div()
                                        .text_xs()
                                        .text_color(rgb(INK_MUTED))
                                        .child(if tech {
                                            format!(
                                                "{}/{} hosts active · {} shards in motion",
                                                self.status.alive_nodes,
                                                self.status.total_nodes,
                                                self.status.total_shards_stored
                                            )
                                        } else {
                                            format!(
                                                "{} bees actively guarding and backing up your files",
                                                self.status.alive_nodes
                                            )
                                        }),
                                ),
                        )
                        .child(
                            div()
                                .text_xs()
                                .text_color(rgb(SEM_AMBER))
                                .child(if tech { "Open Colony ->" } else { "Watch Hive ->" }),
                        ),
                )
                .child(
                    div()
                        .w_full()
                        .h(px(150.0))
                        .child(render_hive_canvas(cells_compact, t, burst, true)),
                ),
        );

        // Engineering SLA Row shown in Pro / Tech mode only
        if tech {
            page = page.child(
                div()
                    .flex()
                    .flex_row()
                    .gap_3()
                    .w_full()
                    .child(stat_tile(
                        "Durability",
                        format!("{:.1} Nines", self.status.durability.durability_nines),
                        format!(
                            "{} · tolerates {} node failures",
                            self.status.durability.profile.label(),
                            self.status.durability.max_simultaneous_losses
                        ),
                        if self.status.durability.meets_eleven_nines {
                            SEM_GREEN
                        } else {
                            SEM_AMBER
                        },
                    ))
                    .child(stat_tile(
                        "Availability",
                        format!("{:.4}%", self.status.durability.availability_percent),
                        format!(
                            "{}/{} hosts online · {:.1} nines",
                            self.status.alive_nodes,
                            self.status.total_nodes,
                            self.status.durability.availability_nines
                        ),
                        SEM_CYAN,
                    ))
                    .child(stat_tile(
                        "Read Latency (p99)",
                        format!("{:.2} ms", self.status.latency.p99_ms),
                        format!(
                            "p50 {:.2}ms · L1 cache {:.0}%",
                            self.status.latency.p50_ms,
                            self.status.cache.hit_rate * 100.0
                        ),
                        ACCENT_PRIMARY,
                    )),
            );
        }

        page
    }

    // =========================================================================
    // VIEW 1B: BitTorrent-Style Swarm Groups (Magnet Invites, Metadata Torrents & Devices)
    // =========================================================================
    pub(crate) fn render_groups_view(&self, cx: &mut Context<Self>) -> impl IntoElement {
        let tech = self.is_tech();
        let mut page = div().flex().flex_col().gap_5().w_full();

        if let Some(tp) = self.core.active_transfer() {
            page = page.child(
                panel()
                    .px_4()
                    .py_3()
                    .gap_2()
                    .border_color(rgba(TINT_INDIGO_BD))
                    .child(
                        div()
                            .flex()
                            .flex_row()
                            .items_center()
                            .justify_between()
                            .child(
                                div()
                                    .text_sm()
                                    .font_weight(FontWeight::MEDIUM)
                                    .text_color(rgb(INK_PRIMARY))
                                    .child(tp.title),
                            )
                            .child(
                                div()
                                    .text_xs()
                                    .text_color(rgb(INK_MUTED))
                                    .child(format!("{:.0}%", tp.fraction * 100.0)),
                            ),
                    )
                    .child(
                        div()
                            .text_xs()
                            .text_color(rgb(INK_SECONDARY))
                            .child(tp.detail),
                    )
                    .child(progress_meter(tp.fraction, ACCENT_PRIMARY)),
            );
        }

        // How it works banner (calm & crystal clear)
        page = page.child(
            panel()
                .px_5()
                .py_4()
                .flex_row()
                .items_center()
                .justify_between()
                .child(
                    div()
                        .flex()
                        .flex_col()
                        .gap(px(3.0))
                        .child(
                            div()
                                .text_sm()
                                .font_weight(FontWeight::SEMIBOLD)
                                .text_color(rgb(INK_PRIMARY))
                                .child(if tech {
                                    "BitTorrent-Style S3 Groups (Decentralized Metadata Torrents)"
                                } else {
                                    "Private Peer-to-Peer Groups"
                                }),
                        )
                        .child(
                            div()
                                .text_xs()
                                .text_color(rgb(INK_MUTED))
                                .child(if tech {
                                    "Every group encrypts buckets with its own AES-256-GCM secret, chunks metadata into 16 KiB BLAKE3 torrent pieces (info_hash), and syncs across joined devices via PEX, Bitfields & rarest-first seeding."
                                } else {
                                    "Create a group and share its private invite link with your other Macs or friends. Any device that joins automatically syncs and helps keep every file fast and safe."
                                }),
                        ),
                )
                .child(soft_chip(
                    if tech { "BEP-9 + PEX + LPD" } else { "End-to-End Private" },
                    TINT_AMBER_BG,
                    TINT_AMBER_BD,
                    SEM_AMBER,
                )),
        );

        if self.groups.is_empty() {
            return page.child(
                panel().p_6().items_center().gap_2().child(
                    div()
                        .text_sm()
                        .text_color(rgb(INK_SECONDARY))
                        .child("No groups yet. Click '+ Create Group' above to start a swarm group."),
                ),
            );
        }

        for (gidx, ov) in self.groups.iter().enumerate() {
            let g = &ov.group;
            let gid_add = g.id.clone();
            let gid_sync = g.id.clone();
            let magnet_copy = ov.magnet_uri.clone();
            let primary_bucket = g
                .buckets
                .first()
                .cloned()
                .unwrap_or_else(|| self.selected_bucket.clone());
            let b_open = primary_bucket.clone();

            let short_info = &g.metadata_torrent.metadata_info_hash
                [..12.min(g.metadata_torrent.metadata_info_hash.len())];

            let mut card = panel()
                .p_5()
                .gap_4()
                .child(
                    // Group Title + Action Buttons Row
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
                                .child(div().w(px(8.0)).h(px(8.0)).rounded_full().bg(rgb(SEM_AMBER)))
                                .child(
                                    div()
                                        .text_base()
                                        .font_weight(FontWeight::SEMIBOLD)
                                        .text_color(rgb(INK_PRIMARY))
                                        .child(g.name.clone()),
                                )
                                .child(soft_chip(
                                    format!("Seeding {:.0}%", ov.local_seed_percent),
                                    TINT_GREEN_BG,
                                    TINT_GREEN_BD,
                                    SEM_GREEN,
                                ))
                                .child(neutral_chip(format!(
                                    "{} device{}",
                                    g.devices.len(),
                                    if g.devices.len() == 1 { "" } else { "s" }
                                ))),
                        )
                        .child(
                            div()
                                .flex()
                                .flex_row()
                                .items_center()
                                .gap_2()
                                .child(
                                    div()
                                        .id(SharedString::from(format!("grp-open-{gidx}")))
                                        .cursor_pointer()
                                        .px_3()
                                        .py(px(5.0))
                                        .rounded(px(7.0))
                                        .bg(rgb(SURFACE_RAISED))
                                        .hover(|s| s.bg(rgb(SURFACE_HOVER)))
                                        .border_1()
                                        .border_color(rgb(BORDER_SUBTLE))
                                        .text_xs()
                                        .text_color(rgb(INK_PRIMARY))
                                        .on_click(cx.listener(move |this, _, _, cx| {
                                            this.selected_bucket = b_open.clone();
                                            this.active_tab = NavTab::Buckets;
                                            this.refresh();
                                            cx.notify();
                                        }))
                                        .child("Open Files"),
                                )
                                .child(
                                    div()
                                        .id(SharedString::from(format!("grp-dev-{gidx}")))
                                        .cursor_pointer()
                                        .px_3()
                                        .py(px(5.0))
                                        .rounded(px(7.0))
                                        .bg(rgb(SURFACE_RAISED))
                                        .hover(|s| s.bg(rgb(SURFACE_HOVER)))
                                        .border_1()
                                        .border_color(rgb(BORDER_SUBTLE))
                                        .text_xs()
                                        .text_color(rgb(INK_SECONDARY))
                                        .on_click(cx.listener(move |this, _, _, cx| {
                                            this.action_add_group_device(&gid_add, cx);
                                        }))
                                        .child("+ Add Device"),
                                )
                                .child(
                                    div()
                                        .id(SharedString::from(format!("grp-sync-{gidx}")))
                                        .cursor_pointer()
                                        .px_3()
                                        .py(px(5.0))
                                        .rounded(px(7.0))
                                        .bg(rgb(SURFACE_RAISED))
                                        .hover(|s| s.bg(rgb(SURFACE_HOVER)))
                                        .border_1()
                                        .border_color(rgb(BORDER_SUBTLE))
                                        .text_xs()
                                        .text_color(rgb(SEM_CYAN))
                                        .on_click(cx.listener(move |this, _, _, cx| {
                                            this.action_sync_group(&gid_sync, cx);
                                        }))
                                        .child("Sync"),
                                )
                                .child(
                                    div()
                                        .id(SharedString::from(format!("grp-copy-{gidx}")))
                                        .cursor_pointer()
                                        .px_3()
                                        .py(px(5.0))
                                        .rounded(px(7.0))
                                        .bg(rgba(TINT_AMBER_BG))
                                        .hover(|s| s.bg(rgba(TINT_AMBER_BD)))
                                        .border_1()
                                        .border_color(rgba(TINT_AMBER_BD))
                                        .text_xs()
                                        .font_weight(FontWeight::SEMIBOLD)
                                        .text_color(rgb(SEM_AMBER))
                                        .on_click(cx.listener(move |this, _, _, cx| {
                                            this.action_copy_text(
                                                magnet_copy.clone(),
                                                "Copied s3fly:// group invite link to clipboard",
                                                cx,
                                            );
                                        }))
                                        .child("Copy Invite Link"),
                                ),
                        ),
                );

            // BitTorrent Metadata Torrent Strip (Pro/Tech shows info_hash, rev, pieces; Simple shows clean invite well)
            if tech {
                card = card.child(
                    div()
                        .px_3()
                        .py_2()
                        .rounded(px(8.0))
                        .bg(rgb(SURFACE_WELL))
                        .border_1()
                        .border_color(rgb(BORDER_SUBTLE))
                        .flex()
                        .flex_col()
                        .gap_1()
                        .child(
                            div()
                                .flex()
                                .flex_row()
                                .items_center()
                                .justify_between()
                                .text_xs()
                                .child(
                                    div()
                                        .font_weight(FontWeight::MEDIUM)
                                        .text_color(rgb(SEM_CYAN))
                                        .child(format!(
                                            "metadata_info_hash: {short_info}..  ·  rev #{}  ·  bucket: {}",
                                            g.metadata_torrent.revision, primary_bucket
                                        )),
                                )
                                .child(
                                    div()
                                        .text_color(rgb(INK_MUTED))
                                        .child(format!(
                                            "{} meta pieces (16 KiB) · {} object shards · min replicas: {}",
                                            ov.metadata_pieces,
                                            ov.object_pieces,
                                            ov.rarest_piece_replicas
                                        )),
                                ),
                        )
                        .child(
                            div()
                                .text_xs()
                                .text_color(rgb(INK_MUTED))
                                .child(ov.magnet_uri.clone()),
                        ),
                );
            } else {
                card = card.child(
                    div()
                        .px_3()
                        .py_2()
                        .rounded(px(8.0))
                        .bg(rgb(SURFACE_WELL))
                        .border_1()
                        .border_color(rgb(BORDER_SUBTLE))
                        .flex()
                        .flex_row()
                        .items_center()
                        .justify_between()
                        .child(
                            div()
                                .text_xs()
                                .text_color(rgb(INK_MUTED))
                                .child(format!(
                                    "Shared space: '{}'  ·  Invite link ready to copy for your other devices",
                                    primary_bucket
                                )),
                        )
                        .child(soft_chip(
                            format!("{} synced pieces", ov.total_pieces),
                            TINT_INDIGO_BG,
                            TINT_INDIGO_BD,
                            0x818cf8,
                        )),
                );
            }

            // Connected Devices & BitTorrent Piece Bitfields List
            let mut dev_list = div().flex().flex_col().gap_2().child(
                div()
                    .text_xs()
                    .font_weight(FontWeight::SEMIBOLD)
                    .text_color(rgb(INK_MUTED))
                    .child(if tech {
                        "SWARM PEERS & PIECE BITFIELDS (PEX)"
                    } else {
                        "DEVICES IN THIS GROUP"
                    }),
            );

            for dev in g.devices.values() {
                let ratio = dev.seed_ratio(ov.total_pieces);
                let pct = ratio * 100.0;
                dev_list = dev_list.child(
                    div()
                        .px_3()
                        .py_2()
                        .rounded(px(8.0))
                        .bg(rgb(SURFACE_WELL))
                        .border_1()
                        .border_color(rgb(BORDER_SUBTLE))
                        .flex()
                        .flex_col()
                        .gap(px(5.0))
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
                                                .w(px(7.0))
                                                .h(px(7.0))
                                                .rounded_full()
                                                .bg(rgb(if dev.online {
                                                    SEM_GREEN
                                                } else {
                                                    SEM_RED
                                                })),
                                        )
                                        .child(
                                            div()
                                                .text_xs()
                                                .font_weight(FontWeight::MEDIUM)
                                                .text_color(rgb(INK_PRIMARY))
                                                .child(dev.device_name.clone()),
                                        )
                                        .child(neutral_chip(if dev.is_local {
                                            "This Mac / LAN".to_string()
                                        } else {
                                            dev.addr.clone()
                                        })),
                                )
                                .child(
                                    div()
                                        .text_xs()
                                        .text_color(rgb(if pct >= 99.0 {
                                            SEM_GREEN
                                        } else {
                                            SEM_AMBER
                                        }))
                                        .child(if tech {
                                            format!(
                                                "{:.0}% Seeding ({}/{} pieces)",
                                                pct,
                                                dev.have_pieces.len().min(ov.total_pieces),
                                                ov.total_pieces
                                            )
                                        } else if pct >= 99.0 {
                                            "Synced & Seeding".to_string()
                                        } else {
                                            format!("Syncing {:.0}%", pct)
                                        }),
                                ),
                        )
                        .child(progress_meter(
                            ratio,
                            if pct >= 99.0 { SEM_GREEN } else { SEM_AMBER },
                        )),
                );
            }

            card = card.child(dev_list);
            page = page.child(card);
        }

        page
    }

    // =========================================================================
    // VIEW 2: Live Hive (Simple serene overview OR Pro Swarm Colony + Chaos Lab)
    // =========================================================================
    pub(crate) fn render_hive_view(&self, cx: &mut Context<Self>) -> impl IntoElement {
        let tech = self.is_tech();
        let mut page = div().flex().flex_col().gap_5().w_full();

        // Hero 60fps Metal GPU Animated Honeycomb & Bees Stage!
        let cells = self.hive_cells();
        let t = self.anim_time();
        let burst = self.burst_intensity();

        page = page.child(
            div()
                .rounded(px(14.0))
                .bg(rgb(SURFACE_WELL))
                .border_1()
                .border_color(rgb(BORDER_STRONG))
                .overflow_hidden()
                .flex()
                .flex_col()
                .child(
                    div()
                        .px_4()
                        .py_3()
                        .border_b_1()
                        .border_color(rgb(BORDER_SUBTLE))
                        .bg(rgb(SURFACE_CARD))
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
                                .child(div().w(px(8.0)).h(px(8.0)).rounded_full().bg(rgb(SEM_AMBER)))
                                .child(
                                    div()
                                        .text_sm()
                                        .font_weight(FontWeight::SEMIBOLD)
                                        .text_color(rgb(INK_PRIMARY))
                                        .child(if tech {
                                            "Living Honeycomb Colony"
                                        } else {
                                            "Your Self-Healing Hive"
                                        }),
                                )
                                .child(soft_chip(
                                    if tech {
                                        format!(
                                            "{} · {:.1} Nines",
                                            self.status.durability.profile.label(),
                                            self.status.durability.durability_nines
                                        )
                                    } else {
                                        "99.999999999%+ Safe".to_string()
                                    },
                                    TINT_AMBER_BG,
                                    TINT_AMBER_BD,
                                    SEM_AMBER,
                                )),
                        )
                        .child(
                            div()
                                .flex()
                                .flex_row()
                                .items_center()
                                .gap_3()
                                .child(
                                    div()
                                        .flex()
                                        .flex_row()
                                        .items_center()
                                        .gap(px(5.0))
                                        .child(div().w(px(7.0)).h(px(7.0)).rounded_full().bg(rgb(SEM_AMBER)))
                                        .child(div().text_xs().text_color(rgb(INK_SECONDARY)).child(
                                            if tech { "Foragers" } else { "Worker Bees" },
                                        )),
                                )
                                .child(
                                    div()
                                        .flex()
                                        .flex_row()
                                        .items_center()
                                        .gap(px(5.0))
                                        .child(div().w(px(7.0)).h(px(7.0)).rounded_full().bg(rgb(SEM_CYAN)))
                                        .child(div().text_xs().text_color(rgb(INK_SECONDARY)).child(
                                            if tech { "Macrophages" } else { "Healers" },
                                        )),
                                )
                                .child(
                                    div()
                                        .flex()
                                        .flex_row()
                                        .items_center()
                                        .gap(px(5.0))
                                        .child(div().w(px(7.0)).h(px(7.0)).rounded_full().bg(rgb(SEM_PURPLE)))
                                        .child(div().text_xs().text_color(rgb(INK_SECONDARY)).child(
                                            if tech { "Immune Guards" } else { "Guards" },
                                        )),
                                ),
                        ),
                )
                .child(
                    div()
                        .w_full()
                        .h(px(if tech { 310.0 } else { 360.0 }))
                        .child(render_hive_canvas(cells, t, burst, false)),
                ),
        );

        // Simple Mode: Clean, human-friendly summary without Chaos/Engineering noise
        if !tech {
            return page
                .child(
                    div()
                        .flex()
                        .flex_row()
                        .gap_3()
                        .child(stat_tile(
                            "File Safety",
                            "99.999999999%+".into(),
                            format!(
                                "Files survive even if {} storage cells fail at once",
                                self.status.durability.max_simultaneous_losses
                            ),
                            SEM_GREEN,
                        ))
                        .child(stat_tile(
                            "Active Hive Cells",
                            format!("{} of {}", self.status.alive_nodes, self.status.total_nodes),
                            "Working together across independent cells".into(),
                            SEM_AMBER,
                        ))
                        .child(stat_tile(
                            "Self-Healing & Defense",
                            "Active".into(),
                            format!(
                                "{} automatic repairs completed · ransomware protected",
                                self.status.total_heals
                            ),
                            SEM_CYAN,
                        )),
                )
                .child(
                    panel()
                        .px_4()
                        .py_3()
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
                                        .text_sm()
                                        .font_weight(FontWeight::MEDIUM)
                                        .text_color(rgb(INK_PRIMARY))
                                        .child("Want chaos testing, AI Cortex tuning, or S3 API access?"),
                                )
                                .child(
                                    div()
                                        .text_xs()
                                        .text_color(rgb(INK_MUTED))
                                        .child("Flip the mode knob in Settings to unlock Pro / Tech tools anytime."),
                                ),
                        )
                        .child(
                            div()
                                .id("simple-goto-settings")
                                .cursor_pointer()
                                .px_3()
                                .py(px(6.0))
                                .rounded(px(8.0))
                                .bg(rgb(SURFACE_RAISED))
                                .hover(|s| s.bg(rgb(SURFACE_HOVER)))
                                .border_1()
                                .border_color(rgb(BORDER_STRONG))
                                .text_xs()
                                .font_weight(FontWeight::MEDIUM)
                                .text_color(rgb(INK_PRIMARY))
                                .on_click(cx.listener(|this, _, _, cx| {
                                    this.active_tab = NavTab::Settings;
                                    cx.notify();
                                }))
                                .child("Open Settings"),
                        ),
                );
        }

        // Pro / Tech Mode: Full Swarm KPIs + Chaos Lab + Interactive Host Cards + Events
        page = page.child(
            div()
                .flex()
                .flex_row()
                .gap_3()
                .child(stat_tile(
                    "Active Hosts",
                    format!("{}/{}", self.status.alive_nodes, self.status.total_nodes),
                    format!(
                        "{} dead · {} quarantined",
                        self.status.dead_nodes, self.status.quarantined_nodes
                    ),
                    SEM_GREEN,
                ))
                .child(stat_tile(
                    "Shards Stored",
                    format!("{}", self.status.total_shards_stored),
                    format!("{} degraded awaiting heal", self.status.degraded_shards),
                    SEM_CYAN,
                ))
                .child(stat_tile(
                    "Self-Repairs",
                    format!("{}", self.status.total_heals),
                    format!("{} viral mitosis clones", self.status.viral_mitosis_clones),
                    SEM_PURPLE,
                )),
        );

        page = page.child(
            panel()
                .px_4()
                .py_3()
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
                                .text_sm()
                                .font_weight(FontWeight::SEMIBOLD)
                                .text_color(rgb(INK_PRIMARY))
                                .child("Fault Injection & Self-Repair Lab"),
                        )
                        .child(
                            div()
                                .text_xs()
                                .text_color(rgb(INK_MUTED))
                                .child("Kill up to 4 hosts or corrupt shards on disk — reads stay online and cyan Macrophage bees repair autonomously."),
                        ),
                )
                .child(
                    div()
                        .flex()
                        .flex_row()
                        .gap_2()
                        .child(
                            div()
                                .id("btn-inject-rot")
                                .cursor_pointer()
                                .px_3()
                                .py(px(6.0))
                                .rounded(px(8.0))
                                .bg(rgba(TINT_RED_BG))
                                .hover(|s| s.bg(rgba(TINT_RED_BD)))
                                .border_1()
                                .border_color(rgba(TINT_RED_BD))
                                .text_xs()
                                .font_weight(FontWeight::MEDIUM)
                                .text_color(rgb(SEM_RED))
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
                                .py(px(6.0))
                                .rounded(px(8.0))
                                .bg(rgba(TINT_GREEN_BG))
                                .hover(|s| s.bg(rgba(TINT_GREEN_BD)))
                                .border_1()
                                .border_color(rgba(TINT_GREEN_BD))
                                .text_xs()
                                .font_weight(FontWeight::MEDIUM)
                                .text_color(rgb(SEM_GREEN))
                                .on_click(cx.listener(|this, _, _, cx| {
                                    this.action_heal_swarm(cx);
                                }))
                                .child("Heal Swarm"),
                        ),
                ),
        );

        let mut grid = div().flex().flex_col().gap_3().w_full();
        for pair in self.nodes.chunks(2) {
            let mut row = div().flex().flex_row().gap_3().w_full();
            for node in pair {
                let (chip, dot_color) = match node.state {
                    NodeState::Alive => (
                        soft_chip("Online", TINT_GREEN_BG, TINT_GREEN_BD, SEM_GREEN),
                        SEM_GREEN,
                    ),
                    NodeState::Suspect => (
                        soft_chip("Suspect", TINT_AMBER_BG, TINT_AMBER_BD, SEM_AMBER),
                        SEM_AMBER,
                    ),
                    NodeState::Dead => (
                        soft_chip("Offline", TINT_RED_BG, TINT_RED_BD, SEM_RED),
                        SEM_RED,
                    ),
                    NodeState::Quarantined => (
                        soft_chip("Quarantined", TINT_PURPLE_BG, TINT_PURPLE_BD, SEM_PURPLE),
                        SEM_PURPLE,
                    ),
                };

                let nid = node.id.clone();
                let cur_state = node.state;
                let is_up = node.state == NodeState::Alive;

                row = row.child(
                    panel()
                        .flex_1()
                        .p_4()
                        .gap_3()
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
                                                .w(px(7.0))
                                                .h(px(7.0))
                                                .rounded_full()
                                                .bg(rgb(dot_color)),
                                        )
                                        .child(
                                            div()
                                                .text_sm()
                                                .font_weight(FontWeight::SEMIBOLD)
                                                .text_color(rgb(INK_PRIMARY))
                                                .child(node.id.clone()),
                                        )
                                        .child(neutral_chip(node.zone.clone()))
                                        .child(chip),
                                )
                                .child(
                                    div()
                                        .id(SharedString::from(format!("node-act-{}", node.id)))
                                        .cursor_pointer()
                                        .px_2()
                                        .py(px(4.0))
                                        .rounded(px(6.0))
                                        .bg(rgb(SURFACE_RAISED))
                                        .hover(|s| {
                                            if is_up {
                                                s.bg(rgba(TINT_RED_BG)).text_color(rgb(SEM_RED))
                                            } else {
                                                s.bg(rgba(TINT_GREEN_BG)).text_color(rgb(SEM_GREEN))
                                            }
                                        })
                                        .border_1()
                                        .border_color(rgb(BORDER_SUBTLE))
                                        .text_xs()
                                        .text_color(rgb(INK_SECONDARY))
                                        .on_click(cx.listener(move |this, _, _, cx| {
                                            this.action_toggle_node(&nid, cur_state, cx);
                                        }))
                                        .child(if is_up { "Take Offline" } else { "Bring Online" }),
                                ),
                        )
                        .child(
                            div()
                                .flex()
                                .flex_row()
                                .justify_between()
                                .text_xs()
                                .text_color(rgb(INK_MUTED))
                                .child(format!(
                                    "{:.2} ms RTT  ·  {} shards ({})",
                                    node.ewma_rtt_ms,
                                    node.shard_count,
                                    format_bytes(node.bytes_stored)
                                ))
                                .child(format!(
                                    "Trust {:.0}%  ·  Pheromone {:.0}%",
                                    node.trust_score * 100.0,
                                    node.pheromone_score * 100.0
                                )),
                        )
                        .child(progress_meter(node.trust_score, dot_color)),
                );
            }
            grid = grid.child(row);
        }
        page = page.child(grid);

        let mut ev_panel = panel().p_4().gap_2().child(
            div()
                .text_xs()
                .font_weight(FontWeight::SEMIBOLD)
                .text_color(rgb(INK_MUTED))
                .child("RECENT COLONY EVENTS"),
        );

        for ev in self.events.iter().take(8) {
            let (bg, bd, ink) = match ev.kind {
                OrganismEventKind::NodeJoined | OrganismEventKind::NodeRevived => {
                    (TINT_GREEN_BG, TINT_GREEN_BD, SEM_GREEN)
                }
                OrganismEventKind::ShardHealed | OrganismEventKind::ViralMitosis => {
                    (TINT_CYAN_BG, TINT_CYAN_BD, SEM_CYAN)
                }
                OrganismEventKind::CortexMutation => (TINT_PURPLE_BG, TINT_PURPLE_BD, SEM_PURPLE),
                OrganismEventKind::CortexRollback | OrganismEventKind::NodeSuspected => {
                    (TINT_AMBER_BG, TINT_AMBER_BD, SEM_AMBER)
                }
                _ => (TINT_RED_BG, TINT_RED_BD, SEM_RED),
            };
            ev_panel = ev_panel.child(
                div()
                    .flex()
                    .flex_row()
                    .items_center()
                    .gap_3()
                    .py(px(3.0))
                    .child(
                        div()
                            .text_xs()
                            .text_color(rgb(INK_MUTED))
                            .child(ev.timestamp.format("%H:%M:%S").to_string()),
                    )
                    .child(soft_chip(format!("{:?}", ev.kind), bg, bd, ink))
                    .child(
                        div()
                            .text_xs()
                            .text_color(rgb(INK_SECONDARY))
                            .child(ev.message.clone()),
                    ),
            );
        }

        page.child(ev_panel)
    }

    // =========================================================================
    // VIEW 3: AI Cortex Self-Improvement Loop (Tech mode)
    // =========================================================================
    pub(crate) fn render_cortex_view(&self, _cx: &mut Context<Self>) -> impl IntoElement {
        let cortex = &self.status.cortex;
        let g = &cortex.active_genome;

        let mut page = div().flex().flex_col().gap_5().w_full();

        page = page.child(
            div()
                .flex()
                .flex_row()
                .gap_3()
                .child(stat_tile(
                    "Generation",
                    format!("Gen #{}", cortex.generation),
                    format!("{} rollbacks preserved SLA", cortex.rollbacks),
                    SEM_PURPLE,
                ))
                .child(stat_tile(
                    "Fitness Score",
                    format!("{:.1}%", cortex.current_fitness * 100.0),
                    format!("Champion best {:.1}%", cortex.best_fitness * 100.0),
                    SEM_GREEN,
                ))
                .child(stat_tile(
                    "Active Genome",
                    g.recommended_profile.label(),
                    format!(
                        "Hedge +{} · {} MB L1 · Scrub {}s",
                        g.hedged_read_fanout, g.hot_cache_mb, g.scrub_interval_secs
                    ),
                    SEM_CYAN,
                )),
        );

        let mut arms_panel = panel().p_4().gap_3().child(
            div()
                .text_xs()
                .font_weight(FontWeight::SEMIBOLD)
                .text_color(rgb(INK_MUTED))
                .child("UCB1 MULTI-ARMED BANDIT REWARD ESTIMATES"),
        );

        for arm in &cortex.bandit_arms {
            arms_panel = arms_panel.child(
                div()
                    .flex()
                    .flex_col()
                    .gap(px(5.0))
                    .child(
                        div()
                            .flex()
                            .flex_row()
                            .justify_between()
                            .text_xs()
                            .child(
                                div()
                                    .font_weight(FontWeight::MEDIUM)
                                    .text_color(rgb(INK_PRIMARY))
                                    .child(arm.arm.name()),
                            )
                            .child(
                                div()
                                    .text_color(rgb(INK_MUTED))
                                    .child(format!(
                                        "{} pulls  ·  reward {:.2}",
                                        arm.pulls, arm.mean_reward
                                    )),
                            ),
                    )
                    .child(progress_meter(arm.mean_reward, SEM_PURPLE)),
            );
        }
        page = page.child(arms_panel);

        let mut log = panel().p_4().gap_2().child(
            div()
                .text_xs()
                .font_weight(FontWeight::SEMIBOLD)
                .text_color(rgb(INK_MUTED))
                .child("EVOLUTION HISTORY"),
        );

        if cortex.history.is_empty() {
            log = log.child(
                div()
                    .py_4()
                    .text_xs()
                    .text_color(rgb(INK_MUTED))
                    .child("Autonomous evolution runs every 12 seconds, or click 'Evolve DNA' in the top right."),
            );
        } else {
            for dec in cortex.history.iter().rev().take(10) {
                log = log.child(
                    div()
                        .px_3()
                        .py_2()
                        .rounded(px(8.0))
                        .bg(rgb(SURFACE_WELL))
                        .border_1()
                        .border_color(rgb(BORDER_SUBTLE))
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
                                        .child(if dec.rolled_back {
                                            soft_chip(
                                                format!("Gen #{} Rollback", dec.generation),
                                                TINT_RED_BG,
                                                TINT_RED_BD,
                                                SEM_RED,
                                            )
                                        } else {
                                            soft_chip(
                                                format!("Gen #{}", dec.generation),
                                                TINT_PURPLE_BG,
                                                TINT_PURPLE_BD,
                                                SEM_PURPLE,
                                            )
                                        })
                                        .child(
                                            div()
                                                .text_xs()
                                                .font_weight(FontWeight::MEDIUM)
                                                .text_color(rgb(INK_PRIMARY))
                                                .child(dec.arm.name()),
                                        ),
                                )
                                .child(
                                    div()
                                        .text_xs()
                                        .text_color(rgb(SEM_GREEN))
                                        .child(format!(
                                            "{:.1}% -> {:.1}%",
                                            dec.fitness_before * 100.0,
                                            dec.fitness_after * 100.0
                                        )),
                                ),
                        )
                        .child(
                            div()
                                .text_xs()
                                .text_color(rgb(INK_SECONDARY))
                                .child(dec.rationale.clone()),
                        ),
                );
            }
        }

        page.child(log)
    }

    // =========================================================================
    // VIEW 4: Adaptive Immune Defense (Tech mode)
    // =========================================================================
    pub(crate) fn render_immune_view(&self, cx: &mut Context<Self>) -> impl IntoElement {
        let imm = &self.status.immune;
        let bucket = self.selected_bucket.clone();

        let mut page = div().flex().flex_col().gap_5().w_full();

        page = page.child(
            div()
                .flex()
                .flex_row()
                .gap_3()
                .child(stat_tile(
                    "Bit-Rot Neutralized",
                    format!("{}", imm.bit_rot_neutralized),
                    "Detected by BLAKE3 · repaired by RS".into(),
                    SEM_GREEN,
                ))
                .child(stat_tile(
                    "Quarantined Peers",
                    format!("{}", imm.quarantined_nodes.len()),
                    format!("{} Byzantine strikes total", imm.byzantine_strikes_total),
                    if imm.quarantined_nodes.is_empty() {
                        SEM_CYAN
                    } else {
                        SEM_RED
                    },
                ))
                .child(stat_tile(
                    "Ransomware Shields",
                    format!("{}", imm.ransomware_shields_triggered),
                    format!("Triggers at {} deletes / 10s", imm.ransomware_delete_threshold),
                    SEM_AMBER,
                ))
                .child(stat_tile(
                    "T-Cell Rate Shield",
                    format!("{} req/s", imm.rate_limit_rps),
                    format!("{} requests throttled", imm.throttled_requests),
                    ACCENT_PRIMARY,
                )),
        );

        page = page.child(
            panel()
                .px_4()
                .py_3()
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
                                .text_sm()
                                .font_weight(FontWeight::SEMIBOLD)
                                .text_color(rgb(INK_PRIMARY))
                                .child("Self-Defense Drills"),
                        )
                        .child(
                            div()
                                .text_xs()
                                .text_color(rgb(INK_MUTED))
                                .child("Simulate a destructive mass-delete storm or disk bit-rot to watch the immune system react."),
                        ),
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
                                .py(px(6.0))
                                .rounded(px(8.0))
                                .bg(rgba(TINT_AMBER_BG))
                                .hover(|s| s.bg(rgba(TINT_AMBER_BD)))
                                .border_1()
                                .border_color(rgba(TINT_AMBER_BD))
                                .text_xs()
                                .font_weight(FontWeight::MEDIUM)
                                .text_color(rgb(SEM_AMBER))
                                .on_click(cx.listener(move |this, _, _, cx| {
                                    this.action_simulate_ransomware(&bucket, cx);
                                }))
                                .child("Simulate Delete Storm"),
                        )
                        .child(
                            div()
                                .id("btn-imm-bitrot")
                                .cursor_pointer()
                                .px_3()
                                .py(px(6.0))
                                .rounded(px(8.0))
                                .bg(rgba(TINT_RED_BG))
                                .hover(|s| s.bg(rgba(TINT_RED_BD)))
                                .border_1()
                                .border_color(rgba(TINT_RED_BD))
                                .text_xs()
                                .font_weight(FontWeight::MEDIUM)
                                .text_color(rgb(SEM_RED))
                                .on_click(cx.listener(|this, _, _, cx| {
                                    this.action_inject_bit_rot(cx);
                                }))
                                .child("Inject Bit-Rot"),
                        ),
                ),
        );

        let mut alerts = panel().p_4().gap_2().child(
            div()
                .text_xs()
                .font_weight(FontWeight::SEMIBOLD)
                .text_color(rgb(INK_MUTED))
                .child("IMMUNE ALERTS"),
        );

        if imm.recent_alerts.is_empty() {
            alerts = alerts.child(
                div()
                    .py_4()
                    .text_xs()
                    .text_color(rgb(SEM_GREEN))
                    .child("All healthy — zero active threats detected."),
            );
        } else {
            for alert in imm.recent_alerts.iter().rev().take(12) {
                alerts = alerts.child(
                    div()
                        .px_3()
                        .py_2()
                        .rounded(px(8.0))
                        .bg(rgb(SURFACE_WELL))
                        .border_1()
                        .border_color(rgb(BORDER_SUBTLE))
                        .flex()
                        .flex_col()
                        .gap(px(3.0))
                        .child(
                            div()
                                .flex()
                                .flex_row()
                                .items_center()
                                .gap_2()
                                .child(soft_chip(
                                    alert.kind.clone(),
                                    TINT_RED_BG,
                                    TINT_RED_BD,
                                    SEM_RED,
                                ))
                                .child(
                                    div()
                                        .text_xs()
                                        .font_weight(FontWeight::MEDIUM)
                                        .text_color(rgb(INK_PRIMARY))
                                        .child(alert.target.clone()),
                                ),
                        )
                        .child(
                            div()
                                .text_xs()
                                .text_color(rgb(INK_SECONDARY))
                                .child(alert.action_taken.clone()),
                        ),
                );
            }
        }

        page.child(alerts)
    }

    // =========================================================================
    // VIEW 5: S3 & Swarm REST API Console (Tech mode)
    // =========================================================================
    pub(crate) fn render_api_view(&self, cx: &mut Context<Self>) -> impl IntoElement {
        let ep = &self.core.endpoint_url;
        let snippets = [
            ("List Buckets (S3 XML)", format!("curl {ep}/")),
            ("Upload a Local File via S3 PUT", format!("curl -X PUT {ep}/hive-media/photo.png --data-binary @/path/to/file.png")),
            ("Download with HTTP Range (206)", format!("curl -H 'Range: bytes=0-31' {ep}/hive-media/welcome-to-s3-fly.txt")),
            ("AWS CLI v2", format!("AWS_ACCESS_KEY_ID=s3flyadmin AWS_SECRET_ACCESS_KEY=s3flysecretkey aws --endpoint-url {ep} s3 ls")),
            ("Live 11-Nines Organism Status (JSON)", format!("curl {ep}/_fly/status | jq")),
            ("Join a Remote Host into the Hive", format!("cargo run -p s3-fly-server -- --node-id bee-02 --bind 127.0.0.1:9001 --zone az-beta --virtual-peers 0 --join {ep}")),
        ];

        let mut list = panel().p_4().gap_3().child(
            div()
                .flex()
                .flex_row()
                .items_center()
                .justify_between()
                .child(
                    div()
                        .text_sm()
                        .font_weight(FontWeight::SEMIBOLD)
                        .text_color(rgb(INK_PRIMARY))
                        .child("S3-Compatible REST XML API & Organism Endpoints"),
                )
                .child(soft_chip(
                    format!("Listening · {ep}"),
                    TINT_GREEN_BG,
                    TINT_GREEN_BD,
                    SEM_GREEN,
                )),
        );

        for (idx, (title, cmd)) in snippets.into_iter().enumerate() {
            let copy_val = cmd.clone();
            list = list.child(
                div()
                    .px_3()
                    .py_2()
                    .rounded(px(8.0))
                    .bg(rgb(SURFACE_WELL))
                    .border_1()
                    .border_color(rgb(BORDER_SUBTLE))
                    .flex()
                    .flex_row()
                    .items_center()
                    .justify_between()
                    .gap_3()
                    .child(
                        div()
                            .flex()
                            .flex_col()
                            .gap(px(3.0))
                            .min_w_0()
                            .flex_1()
                            .child(
                                div()
                                    .text_xs()
                                    .font_weight(FontWeight::MEDIUM)
                                    .text_color(rgb(INK_MUTED))
                                    .child(title),
                            )
                            .child(
                                div()
                                    .text_xs()
                                    .text_color(rgb(INK_PRIMARY))
                                    .child(cmd),
                            ),
                    )
                    .child(
                        div()
                            .id(SharedString::from(format!("copy-snip-{idx}")))
                            .cursor_pointer()
                            .px_2()
                            .py(px(4.0))
                            .rounded(px(6.0))
                            .bg(rgb(SURFACE_RAISED))
                            .hover(|s| s.bg(rgb(SURFACE_HOVER)))
                            .border_1()
                            .border_color(rgb(BORDER_SUBTLE))
                            .text_xs()
                            .text_color(rgb(INK_SECONDARY))
                            .on_click(cx.listener(move |this, _, _, cx| {
                                this.action_copy_text(copy_val.clone(), "Copied command to clipboard", cx);
                            }))
                            .child("Copy"),
                    ),
            );
        }

        div().flex().flex_col().gap_5().w_full().child(list)
    }

    // =========================================================================
    // VIEW 6: Settings (Tactile Simple <-> Pro/Tech Mode Knob & Protection)
    // =========================================================================
    pub(crate) fn render_settings_view(&self, cx: &mut Context<Self>) -> impl IntoElement {
        let tech = self.is_tech();
        let bucket_name = self.selected_bucket.clone();
        let bucket_cfg = self
            .buckets
            .iter()
            .find(|b| b.name == bucket_name)
            .cloned();
        let versioning_on = bucket_cfg
            .as_ref()
            .map(|b| b.versioning == VersioningState::Enabled)
            .unwrap_or(false);
        let sse_on = bucket_cfg
            .as_ref()
            .map(|b| b.encryption.enabled)
            .unwrap_or(true);

        let b_ver = bucket_name.clone();
        let b_sse = bucket_name.clone();
        let ep_copy = self.core.endpoint_url.clone();

        let mut page = div().flex().flex_col().gap_5().w_full();

        // 1. Hero Experience Mode Knob Card (Simple <-> Pro / Tech)
        page = page.child(
            panel()
                .p_5()
                .gap_4()
                .child(
                    div()
                        .flex()
                        .flex_row()
                        .items_center()
                        .justify_between()
                        .child(
                            div()
                                .flex()
                                .flex_col()
                                .gap(px(3.0))
                                .child(
                                    div()
                                        .text_base()
                                        .font_weight(FontWeight::SEMIBOLD)
                                        .text_color(rgb(INK_PRIMARY))
                                        .child("Interface Mode"),
                                )
                                .child(
                                    div()
                                        .text_xs()
                                        .text_color(rgb(INK_MUTED))
                                        .child("Switch cleanly between everyday file storage and the full distributed S3 engineering workbench."),
                                ),
                        )
                        // Tactile Segmented Knob Control
                        .child(
                            div()
                                .flex()
                                .flex_row()
                                .items_center()
                                .gap_3()
                                .child(
                                    div()
                                        .text_xs()
                                        .font_weight(if !tech {
                                            FontWeight::SEMIBOLD
                                        } else {
                                            FontWeight::NORMAL
                                        })
                                        .text_color(rgb(if !tech { SEM_AMBER } else { INK_MUTED }))
                                        .child("Simple"),
                                )
                                .child(
                                    div()
                                        .id("knob-user-mode")
                                        .cursor_pointer()
                                        .on_click(cx.listener(|this, _, _, cx| {
                                            this.toggle_mode(cx);
                                        }))
                                        .child(toggle_knob(tech, ACCENT_PRIMARY)),
                                )
                                .child(
                                    div()
                                        .text_xs()
                                        .font_weight(if tech {
                                            FontWeight::SEMIBOLD
                                        } else {
                                            FontWeight::NORMAL
                                        })
                                        .text_color(rgb(if tech { 0x818cf8 } else { INK_MUTED }))
                                        .child("Pro / Tech"),
                                ),
                        ),
                )
                // Side-by-side Clickable Mode Selection Cards
                .child(
                    div()
                        .flex()
                        .flex_row()
                        .gap_3()
                        .w_full()
                        .child(
                            div()
                                .id("card-mode-simple")
                                .cursor_pointer()
                                .flex_1()
                                .p_4()
                                .rounded(px(10.0))
                                .bg(rgb(if !tech { SURFACE_RAISED } else { SURFACE_WELL }))
                                .hover(|s| s.bg(rgb(SURFACE_RAISED)))
                                .border_1()
                                .border_color(if !tech {
                                    rgba(TINT_AMBER_BD)
                                } else {
                                    rgb(BORDER_SUBTLE).into()
                                })
                                .flex()
                                .flex_col()
                                .gap_2()
                                .on_click(cx.listener(|this, _, _, cx| {
                                    this.set_mode(UserMode::Simple, cx);
                                }))
                                .child(
                                    div()
                                        .flex()
                                        .flex_row()
                                        .items_center()
                                        .justify_between()
                                        .child(
                                            div()
                                                .text_sm()
                                                .font_weight(FontWeight::SEMIBOLD)
                                                .text_color(rgb(INK_PRIMARY))
                                                .child("Simple Mode"),
                                        )
                                        .child(if !tech {
                                            soft_chip("Active", TINT_AMBER_BG, TINT_AMBER_BD, SEM_AMBER)
                                        } else {
                                            neutral_chip("Normal User")
                                        }),
                                )
                                .child(
                                    div()
                                        .text_xs()
                                        .text_color(rgb(INK_SECONDARY))
                                        .child("Calm, jargon-free personal drive. Upload, drag & drop, download, share links, and watch your living bee hive keep every file protected."),
                                ),
                        )
                        .child(
                            div()
                                .id("card-mode-tech")
                                .cursor_pointer()
                                .flex_1()
                                .p_4()
                                .rounded(px(10.0))
                                .bg(rgb(if tech { SURFACE_RAISED } else { SURFACE_WELL }))
                                .hover(|s| s.bg(rgb(SURFACE_RAISED)))
                                .border_1()
                                .border_color(if tech {
                                    rgba(TINT_INDIGO_BD)
                                } else {
                                    rgb(BORDER_SUBTLE).into()
                                })
                                .flex()
                                .flex_col()
                                .gap_2()
                                .on_click(cx.listener(|this, _, _, cx| {
                                    this.set_mode(UserMode::Tech, cx);
                                }))
                                .child(
                                    div()
                                        .flex()
                                        .flex_row()
                                        .items_center()
                                        .justify_between()
                                        .child(
                                            div()
                                                .text_sm()
                                                .font_weight(FontWeight::SEMIBOLD)
                                                .text_color(rgb(INK_PRIMARY))
                                                .child("Pro / Tech Mode"),
                                        )
                                        .child(if tech {
                                            soft_chip("Active", TINT_INDIGO_BG, TINT_INDIGO_BD, 0x818cf8)
                                        } else {
                                            neutral_chip("Engineers")
                                        }),
                                )
                                .child(
                                    div()
                                        .text_xs()
                                        .text_color(rgb(INK_SECONDARY))
                                        .child("Unlocks Reed-Solomon RS(6,4) shards, BLAKE3 verification, Swarm Chaos Lab (kill hosts / inject bit-rot), AI Cortex UCB1 bandit, Immune Defense, and S3 REST API console."),
                                ),
                        ),
                ),
        );

        // 2. Active Space / Bucket Protection Switches (clear & tactile in both modes)
        page = page.child(
            panel()
                .p_5()
                .gap_4()
                .child(
                    div()
                        .text_xs()
                        .font_weight(FontWeight::SEMIBOLD)
                        .text_color(rgb(INK_MUTED))
                        .child(format!(
                            "PROTECTION FOR '{}'",
                            bucket_name.to_uppercase()
                        )),
                )
                .child(
                    div()
                        .flex()
                        .flex_row()
                        .items_center()
                        .justify_between()
                        .py_1()
                        .child(
                            div()
                                .flex()
                                .flex_col()
                                .gap(px(2.0))
                                .child(
                                    div()
                                        .text_sm()
                                        .font_weight(FontWeight::MEDIUM)
                                        .text_color(rgb(INK_PRIMARY))
                                        .child("Version History"),
                                )
                                .child(
                                    div()
                                        .text_xs()
                                        .text_color(rgb(INK_MUTED))
                                        .child("Keep previous versions safely whenever files are overwritten or deleted."),
                                ),
                        )
                        .child(
                            div()
                                .id("set-knob-versioning")
                                .cursor_pointer()
                                .on_click(cx.listener(move |this, _, _, cx| {
                                    this.action_toggle_versioning(&b_ver, cx);
                                }))
                                .child(toggle_knob(versioning_on, SEM_GREEN)),
                        ),
                )
                .child(div().w_full().h(px(1.0)).bg(rgb(BORDER_SUBTLE)))
                .child(
                    div()
                        .flex()
                        .flex_row()
                        .items_center()
                        .justify_between()
                        .py_1()
                        .child(
                            div()
                                .flex()
                                .flex_col()
                                .gap(px(2.0))
                                .child(
                                    div()
                                        .text_sm()
                                        .font_weight(FontWeight::MEDIUM)
                                        .text_color(rgb(INK_PRIMARY))
                                        .child(if tech {
                                            "Server-Side Encryption (SSE-S3 AES-256-GCM)"
                                        } else {
                                            "End-to-End File Encryption"
                                        }),
                                )
                                .child(
                                    div()
                                        .text_xs()
                                        .text_color(rgb(INK_MUTED))
                                        .child("Encrypt every uploaded file before splitting it across the hive."),
                                ),
                        )
                        .child(
                            div()
                                .id("set-knob-encryption")
                                .cursor_pointer()
                                .on_click(cx.listener(move |this, _, _, cx| {
                                    this.action_toggle_encryption(&b_sse, cx);
                                }))
                                .child(toggle_knob(sse_on, ACCENT_PRIMARY)),
                        ),
                )
                .child(div().w_full().h(px(1.0)).bg(rgb(BORDER_SUBTLE)))
                .child(
                    div()
                        .flex()
                        .flex_row()
                        .items_center()
                        .justify_between()
                        .py_1()
                        .child(
                            div()
                                .flex()
                                .flex_col()
                                .gap(px(2.0))
                                .child(
                                    div()
                                        .text_sm()
                                        .font_weight(FontWeight::MEDIUM)
                                        .text_color(rgb(INK_PRIMARY))
                                        .child("Automatic Ransomware & Corruption Shield"),
                                )
                                .child(
                                    div()
                                        .text_xs()
                                        .text_color(rgb(INK_MUTED))
                                        .child("Always active — automatically preserves data during rapid mass deletes and heals corrupted blocks."),
                                ),
                        )
                        .child(soft_chip("Always On", TINT_GREEN_BG, TINT_GREEN_BD, SEM_GREEN)),
                ),
        );

        // 3. Pro / Tech Engine Inspector (only visible when Tech mode is active)
        if tech {
            let g = &self.status.cortex.active_genome;
            page = page.child(
                panel()
                    .p_5()
                    .gap_3()
                    .child(
                        div()
                            .text_xs()
                            .font_weight(FontWeight::SEMIBOLD)
                            .text_color(rgb(INK_MUTED))
                            .child("PRO ENGINE & S3 GATEWAY"),
                    )
                    .child(
                        div()
                            .flex()
                            .flex_row()
                            .items_center()
                            .justify_between()
                            .child(
                                div()
                                    .text_xs()
                                    .text_color(rgb(INK_SECONDARY))
                                    .child(format!(
                                        "Endpoint: {}  ·  Access Key: s3flyadmin  ·  Profile: {}  ·  Hedged Fanout: +{}  ·  L1 Cache: {} MB",
                                        self.core.endpoint_url,
                                        g.recommended_profile.label(),
                                        g.hedged_read_fanout,
                                        g.hot_cache_mb
                                    )),
                            )
                            .child(
                                div()
                                    .id("set-copy-ep")
                                    .cursor_pointer()
                                    .px_2()
                                    .py(px(4.0))
                                    .rounded(px(6.0))
                                    .bg(rgb(SURFACE_RAISED))
                                    .hover(|s| s.bg(rgb(SURFACE_HOVER)))
                                    .border_1()
                                    .border_color(rgb(BORDER_SUBTLE))
                                    .text_xs()
                                    .text_color(rgb(INK_PRIMARY))
                                    .on_click(cx.listener(move |this, _, _, cx| {
                                        this.action_copy_text(
                                            ep_copy.clone(),
                                            "Copied S3 endpoint URL to clipboard",
                                            cx,
                                        );
                                    }))
                                    .child("Copy Endpoint"),
                            ),
                    ),
            );
        }

        page
    }
}
