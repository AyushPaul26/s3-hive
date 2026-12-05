use crate::hive_canvas::render_hive_canvas;
use crate::icons_3d::{render_3d_layered_badge, render_3d_upload_prism};
use crate::theme::*;
use crate::{NavTab, S3FlyDesktopApp, UserMode};
use gpui::{
    div, prelude::*, px, rgb, rgba, Context, ExternalPaths, FontWeight, IntoElement, SharedString,
};
use s3_fly_core::{NodeState, OrganismEventKind, VersioningState};

impl S3FlyDesktopApp {
    // =========================================================================
    // VIEW 1: Files & Buckets (Aero Hive 3D — 3D Upload Prism + 3D Layered File Icons)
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

        let total_space_bytes: u64 = self.objects.iter().map(|o| o.size).sum();

        let mut page = div()
            .flex()
            .flex_col()
            .flex_shrink_0()
            .gap_5()
            .w_full()
            .min_w_0()
            .on_drop(cx.listener(|this, paths: &ExternalPaths, _, cx| {
                this.action_upload_paths(paths.paths().to_vec(), cx);
            }));

        // Clean Section Header Row (Compass calm spatial clarity)
        let mut hdr_right = div().flex().flex_row().items_center().gap_2().flex_shrink_0();
        if tech {
            hdr_right = hdr_right.child(
                div()
                    .id("hdr-bucket-rules")
                    .cursor_pointer()
                    .px_3()
                    .py(px(6.0))
                    .rounded(px(8.0))
                    .bg(if self.show_bucket_settings {
                        rgba(TINT_BLUE_BG)
                    } else {
                        rgba(GLASS_BTN_BG)
                    })
                    .hover(|s| s.bg(rgba(GLASS_BTN_HOVER)))
                    .border_1()
                    .border_color(if self.show_bucket_settings {
                        rgba(TINT_BLUE_BD)
                    } else {
                        rgba(RIM_SUBTLE)
                    })
                    .text_xs()
                    .whitespace_nowrap()
                    .font_weight(FontWeight::MEDIUM)
                    .text_color(rgb(INK_PRIMARY))
                    .on_click(cx.listener(|this, _, _, cx| {
                        this.show_bucket_settings = !this.show_bucket_settings;
                        cx.notify();
                    }))
                    .child("Bucket Rules"),
            );
        }

        page = page.child(
            div()
                .flex()
                .flex_row()
                .flex_shrink_0()
                .items_center()
                .justify_between()
                .gap_4()
                .w_full()
                .child(
                    div()
                        .flex()
                        .flex_col()
                        .gap(px(4.0))
                        .flex_1()
                        .min_w_0()
                        .child(
                            div()
                                .flex()
                                .flex_row()
                                .items_center()
                                .gap_2()
                                .child(
                                    div()
                                        .text_xl()
                                        .font_weight(FontWeight::BOLD)
                                        .text_color(rgb(INK_PRIMARY))
                                        .whitespace_nowrap()
                                        .child(bucket_name.clone()),
                                )
                                .child(soft_chip(
                                    if tech {
                                        rs_label.clone()
                                    } else {
                                        "Encrypted".to_string()
                                    },
                                    TINT_GREEN_BG,
                                    TINT_GREEN_BD,
                                    ACCENT_EMERALD,
                                )),
                        )
                        .child(
                            div()
                                .w_full()
                                .text_xs()
                                .text_color(rgb(INK_SECONDARY))
                                .child(format!(
                                    "{} {}  ·  {} stored",
                                    self.objects.len(),
                                    if tech { "objects" } else { "files" },
                                    format_bytes(total_space_bytes)
                                )),
                        ),
                )
                .child(hdr_right),
        );

        // Optional collapsible Bucket Rules strip (Tech mode)
        if tech && self.show_bucket_settings {
            let b_ver = bucket_name.clone();
            let b_sse = bucket_name.clone();
            let b_demo = bucket_name.clone();
            page = page.child(
                glass_panel()
                    .px_5()
                    .py_3()
                    .flex_row()
                    .items_center()
                    .justify_between()
                    .gap_3()
                    .child(
                        div()
                            .flex()
                            .flex_row()
                            .items_center()
                            .gap_2()
                            .child(neutral_chip(format!("Erasure {rs_label}")))
                            .child(if versioning_on {
                                soft_chip("Versioning On", TINT_GREEN_BG, TINT_GREEN_BD, ACCENT_EMERALD)
                            } else {
                                neutral_chip("Versioning Off")
                            })
                            .child(if sse_on {
                                soft_chip("AES-256-GCM", TINT_BLUE_BG, TINT_BLUE_BD, ACCENT_BLUE)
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
                            .flex_shrink_0()
                            .child(
                                div()
                                    .id("btn-toggle-ver")
                                    .cursor_pointer()
                                    .px_3()
                                    .py(px(5.0))
                                    .rounded(px(8.0))
                                    .bg(rgba(GLASS_BTN_BG))
                                    .hover(|s| s.bg(rgba(GLASS_BTN_HOVER)))
                                    .border_1()
                                    .border_color(rgba(RIM_SUBTLE))
                                    .text_xs()
                                    .text_color(rgb(INK_PRIMARY))
                                    .on_click(cx.listener(move |this, _, _, cx| {
                                        this.action_toggle_versioning(&b_ver, cx);
                                    }))
                                    .child(if versioning_on { "Suspend Versioning" } else { "Enable Versioning" }),
                            )
                            .child(
                                div()
                                    .id("btn-toggle-sse")
                                    .cursor_pointer()
                                    .px_3()
                                    .py(px(5.0))
                                    .rounded(px(8.0))
                                    .bg(rgba(GLASS_BTN_BG))
                                    .hover(|s| s.bg(rgba(GLASS_BTN_HOVER)))
                                    .border_1()
                                    .border_color(rgba(RIM_SUBTLE))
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
                                    .rounded(px(8.0))
                                    .bg(rgba(GLASS_BTN_BG))
                                    .hover(|s| s.bg(rgba(GLASS_BTN_HOVER)))
                                    .border_1()
                                    .border_color(rgba(RIM_SUBTLE))
                                    .text_xs()
                                    .text_color(rgb(INK_SECONDARY))
                                    .on_click(cx.listener(move |this, _, _, cx| {
                                        this.action_upload_demo(&b_demo, cx);
                                    }))
                                    .child("+ Sample File"),
                            ),
                    ),
            );
        }

        // Hero 3D Upload Vault Dropzone (Compass × Apple Arcade floating 3D sculpture)
        let drop_sub = if tech {
            format!(
                "Encrypts with {} and Reed-Solomon encodes ({}) across {} active hosts ({:.1} nines durability).",
                if sse_on { "AES-256-GCM" } else { "Plain" },
                rs_label,
                self.status.alive_nodes,
                self.status.durability.durability_nines
            )
        } else {
            format!(
                "Drag files or folders anywhere onto this window — encrypted automatically across your {}-cell hive.",
                self.status.alive_nodes
            )
        };

        page = page.child(
            div()
                .id("upload-dropzone")
                .cursor_pointer()
                .w_full()
                .flex_shrink_0()
                .px_5()
                .py_4()
                .rounded(px(16.0))
                .bg(rgb(SURFACE_CARD))
                .hover(|s| s.bg(rgb(SURFACE_ELEVATED)).border_color(rgba(TINT_BLUE_BD)))
                .border_1()
                .border_color(rgba(RIM_MEDIUM))
                .shadow(card_shadows())
                .flex()
                .flex_row()
                .items_center()
                .justify_between()
                .gap_4()
                .on_click(cx.listener(|this, _, _, cx| {
                    this.action_pick_and_upload_files(cx);
                }))
                .child(
                    div()
                        .flex()
                        .flex_row()
                        .items_center()
                        .gap_4()
                        .flex_1()
                        .min_w_0()
                        .child(render_3d_upload_prism(self.anim_time()))
                        .child(
                            div()
                                .flex()
                                .flex_col()
                                .gap(px(4.0))
                                .flex_1()
                                .min_w_0()
                                .child(
                                    div()
                                        .w_full()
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
                                        .w_full()
                                        .text_xs()
                                        .text_color(rgb(INK_SECONDARY))
                                        .child(drop_sub),
                                ),
                        ),
                )
                .child(
                    div()
                        .px_4()
                        .py(px(8.0))
                        .rounded(px(9.0))
                        .bg(rgba(GLASS_BTN_BG))
                        .border_1()
                        .border_color(rgba(RIM_MEDIUM))
                        .text_xs()
                        .whitespace_nowrap()
                        .font_weight(FontWeight::SEMIBOLD)
                        .text_color(rgb(INK_PRIMARY))
                        .flex_shrink_0()
                        .child("Choose Files..."),
                ),
        );

        // Non-blocking Live Transfer Progress Card
        if let Some(tp) = self.core.active_transfer() {
            page = page.child(
                glass_panel()
                    .px_5()
                    .py_4()
                    .gap_2()
                    .border_color(rgba(TINT_BLUE_BD))
                    .child(
                        div()
                            .flex()
                            .flex_row()
                            .items_center()
                            .justify_between()
                            .gap_3()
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
                                            .w(px(8.0))
                                            .h(px(8.0))
                                            .rounded_full()
                                            .flex_shrink_0()
                                            .bg(rgb(ACCENT_HONEY)),
                                    )
                                    .child(
                                        div()
                                            .flex_1()
                                            .min_w_0()
                                            .truncate()
                                            .text_sm()
                                            .font_weight(FontWeight::SEMIBOLD)
                                            .text_color(rgb(INK_PRIMARY))
                                            .child(tp.title),
                                    ),
                            )
                            .child(
                                div()
                                    .text_xs()
                                    .font_weight(FontWeight::SEMIBOLD)
                                    .text_color(rgb(ACCENT_BLUE))
                                    .whitespace_nowrap()
                                    .flex_shrink_0()
                                    .child(format!("{:.0}%", tp.fraction * 100.0)),
                            ),
                    )
                    .child(
                        div()
                            .w_full()
                            .text_xs()
                            .text_color(rgb(INK_SECONDARY))
                            .child(tp.detail),
                    )
                    .child(progress_meter(tp.fraction, ACCENT_BLUE)),
            );
        }

        // Dismissible Share Link Panel
        if let Some(link) = self.share_link.clone() {
            let dl_u = link.download_url.clone();
            let pv_u = link.preview_url.clone();
            page = page.child(
                glass_panel()
                    .px_5()
                    .py_4()
                    .gap_3()
                    .border_color(rgba(TINT_CYAN_BD))
                    .child(
                        div()
                            .flex()
                            .flex_row()
                            .items_center()
                            .justify_between()
                            .gap_3()
                            .child(
                                div()
                                    .flex()
                                    .flex_row()
                                    .items_center()
                                    .gap_2()
                                    .flex_1()
                                    .min_w_0()
                                    .child(soft_chip("Link Ready · 5m", TINT_CYAN_BG, TINT_CYAN_BD, ACCENT_CYAN))
                                    .child(
                                        div()
                                            .flex_1()
                                            .min_w_0()
                                            .truncate()
                                            .text_sm()
                                            .font_weight(FontWeight::SEMIBOLD)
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
                                    .flex_shrink_0()
                                    .child(
                                        div()
                                            .id("share-copy-dl")
                                            .cursor_pointer()
                                            .px_3()
                                            .py(px(5.0))
                                            .rounded(px(7.0))
                                            .bg(rgb(ACCENT_BLUE))
                                            .hover(|s| s.bg(rgb(ACCENT_BLUE_HOVER)))
                                            .text_xs()
                                            .font_weight(FontWeight::SEMIBOLD)
                                            .text_color(rgb(INK_PRIMARY))
                                            .on_click(cx.listener(move |this, _, _, cx| {
                                                this.action_copy_text(
                                                    dl_u.clone(),
                                                    "Copied download link to clipboard",
                                                    cx,
                                                );
                                            }))
                                            .child("Copy Download Link"),
                                    )
                                    .child(
                                        div()
                                            .id("share-copy-pv")
                                            .cursor_pointer()
                                            .px_3()
                                            .py(px(5.0))
                                            .rounded(px(7.0))
                                            .bg(rgba(GLASS_BTN_BG))
                                            .hover(|s| s.bg(rgba(GLASS_BTN_HOVER)))
                                            .border_1()
                                            .border_color(rgba(RIM_SUBTLE))
                                            .text_xs()
                                            .text_color(rgb(INK_SECONDARY))
                                            .on_click(cx.listener(move |this, _, _, cx| {
                                                this.action_copy_text(
                                                    pv_u.clone(),
                                                    "Copied inline browser preview link",
                                                    cx,
                                                );
                                            }))
                                            .child("Preview Link"),
                                    )
                                    .child(
                                        div()
                                            .id("share-dismiss")
                                            .cursor_pointer()
                                            .px_2()
                                            .py(px(4.0))
                                            .rounded(px(6.0))
                                            .hover(|s| s.bg(rgba(GLASS_BTN_HOVER)))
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
                            .w_full()
                            .px_3()
                            .py_2()
                            .rounded(px(8.0))
                            .bg(rgb(SURFACE_WELL))
                            .border_1()
                            .border_color(rgba(RIM_SUBTLE))
                            .truncate()
                            .text_xs()
                            .text_color(rgb(INK_MUTED))
                            .child(link.download_url),
                    ),
            );
        }

        // JetBrains Toolbox–Inspired Spacious File List Card with 3D Stacked-Card Badges!
        let mut table = glass_panel().overflow_hidden().child(
            div()
                .px_5()
                .py_3()
                .flex_shrink_0()
                .bg(rgb(SURFACE_WELL))
                .border_b_1()
                .border_color(rgba(RIM_SUBTLE))
                .flex()
                .flex_row()
                .items_center()
                .justify_between()
                .child(
                    div()
                        .text_xs()
                        .font_weight(FontWeight::SEMIBOLD)
                        .text_color(rgb(INK_MUTED))
                        .whitespace_nowrap()
                        .child(format!(
                            "STORED {} ({})",
                            if tech { "OBJECTS" } else { "FILES" },
                            self.objects.len()
                        )),
                )
                .child(
                    div()
                        .text_xs()
                        .font_weight(FontWeight::SEMIBOLD)
                        .text_color(rgb(INK_MUTED))
                        .whitespace_nowrap()
                        .child("SIZE · STATUS · ACTIONS"),
                ),
        );

        if self.objects.is_empty() {
            table = table.child(
                div()
                    .py_12()
                    .flex()
                    .flex_col()
                    .items_center()
                    .justify_center()
                    .gap_2()
                    .child(
                        div()
                            .text_sm()
                            .font_weight(FontWeight::SEMIBOLD)
                            .text_color(rgb(INK_PRIMARY))
                            .child("This space is ready for your files"),
                    )
                    .child(
                        div()
                            .text_xs()
                            .text_color(rgb(INK_MUTED))
                            .child("Click 'Upload Files' or drop any file/folder from Finder onto this window."),
                    ),
            );
        } else {
            for (idx, obj) in self.objects.iter().enumerate() {
                let (kind, back_c, mid_c) = file_badge_style(&obj.key);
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
                    .flex()
                    .flex_row()
                    .items_center()
                    .gap_2()
                    .flex_shrink_0()
                    .child(
                        div()
                            .id(SharedString::from(format!("dl-{idx}")))
                            .cursor_pointer()
                            .px_3()
                            .py(px(5.0))
                            .rounded(px(7.0))
                            .bg(rgba(GLASS_BTN_BG))
                            .hover(|s| s.bg(rgb(ACCENT_BLUE)))
                            .border_1()
                            .border_color(rgba(RIM_SUBTLE))
                            .text_xs()
                            .font_weight(FontWeight::MEDIUM)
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
                            .px_3()
                            .py(px(5.0))
                            .rounded(px(7.0))
                            .bg(rgba(TINT_GREEN_BG))
                            .hover(|s| s.bg(rgba(TINT_GREEN_BD)))
                            .border_1()
                            .border_color(rgba(TINT_GREEN_BD))
                            .text_xs()
                            .font_weight(FontWeight::MEDIUM)
                            .text_color(rgb(ACCENT_EMERALD))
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
                            .px_3()
                            .py(px(5.0))
                            .rounded(px(7.0))
                            .bg(rgba(GLASS_BTN_BG))
                            .hover(|s| s.bg(rgba(GLASS_BTN_HOVER)))
                            .border_1()
                            .border_color(rgba(RIM_SUBTLE))
                            .text_xs()
                            .text_color(rgb(INK_SECONDARY))
                            .on_click(cx.listener(move |this, _, _, cx| {
                                this.action_copy_presign(&b_share, &k_share, cx);
                            }))
                            .child("Share"),
                    )
                    .child(
                        div()
                            .id(SharedString::from(format!("del-{idx}")))
                            .cursor_pointer()
                            .px_2()
                            .py(px(5.0))
                            .rounded(px(7.0))
                            .hover(|s| s.bg(rgba(TINT_RED_BG)).text_color(rgb(ACCENT_ROSE)))
                            .text_xs()
                            .text_color(rgb(INK_MUTED))
                            .on_click(cx.listener(move |this, _, _, cx| {
                                this.action_delete_object(&b_del, &k_del, cx);
                            }))
                            .child("×"),
                    );

                let mut row = div()
                    .px_5()
                    .py_3()
                    .flex_shrink_0()
                    .hover(|s| s.bg(rgb(SURFACE_ELEVATED)))
                    .flex()
                    .flex_row()
                    .items_center()
                    .justify_between()
                    .gap_4();

                if idx > 0 {
                    row = row.border_t_1().border_color(rgba(RIM_SUBTLE));
                }

                row = row
                    .child(
                        div()
                            .flex()
                            .flex_row()
                            .items_center()
                            .gap_3()
                            .flex_1()
                            .min_w_0()
                            .child(render_3d_layered_badge(kind, back_c, mid_c))
                            .child(
                                div()
                                    .flex()
                                    .flex_col()
                                    .gap(px(2.0))
                                    .flex_1()
                                    .min_w_0()
                                    .child(
                                        div()
                                            .w_full()
                                            .truncate()
                                            .text_sm()
                                            .font_weight(FontWeight::SEMIBOLD)
                                            .text_color(rgb(INK_PRIMARY))
                                            .child(obj.key.clone()),
                                    )
                                    .child(
                                        div()
                                            .w_full()
                                            .truncate()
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
                            .gap_4()
                            .flex_shrink_0()
                            .child(
                                div()
                                    .text_xs()
                                    .whitespace_nowrap()
                                    .text_color(rgb(INK_SECONDARY))
                                    .child(format_bytes(obj.size)),
                            )
                            .child(soft_chip(
                                if tech {
                                    format!("{} shards", obj.shards.len())
                                } else {
                                    "Protected".to_string()
                                },
                                TINT_GREEN_BG,
                                TINT_GREEN_BD,
                                ACCENT_EMERALD,
                            ))
                            .child(actions),
                    );

                table = table.child(row);
            }
        }

        page = page.child(table);

        // Compact 3D Perspective Hive Preview Stage (click to jump into full Hive 3D!)
        let cells_compact = self.hive_cells();
        let t = self.anim_time();
        let burst = self.burst_intensity();

        page = page.child(
            div()
                .id("mini-hive-3d")
                .cursor_pointer()
                .flex_shrink_0()
                .w_full()
                .rounded(px(16.0))
                .bg(rgb(VOID_BASE))
                .border_1()
                .border_color(rgba(RIM_SUBTLE))
                .hover(|s| s.border_color(rgba(TINT_GOLD_BD)))
                .shadow(card_shadows())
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
                        .px_5()
                        .py_3()
                        .flex_shrink_0()
                        .bg(rgb(SURFACE_CARD))
                        .border_b_1()
                        .border_color(rgba(RIM_SUBTLE))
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
                                        .w(px(8.0))
                                        .h(px(8.0))
                                        .rounded_full()
                                        .flex_shrink_0()
                                        .bg(rgb(ACCENT_HONEY)),
                                )
                                .child(
                                    div()
                                        .text_xs()
                                        .font_weight(FontWeight::SEMIBOLD)
                                        .text_color(rgb(INK_PRIMARY))
                                        .whitespace_nowrap()
                                        .child("Live 3D Honeycomb Colony"),
                                )
                                .child(
                                    div()
                                        .text_xs()
                                        .text_color(rgb(INK_MUTED))
                                        .whitespace_nowrap()
                                        .child(format!(
                                            "{}/{} 3D cells active",
                                            self.status.alive_nodes, self.status.total_nodes
                                        )),
                                ),
                        )
                        .child(
                            div()
                                .text_xs()
                                .font_weight(FontWeight::MEDIUM)
                                .text_color(rgb(ACCENT_HONEY))
                                .whitespace_nowrap()
                                .child("Enter 3D Hive ->"),
                        ),
                )
                .child(
                    div()
                        .w_full()
                        .h(px(176.0))
                        .flex_shrink_0()
                        .child(render_hive_canvas(cells_compact, t, burst, true)),
                ),
        );

        if tech {
            page = page.child(
                div()
                    .flex()
                    .flex_row()
                    .flex_shrink_0()
                    .gap_4()
                    .w_full()
                    .child(stat_tile(
                        "DURABILITY",
                        format!("{:.1} Nines", self.status.durability.durability_nines),
                        format!(
                            "{} · survives {} host losses",
                            self.status.durability.profile.label(),
                            self.status.durability.max_simultaneous_losses
                        ),
                        ACCENT_EMERALD,
                    ))
                    .child(stat_tile(
                        "AVAILABILITY",
                        format!("{:.4}%", self.status.durability.availability_percent),
                        format!(
                            "{}/{} hosts online · {:.1} nines",
                            self.status.alive_nodes,
                            self.status.total_nodes,
                            self.status.durability.availability_nines
                        ),
                        ACCENT_CYAN,
                    ))
                    .child(stat_tile(
                        "P99 LATENCY",
                        format!("{:.2} ms", self.status.latency.p99_ms),
                        format!(
                            "p50 {:.2}ms · L1 cache {:.0}%",
                            self.status.latency.p50_ms,
                            self.status.cache.hit_rate * 100.0
                        ),
                        ACCENT_BLUE,
                    )),
            );
        }

        page
    }

    // =========================================================================
    // VIEW 2: BitTorrent Swarm Groups (Magnet Invites + 3D Group Badges + Bitfields)
    // =========================================================================
    pub(crate) fn render_groups_view(&self, cx: &mut Context<Self>) -> impl IntoElement {
        let tech = self.is_tech();
        let mut page = div()
            .flex()
            .flex_col()
            .flex_shrink_0()
            .gap_5()
            .w_full()
            .min_w_0();

        page = page.child(
            div()
                .flex()
                .flex_row()
                .flex_shrink_0()
                .items_center()
                .justify_between()
                .gap_4()
                .w_full()
                .child(
                    div()
                        .flex()
                        .flex_col()
                        .gap(px(4.0))
                        .flex_1()
                        .min_w_0()
                        .child(
                            div()
                                .w_full()
                                .text_xl()
                                .font_weight(FontWeight::BOLD)
                                .text_color(rgb(INK_PRIMARY))
                                .child(if tech {
                                    "BitTorrent Swarm Groups"
                                } else {
                                    "Private Groups & Devices"
                                }),
                        )
                        .child(
                            div()
                                .w_full()
                                .text_xs()
                                .text_color(rgb(INK_SECONDARY))
                                .child(if tech {
                                    "16 KiB content-addressed MetadataTorrents, per-group AES-256-GCM keys, PEX, bitfields & rarest-first seeding."
                                } else {
                                    "Share an invite link with any Mac or device — once joined, all devices sync and protect group files automatically."
                                }),
                        ),
                )
                .child(
                    div()
                        .id("grp-join-clip-btn")
                        .cursor_pointer()
                        .px_4()
                        .py(px(7.0))
                        .rounded(px(9.0))
                        .bg(rgba(GLASS_BTN_BG))
                        .hover(|s| s.bg(rgba(GLASS_BTN_HOVER)))
                        .border_1()
                        .border_color(rgba(RIM_MEDIUM))
                        .text_xs()
                        .whitespace_nowrap()
                        .font_weight(FontWeight::SEMIBOLD)
                        .text_color(rgb(INK_PRIMARY))
                        .flex_shrink_0()
                        .on_click(cx.listener(|this, _, _, cx| {
                            this.action_join_group_from_clipboard(cx);
                        }))
                        .child("Join from Clipboard"),
                ),
        );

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

            let mut card = glass_panel().p_5().gap_4().child(
                div()
                    .flex()
                    .flex_row()
                    .flex_shrink_0()
                    .items_center()
                    .justify_between()
                    .gap_4()
                    .w_full()
                    .child(
                        div()
                            .flex()
                            .flex_row()
                            .items_center()
                            .gap_3()
                            .flex_1()
                            .min_w_0()
                            .child(render_3d_layered_badge("GRP", 0xfbbf24, 0xe879f9))
                            .child(
                                div()
                                    .flex()
                                    .flex_col()
                                    .gap(px(3.0))
                                    .flex_1()
                                    .min_w_0()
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
                                                    .text_color(rgb(INK_PRIMARY))
                                                    .whitespace_nowrap()
                                                    .child(g.name.clone()),
                                            )
                                            .child(soft_chip(
                                                format!("Seeding {:.0}%", ov.local_seed_percent),
                                                TINT_GREEN_BG,
                                                TINT_GREEN_BD,
                                                ACCENT_EMERALD,
                                            )),
                                    )
                                    .child(
                                        div()
                                            .w_full()
                                            .text_xs()
                                            .text_color(rgb(INK_MUTED))
                                            .child(if tech {
                                                format!(
                                                    "info_hash:{short_info}.. · rev #{} · {} meta + {} object pieces",
                                                    g.metadata_torrent.revision,
                                                    ov.metadata_pieces,
                                                    ov.object_pieces
                                                )
                                            } else {
                                                format!(
                                                    "Space '{}' · {} connected device(s)",
                                                    primary_bucket,
                                                    g.devices.len()
                                                )
                                            }),
                                    ),
                            ),
                    )
                    .child(
                        div()
                            .flex()
                            .flex_row()
                            .items_center()
                            .gap_2()
                            .flex_shrink_0()
                            .child(
                                div()
                                    .id(SharedString::from(format!("grp-open-{gidx}")))
                                    .cursor_pointer()
                                    .px_3()
                                    .py(px(6.0))
                                    .rounded(px(8.0))
                                    .bg(rgba(GLASS_BTN_BG))
                                    .hover(|s| s.bg(rgba(GLASS_BTN_HOVER)))
                                    .border_1()
                                    .border_color(rgba(RIM_SUBTLE))
                                    .text_xs()
                                    .whitespace_nowrap()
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
                                    .py(px(6.0))
                                    .rounded(px(8.0))
                                    .bg(rgba(GLASS_BTN_BG))
                                    .hover(|s| s.bg(rgba(GLASS_BTN_HOVER)))
                                    .border_1()
                                    .border_color(rgba(RIM_SUBTLE))
                                    .text_xs()
                                    .whitespace_nowrap()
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
                                    .py(px(6.0))
                                    .rounded(px(8.0))
                                    .bg(rgba(TINT_CYAN_BG))
                                    .hover(|s| s.bg(rgba(TINT_CYAN_BD)))
                                    .border_1()
                                    .border_color(rgba(TINT_CYAN_BD))
                                    .text_xs()
                                    .whitespace_nowrap()
                                    .text_color(rgb(ACCENT_CYAN))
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
                                    .py(px(6.0))
                                    .rounded(px(8.0))
                                    .bg(rgba(TINT_GOLD_BG))
                                    .hover(|s| s.bg(rgba(TINT_GOLD_BD)))
                                    .border_1()
                                    .border_color(rgba(TINT_GOLD_BD))
                                    .text_xs()
                                    .whitespace_nowrap()
                                    .font_weight(FontWeight::SEMIBOLD)
                                    .text_color(rgb(ACCENT_HONEY))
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

            if tech {
                card = card.child(
                    div()
                        .w_full()
                        .flex_shrink_0()
                        .px_3()
                        .py_2()
                        .rounded(px(8.0))
                        .bg(rgb(SURFACE_WELL))
                        .border_1()
                        .border_color(rgba(RIM_SUBTLE))
                        .truncate()
                        .text_xs()
                        .text_color(rgb(INK_MUTED))
                        .child(ov.magnet_uri.clone()),
                );
            }

            let mut dev_list = div().flex().flex_col().flex_shrink_0().gap_2().w_full();
            for dev in g.devices.values() {
                let ratio = dev.seed_ratio(ov.total_pieces);
                let pct = ratio * 100.0;
                dev_list = dev_list.child(
                    div()
                        .px_4()
                        .py_3()
                        .flex_shrink_0()
                        .rounded(px(10.0))
                        .bg(rgb(SURFACE_WELL))
                        .border_1()
                        .border_color(rgba(RIM_SUBTLE))
                        .flex()
                        .flex_col()
                        .gap(px(6.0))
                        .child(
                            div()
                                .flex()
                                .flex_row()
                                .items_center()
                                .justify_between()
                                .gap_3()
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
                                                .flex_shrink_0()
                                                .bg(rgb(if dev.online {
                                                    ACCENT_EMERALD
                                                } else {
                                                    ACCENT_ROSE
                                                })),
                                        )
                                        .child(
                                            div()
                                                .text_xs()
                                                .font_weight(FontWeight::SEMIBOLD)
                                                .text_color(rgb(INK_PRIMARY))
                                                .whitespace_nowrap()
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
                                        .font_weight(FontWeight::MEDIUM)
                                        .whitespace_nowrap()
                                        .flex_shrink_0()
                                        .text_color(rgb(if pct >= 99.0 {
                                            ACCENT_EMERALD
                                        } else {
                                            ACCENT_HONEY
                                        }))
                                        .child(if tech {
                                            format!(
                                                "{:.0}% Seeding ({}/{} pieces)",
                                                pct,
                                                dev.have_pieces.len().min(ov.total_pieces),
                                                ov.total_pieces
                                            )
                                        } else {
                                            "Synced & Active".to_string()
                                        }),
                                ),
                        )
                        .child(progress_meter(
                            ratio,
                            if pct >= 99.0 { ACCENT_EMERALD } else { ACCENT_HONEY },
                        )),
                );
            }

            card = card.child(dev_list);
            page = page.child(card);
        }

        page
    }

    // =========================================================================
    // VIEW 3: Hive 3D (Apple Arcade–style 3D Perspective Stage + Extruded Prisms)
    // =========================================================================
    pub(crate) fn render_hive_view(&self, cx: &mut Context<Self>) -> impl IntoElement {
        let tech = self.is_tech();
        let mut page = div()
            .flex()
            .flex_col()
            .flex_shrink_0()
            .gap_5()
            .w_full()
            .min_w_0();

        let cells = self.hive_cells();
        let t = self.anim_time();
        let burst = self.burst_intensity();

        // Hero 3D Perspective Horizon + Extruded 3D Honeycomb Stage
        page = page.child(
            div()
                .flex_shrink_0()
                .w_full()
                .rounded(px(18.0))
                .bg(rgb(VOID_BASE))
                .border_1()
                .border_color(rgba(RIM_MEDIUM))
                .shadow(float_shadows())
                .overflow_hidden()
                .flex()
                .flex_col()
                .child(
                    div()
                        .px_5()
                        .py_3()
                        .flex_shrink_0()
                        .bg(rgb(SURFACE_CARD))
                        .border_b_1()
                        .border_color(rgba(RIM_SUBTLE))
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
                                        .w(px(8.0))
                                        .h(px(8.0))
                                        .rounded_full()
                                        .flex_shrink_0()
                                        .bg(rgb(ACCENT_HONEY)),
                                )
                                .child(
                                    div()
                                        .text_sm()
                                        .font_weight(FontWeight::BOLD)
                                        .text_color(rgb(INK_PRIMARY))
                                        .whitespace_nowrap()
                                        .child(if tech {
                                            "3D Isometric Swarm Colony"
                                        } else {
                                            "Your Living 3D Hive"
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
                                    TINT_GOLD_BG,
                                    TINT_GOLD_BD,
                                    ACCENT_HONEY,
                                )),
                        )
                        .child(
                            div()
                                .flex()
                                .flex_row()
                                .items_center()
                                .gap_4()
                                .flex_shrink_0()
                                .child(
                                    div()
                                        .flex()
                                        .flex_row()
                                        .items_center()
                                        .gap(px(5.0))
                                        .child(div().w(px(7.0)).h(px(7.0)).rounded_full().bg(rgb(ACCENT_HONEY)))
                                        .child(div().text_xs().whitespace_nowrap().text_color(rgb(INK_SECONDARY)).child("Foragers")),
                                )
                                .child(
                                    div()
                                        .flex()
                                        .flex_row()
                                        .items_center()
                                        .gap(px(5.0))
                                        .child(div().w(px(7.0)).h(px(7.0)).rounded_full().bg(rgb(ACCENT_CYAN)))
                                        .child(div().text_xs().whitespace_nowrap().text_color(rgb(INK_SECONDARY)).child("Healers")),
                                )
                                .child(
                                    div()
                                        .flex()
                                        .flex_row()
                                        .items_center()
                                        .gap(px(5.0))
                                        .child(div().w(px(7.0)).h(px(7.0)).rounded_full().bg(rgb(ACCENT_VIOLET)))
                                        .child(div().text_xs().whitespace_nowrap().text_color(rgb(INK_SECONDARY)).child("Guards")),
                                ),
                        ),
                )
                .child(
                    div()
                        .w_full()
                        .h(px(if tech { 340.0 } else { 390.0 }))
                        .flex_shrink_0()
                        .child(render_hive_canvas(cells, t, burst, false)),
                ),
        );

        if !tech {
            return page.child(
                div()
                    .flex()
                    .flex_row()
                    .flex_shrink_0()
                    .gap_4()
                    .w_full()
                    .child(stat_tile(
                        "FILE SAFETY",
                        "99.999999999%+".into(),
                        format!(
                            "Survives up to {} cells going offline simultaneously",
                            self.status.durability.max_simultaneous_losses
                        ),
                        ACCENT_EMERALD,
                    ))
                    .child(stat_tile(
                        "ACTIVE CELLS",
                        format!("{} of {}", self.status.alive_nodes, self.status.total_nodes),
                        "3D prism cells humming across independent zones".into(),
                        ACCENT_HONEY,
                    ))
                    .child(stat_tile(
                        "SELF-HEALING",
                        "Always Active".into(),
                        format!(
                            "{} automatic repairs completed",
                            self.status.total_heals
                        ),
                        ACCENT_CYAN,
                    )),
            );
        }

        // Pro / Tech Chaos Lab & Interactive Host Grid (strictly min_w_0!)
        page = page.child(
            glass_panel()
                .px_5()
                .py_4()
                .flex_row()
                .items_center()
                .justify_between()
                .gap_4()
                .child(
                    div()
                        .flex()
                        .flex_col()
                        .gap(px(3.0))
                        .flex_1()
                        .min_w_0()
                        .child(
                            div()
                                .text_sm()
                                .font_weight(FontWeight::SEMIBOLD)
                                .text_color(rgb(INK_PRIMARY))
                                .child("Chaos Engineering & Self-Repair Lab"),
                        )
                        .child(
                            div()
                                .text_xs()
                                .text_color(rgb(INK_SECONDARY))
                                .child("Take hosts offline or corrupt shards on disk — watch sunken red prisms, cyan Macrophage bees, and zero-downtime RS(6,4) healing."),
                        ),
                )
                .child(
                    div()
                        .flex()
                        .flex_row()
                        .gap_2()
                        .flex_shrink_0()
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
                                .font_weight(FontWeight::SEMIBOLD)
                                .text_color(rgb(ACCENT_ROSE))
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
                                .font_weight(FontWeight::SEMIBOLD)
                                .text_color(rgb(ACCENT_EMERALD))
                                .on_click(cx.listener(|this, _, _, cx| {
                                    this.action_heal_swarm(cx);
                                }))
                                .child("Heal Swarm"),
                        ),
                ),
        );

        let mut grid = div().flex().flex_col().flex_shrink_0().gap_3().w_full();
        for pair in self.nodes.chunks(2) {
            let mut row = div().flex().flex_row().flex_shrink_0().gap_3().w_full();
            for node in pair {
                let (chip, dot_color) = match node.state {
                    NodeState::Alive => (
                        soft_chip("Online", TINT_GREEN_BG, TINT_GREEN_BD, ACCENT_EMERALD),
                        ACCENT_EMERALD,
                    ),
                    NodeState::Suspect => (
                        soft_chip("Suspect", TINT_GOLD_BG, TINT_GOLD_BD, ACCENT_HONEY),
                        ACCENT_HONEY,
                    ),
                    NodeState::Dead => (
                        soft_chip("Offline", TINT_RED_BG, TINT_RED_BD, ACCENT_ROSE),
                        ACCENT_ROSE,
                    ),
                    NodeState::Quarantined => (
                        soft_chip("Quarantined", TINT_VIOLET_BG, TINT_VIOLET_BD, ACCENT_VIOLET),
                        ACCENT_VIOLET,
                    ),
                };

                let nid = node.id.clone();
                let cur_state = node.state;
                let is_up = node.state == NodeState::Alive;

                row = row.child(
                    glass_panel()
                        .flex_1()
                        .min_w_0()
                        .p_4()
                        .gap_3()
                        .child(
                            div()
                                .flex()
                                .flex_row()
                                .items_center()
                                .justify_between()
                                .gap_2()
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
                                                .flex_shrink_0()
                                                .bg(rgb(dot_color)),
                                        )
                                        .child(
                                            div()
                                                .text_sm()
                                                .font_weight(FontWeight::SEMIBOLD)
                                                .text_color(rgb(INK_PRIMARY))
                                                .whitespace_nowrap()
                                                .child(node.id.clone()),
                                        )
                                        .child(neutral_chip(node.zone.clone()))
                                        .child(chip),
                                )
                                .child(
                                    div()
                                        .id(SharedString::from(format!("node-act-{}", node.id)))
                                        .cursor_pointer()
                                        .px_3()
                                        .py(px(4.0))
                                        .rounded(px(7.0))
                                        .bg(rgba(GLASS_BTN_BG))
                                        .hover(|s| {
                                            if is_up {
                                                s.bg(rgba(TINT_RED_BG)).text_color(rgb(ACCENT_ROSE))
                                            } else {
                                                s.bg(rgba(TINT_GREEN_BG)).text_color(rgb(ACCENT_EMERALD))
                                            }
                                        })
                                        .border_1()
                                        .border_color(rgba(RIM_SUBTLE))
                                        .text_xs()
                                        .whitespace_nowrap()
                                        .text_color(rgb(INK_SECONDARY))
                                        .flex_shrink_0()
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
                                    "{:.2}ms RTT · {} shards ({})",
                                    node.ewma_rtt_ms,
                                    node.shard_count,
                                    format_bytes(node.bytes_stored)
                                ))
                                .child(format!("Trust {:.0}%", node.trust_score * 100.0)),
                        )
                        .child(progress_meter(node.trust_score, dot_color)),
                );
            }
            grid = grid.child(row);
        }
        page = page.child(grid);

        let mut ev_panel = glass_panel().p_5().gap_2().child(
            div()
                .text_xs()
                .font_weight(FontWeight::SEMIBOLD)
                .text_color(rgb(INK_MUTED))
                .child("RECENT COLONY EVENTS"),
        );

        for ev in self.events.iter().take(8) {
            let (bg, bd, ink) = match ev.kind {
                OrganismEventKind::NodeJoined | OrganismEventKind::NodeRevived => {
                    (TINT_GREEN_BG, TINT_GREEN_BD, ACCENT_EMERALD)
                }
                OrganismEventKind::ShardHealed | OrganismEventKind::ViralMitosis => {
                    (TINT_CYAN_BG, TINT_CYAN_BD, ACCENT_CYAN)
                }
                OrganismEventKind::CortexMutation => (TINT_VIOLET_BG, TINT_VIOLET_BD, ACCENT_VIOLET),
                OrganismEventKind::CortexRollback | OrganismEventKind::NodeSuspected => {
                    (TINT_GOLD_BG, TINT_GOLD_BD, ACCENT_HONEY)
                }
                _ => (TINT_RED_BG, TINT_RED_BD, ACCENT_ROSE),
            };
            ev_panel = ev_panel.child(
                div()
                    .flex()
                    .flex_row()
                    .flex_shrink_0()
                    .items_center()
                    .gap_3()
                    .py(px(3.0))
                    .w_full()
                    .child(
                        div()
                            .text_xs()
                            .text_color(rgb(INK_MUTED))
                            .whitespace_nowrap()
                            .flex_shrink_0()
                            .child(ev.timestamp.format("%H:%M:%S").to_string()),
                    )
                    .child(soft_chip(format!("{:?}", ev.kind), bg, bd, ink))
                    .child(
                        div()
                            .flex_1()
                            .min_w_0()
                            .truncate()
                            .text_xs()
                            .text_color(rgb(INK_SECONDARY))
                            .child(ev.message.clone()),
                    ),
            );
        }

        page.child(ev_panel)
    }

    // =========================================================================
    // VIEW 4: AI Cortex (Pro / Tech mode)
    // =========================================================================
    pub(crate) fn render_cortex_view(&self, _cx: &mut Context<Self>) -> impl IntoElement {
        let cortex = &self.status.cortex;
        let g = &cortex.active_genome;

        let mut page = div()
            .flex()
            .flex_col()
            .flex_shrink_0()
            .gap_5()
            .w_full()
            .min_w_0();

        page = page.child(
            div()
                .flex()
                .flex_col()
                .flex_shrink_0()
                .gap(px(4.0))
                .w_full()
                .child(
                    div()
                        .w_full()
                        .text_xl()
                        .font_weight(FontWeight::BOLD)
                        .text_color(rgb(INK_PRIMARY))
                        .child("Neuro-Endocrine AI Cortex"),
                )
                .child(
                    div()
                        .w_full()
                        .text_xs()
                        .text_color(rgb(INK_SECONDARY))
                        .child("Autonomous UCB1 multi-armed bandit + evolutionary genome optimizer with SLA rollback guard."),
                ),
        );

        page = page.child(
            div()
                .flex()
                .flex_row()
                .flex_shrink_0()
                .gap_4()
                .w_full()
                .child(stat_tile(
                    "GENERATION",
                    format!("Gen #{}", cortex.generation),
                    format!("{} rollbacks protected SLA", cortex.rollbacks),
                    ACCENT_VIOLET,
                ))
                .child(stat_tile(
                    "FITNESS SCORE",
                    format!("{:.1}%", cortex.current_fitness * 100.0),
                    format!("Champion best {:.1}%", cortex.best_fitness * 100.0),
                    ACCENT_EMERALD,
                ))
                .child(stat_tile(
                    "ACTIVE GENOME",
                    g.recommended_profile.label(),
                    format!(
                        "Hedge +{} · {} MB L1 · Scrub {}s",
                        g.hedged_read_fanout, g.hot_cache_mb, g.scrub_interval_secs
                    ),
                    ACCENT_CYAN,
                )),
        );

        let mut arms_panel = glass_panel().p_5().gap_3().child(
            div()
                .text_xs()
                .font_weight(FontWeight::SEMIBOLD)
                .text_color(rgb(INK_MUTED))
                .child("UCB1 CONTEXTUAL BANDIT ARMS"),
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
                                    .font_weight(FontWeight::SEMIBOLD)
                                    .text_color(rgb(INK_PRIMARY))
                                    .child(arm.arm.name()),
                            )
                            .child(
                                div()
                                    .text_color(rgb(INK_MUTED))
                                    .child(format!("{} pulls · reward {:.2}", arm.pulls, arm.mean_reward)),
                            ),
                    )
                    .child(progress_meter(arm.mean_reward, ACCENT_VIOLET)),
            );
        }
        page = page.child(arms_panel);

        let mut log = glass_panel().p_5().gap_2().child(
            div()
                .text_xs()
                .font_weight(FontWeight::SEMIBOLD)
                .text_color(rgb(INK_MUTED))
                .child("EVOLUTION LOG"),
        );

        if cortex.history.is_empty() {
            log = log.child(
                div()
                    .py_4()
                    .text_xs()
                    .text_color(rgb(INK_MUTED))
                    .child("Autonomous evolution fires every 12s, or click 'Evolve DNA' in the top bar."),
            );
        } else {
            for dec in cortex.history.iter().rev().take(10) {
                log = log.child(
                    div()
                        .px_4()
                        .py_3()
                        .rounded(px(10.0))
                        .bg(rgb(SURFACE_WELL))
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
                                        .child(if dec.rolled_back {
                                            soft_chip(
                                                format!("Gen #{} Rollback", dec.generation),
                                                TINT_RED_BG,
                                                TINT_RED_BD,
                                                ACCENT_ROSE,
                                            )
                                        } else {
                                            soft_chip(
                                                format!("Gen #{}", dec.generation),
                                                TINT_VIOLET_BG,
                                                TINT_VIOLET_BD,
                                                ACCENT_VIOLET,
                                            )
                                        })
                                        .child(
                                            div()
                                                .text_xs()
                                                .font_weight(FontWeight::SEMIBOLD)
                                                .text_color(rgb(INK_PRIMARY))
                                                .child(dec.arm.name()),
                                        ),
                                )
                                .child(
                                    div()
                                        .text_xs()
                                        .text_color(rgb(ACCENT_EMERALD))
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
    // VIEW 5: Adaptive Immune Defense (Pro / Tech mode)
    // =========================================================================
    pub(crate) fn render_immune_view(&self, cx: &mut Context<Self>) -> impl IntoElement {
        let imm = &self.status.immune;
        let bucket = self.selected_bucket.clone();

        let mut page = div()
            .flex()
            .flex_col()
            .flex_shrink_0()
            .gap_5()
            .w_full()
            .min_w_0();

        page = page.child(
            div()
                .flex()
                .flex_col()
                .flex_shrink_0()
                .gap(px(4.0))
                .w_full()
                .child(
                    div()
                        .w_full()
                        .text_xl()
                        .font_weight(FontWeight::BOLD)
                        .text_color(rgb(INK_PRIMARY))
                        .child("Adaptive Immune Defense"),
                )
                .child(
                    div()
                        .w_full()
                        .text_xs()
                        .text_color(rgb(INK_SECONDARY))
                        .child("Byzantine peer quarantine, BLAKE3 bit-rot neutralization, T-Cell rate shield, and Ransomware delete protection."),
                ),
        );

        page = page.child(
            div()
                .flex()
                .flex_row()
                .flex_shrink_0()
                .gap_4()
                .w_full()
                .child(stat_tile(
                    "BIT-ROT CAUGHT",
                    format!("{}", imm.bit_rot_neutralized),
                    "Verified via BLAKE3 · healed via RS".into(),
                    ACCENT_EMERALD,
                ))
                .child(stat_tile(
                    "QUARANTINED",
                    format!("{}", imm.quarantined_nodes.len()),
                    format!("{} Byzantine strikes", imm.byzantine_strikes_total),
                    ACCENT_VIOLET,
                ))
                .child(stat_tile(
                    "RANSOMWARE SHIELDS",
                    format!("{}", imm.ransomware_shields_triggered),
                    format!("Triggers @ {} deletes/10s", imm.ransomware_delete_threshold),
                    ACCENT_HONEY,
                ))
                .child(stat_tile(
                    "T-CELL CEILING",
                    format!("{} rps", imm.rate_limit_rps),
                    format!("{} floods throttled", imm.throttled_requests),
                    ACCENT_BLUE,
                )),
        );

        page = page.child(
            glass_panel()
                .px_5()
                .py_4()
                .flex_row()
                .items_center()
                .justify_between()
                .gap_4()
                .child(
                    div()
                        .flex()
                        .flex_col()
                        .gap(px(3.0))
                        .flex_1()
                        .min_w_0()
                        .child(
                            div()
                                .text_sm()
                                .font_weight(FontWeight::SEMIBOLD)
                                .text_color(rgb(INK_PRIMARY))
                                .child("Active Antigen Drills"),
                        )
                        .child(
                            div()
                                .text_xs()
                                .text_color(rgb(INK_SECONDARY))
                                .child("Simulate a rapid mass-delete ransomware storm or inject disk bit-rot to test real-time self-defense."),
                        ),
                )
                .child(
                    div()
                        .flex()
                        .flex_row()
                        .gap_2()
                        .flex_shrink_0()
                        .child(
                            div()
                                .id("btn-sim-ransomware")
                                .cursor_pointer()
                                .px_3()
                                .py(px(6.0))
                                .rounded(px(8.0))
                                .bg(rgba(TINT_GOLD_BG))
                                .hover(|s| s.bg(rgba(TINT_GOLD_BD)))
                                .border_1()
                                .border_color(rgba(TINT_GOLD_BD))
                                .text_xs()
                                .font_weight(FontWeight::SEMIBOLD)
                                .text_color(rgb(ACCENT_HONEY))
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
                                .font_weight(FontWeight::SEMIBOLD)
                                .text_color(rgb(ACCENT_ROSE))
                                .on_click(cx.listener(|this, _, _, cx| {
                                    this.action_inject_bit_rot(cx);
                                }))
                                .child("Inject Bit-Rot"),
                        ),
                ),
        );

        let mut alerts = glass_panel().p_5().gap_2().child(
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
                    .text_color(rgb(ACCENT_EMERALD))
                    .child("All healthy — zero active threats detected."),
            );
        } else {
            for alert in imm.recent_alerts.iter().rev().take(12) {
                alerts = alerts.child(
                    div()
                        .px_4()
                        .py_3()
                        .rounded(px(10.0))
                        .bg(rgb(SURFACE_WELL))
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
                                .gap_2()
                                .child(soft_chip(
                                    alert.kind.clone(),
                                    TINT_RED_BG,
                                    TINT_RED_BD,
                                    ACCENT_ROSE,
                                ))
                                .child(
                                    div()
                                        .text_xs()
                                        .font_weight(FontWeight::SEMIBOLD)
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
    // VIEW 6: S3 & Swarm REST API Console (Pro / Tech mode)
    // =========================================================================
    pub(crate) fn render_api_view(&self, cx: &mut Context<Self>) -> impl IntoElement {
        let ep = &self.core.endpoint_url;
        let snippets = [
            ("List Buckets (S3 XML)", format!("curl {ep}/")),
            ("Upload Local File (S3 PUT)", format!("curl -X PUT {ep}/hive-media/photo.png --data-binary @/path/to/file.png")),
            ("Download with HTTP Range (206)", format!("curl -H 'Range: bytes=0-31' {ep}/hive-media/welcome-to-s3-fly.txt")),
            ("AWS CLI v2 Compatible", format!("AWS_ACCESS_KEY_ID=s3flyadmin AWS_SECRET_ACCESS_KEY=s3flysecretkey aws --endpoint-url {ep} s3 ls")),
            ("Organism 11-Nines Status (JSON)", format!("curl {ep}/_fly/status | jq")),
            ("List BitTorrent Groups (JSON)", format!("curl {ep}/_fly/groups | jq")),
        ];

        let mut list = glass_panel().p_5().gap_3().child(
            div()
                .flex()
                .flex_row()
                .items_center()
                .justify_between()
                .child(
                    div()
                        .text_base()
                        .font_weight(FontWeight::BOLD)
                        .text_color(rgb(INK_PRIMARY))
                        .child("S3-Compatible REST XML & BitTorrent Swarm API"),
                )
                .child(soft_chip(
                    format!("Listening · {ep}"),
                    TINT_GREEN_BG,
                    TINT_GREEN_BD,
                    ACCENT_EMERALD,
                )),
        );

        for (idx, (title, cmd)) in snippets.into_iter().enumerate() {
            let copy_val = cmd.clone();
            list = list.child(
                div()
                    .px_4()
                    .py_3()
                    .flex_shrink_0()
                    .rounded(px(10.0))
                    .bg(rgb(SURFACE_WELL))
                    .border_1()
                    .border_color(rgba(RIM_SUBTLE))
                    .flex()
                    .flex_row()
                    .items_center()
                    .justify_between()
                    .gap_4()
                    .child(
                        div()
                            .flex()
                            .flex_col()
                            .gap(px(4.0))
                            .flex_1()
                            .min_w_0()
                            .child(
                                div()
                                    .w_full()
                                    .text_xs()
                                    .font_weight(FontWeight::SEMIBOLD)
                                    .text_color(rgb(INK_MUTED))
                                    .child(title),
                            )
                            .child(
                                div()
                                    .w_full()
                                    .truncate()
                                    .text_xs()
                                    .text_color(rgb(INK_PRIMARY))
                                    .child(cmd),
                            ),
                    )
                    .child(
                        div()
                            .id(SharedString::from(format!("copy-snip-{idx}")))
                            .cursor_pointer()
                            .px_3()
                            .py(px(5.0))
                            .rounded(px(7.0))
                            .bg(rgba(GLASS_BTN_BG))
                            .hover(|s| s.bg(rgb(ACCENT_BLUE)))
                            .border_1()
                            .border_color(rgba(RIM_SUBTLE))
                            .text_xs()
                            .whitespace_nowrap()
                            .font_weight(FontWeight::MEDIUM)
                            .text_color(rgb(INK_PRIMARY))
                            .flex_shrink_0()
                            .on_click(cx.listener(move |this, _, _, cx| {
                                this.action_copy_text(copy_val.clone(), "Copied command to clipboard", cx);
                            }))
                            .child("Copy"),
                    ),
            );
        }

        div()
            .flex()
            .flex_col()
            .flex_shrink_0()
            .gap_5()
            .w_full()
            .min_w_0()
            .child(list)
    }

    // =========================================================================
    // VIEW 7: Settings (Fixed Zero-Overflow 2-Up Mode Cards + Tactile Switches!)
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

        let mut page = div()
            .flex()
            .flex_col()
            .flex_shrink_0()
            .gap_5()
            .w_full()
            .min_w_0();

        page = page.child(
            div()
                .flex()
                .flex_col()
                .flex_shrink_0()
                .gap(px(4.0))
                .w_full()
                .child(
                    div()
                        .w_full()
                        .text_xl()
                        .font_weight(FontWeight::BOLD)
                        .text_color(rgb(INK_PRIMARY))
                        .child("Settings"),
                )
                .child(
                    div()
                        .w_full()
                        .text_xs()
                        .text_color(rgb(INK_SECONDARY))
                        .child("Tune your S3-Fly experience, space protection, and distributed hive engine."),
                ),
        );

        // 1. Hero Experience Mode Knob Card (STRICT min_w_0 + overflow_hidden -> ZERO clipping!)
        page = page.child(
            glass_panel()
                .p_5()
                .gap_4()
                .child(
                    div()
                        .flex()
                        .flex_row()
                        .items_center()
                        .justify_between()
                        .gap_4()
                        .child(
                            div()
                                .flex()
                                .flex_col()
                                .gap(px(4.0))
                                .flex_1()
                                .min_w_0()
                                .child(
                                    div()
                                        .text_base()
                                        .font_weight(FontWeight::BOLD)
                                        .text_color(rgb(INK_PRIMARY))
                                        .child("Interface Mode"),
                                )
                                .child(
                                    div()
                                        .text_xs()
                                        .text_color(rgb(INK_SECONDARY))
                                        .child("Switch cleanly between everyday cloud storage and the full distributed S3 engineering workbench."),
                                ),
                        )
                        .child(
                            div()
                                .flex()
                                .flex_row()
                                .items_center()
                                .gap_3()
                                .flex_shrink_0()
                                .child(
                                    div()
                                        .text_xs()
                                        .font_weight(FontWeight::SEMIBOLD)
                                        .text_color(rgb(if !tech { ACCENT_HONEY } else { INK_MUTED }))
                                        .child("Simple"),
                                )
                                .child(
                                    div()
                                        .id("knob-user-mode")
                                        .cursor_pointer()
                                        .on_click(cx.listener(|this, _, _, cx| {
                                            this.toggle_mode(cx);
                                        }))
                                        .child(toggle_knob(tech, ACCENT_BLUE)),
                                )
                                .child(
                                    div()
                                        .text_xs()
                                        .font_weight(FontWeight::SEMIBOLD)
                                        .text_color(rgb(if tech { ACCENT_BLUE } else { INK_MUTED }))
                                        .child("Pro / Tech"),
                                ),
                        ),
                )
                // Strictly bounded 2-up comparison cards (min_w_0 + overflow_hidden prevents any text overflow!)
                .child(
                    div()
                        .flex()
                        .flex_row()
                        .gap_4()
                        .w_full()
                        .min_w_0()
                        .child(
                            div()
                                .id("card-mode-simple")
                                .cursor_pointer()
                                .flex_1()
                                .min_w_0()
                                .overflow_hidden()
                                .p_4()
                                .rounded(px(12.0))
                                .bg(rgb(if !tech { SURFACE_ELEVATED } else { SURFACE_WELL }))
                                .hover(|s| s.bg(rgb(SURFACE_ELEVATED)))
                                .border_1()
                                .border_color(if !tech {
                                    rgba(TINT_GOLD_BD)
                                } else {
                                    rgba(RIM_SUBTLE)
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
                                        .gap_2()
                                        .child(
                                            div()
                                                .text_sm()
                                                .font_weight(FontWeight::BOLD)
                                                .text_color(rgb(INK_PRIMARY))
                                                .child("Simple Mode"),
                                        )
                                        .child(if !tech {
                                            soft_chip("Active", TINT_GOLD_BG, TINT_GOLD_BD, ACCENT_HONEY)
                                        } else {
                                            neutral_chip("Normal User")
                                        }),
                                )
                                .child(
                                    div()
                                        .w_full()
                                        .text_xs()
                                        .text_color(rgb(INK_SECONDARY))
                                        .child("Clean everyday drive. Drag & drop files, share download links, create private peer groups, and watch your 3D hive keep data safe."),
                                ),
                        )
                        .child(
                            div()
                                .id("card-mode-tech")
                                .cursor_pointer()
                                .flex_1()
                                .min_w_0()
                                .overflow_hidden()
                                .p_4()
                                .rounded(px(12.0))
                                .bg(rgb(if tech { SURFACE_ELEVATED } else { SURFACE_WELL }))
                                .hover(|s| s.bg(rgb(SURFACE_ELEVATED)))
                                .border_1()
                                .border_color(if tech {
                                    rgba(TINT_BLUE_BD)
                                } else {
                                    rgba(RIM_SUBTLE)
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
                                        .gap_2()
                                        .child(
                                            div()
                                                .text_sm()
                                                .font_weight(FontWeight::BOLD)
                                                .text_color(rgb(INK_PRIMARY))
                                                .child("Pro / Tech Mode"),
                                        )
                                        .child(if tech {
                                            soft_chip("Active", TINT_BLUE_BG, TINT_BLUE_BD, ACCENT_BLUE)
                                        } else {
                                            neutral_chip("Engineers")
                                        }),
                                )
                                .child(
                                    div()
                                        .w_full()
                                        .text_xs()
                                        .text_color(rgb(INK_SECONDARY))
                                        .child("Full S3 workbench: RS(6,4) shards, BLAKE3 proofs, Chaos Lab, BitTorrent metadata torrents, AI Cortex bandit, Immune Defense & REST API."),
                                ),
                        ),
                ),
        );

        // 2. Space Protection Switches
        page = page.child(
            glass_panel()
                .p_5()
                .gap_4()
                .child(
                    div()
                        .text_xs()
                        .font_weight(FontWeight::SEMIBOLD)
                        .text_color(rgb(INK_MUTED))
                        .child(format!("PROTECTION FOR '{}'", bucket_name.to_uppercase())),
                )
                .child(
                    div()
                        .flex()
                        .flex_row()
                        .items_center()
                        .justify_between()
                        .gap_4()
                        .child(
                            div()
                                .flex()
                                .flex_col()
                                .gap(px(3.0))
                                .flex_1()
                                .min_w_0()
                                .child(
                                    div()
                                        .text_sm()
                                        .font_weight(FontWeight::SEMIBOLD)
                                        .text_color(rgb(INK_PRIMARY))
                                        .child("Version History"),
                                )
                                .child(
                                    div()
                                        .text_xs()
                                        .text_color(rgb(INK_SECONDARY))
                                        .child("Keep older versions safely whenever files are overwritten or deleted."),
                                ),
                        )
                        .child(
                            div()
                                .id("set-knob-versioning")
                                .cursor_pointer()
                                .on_click(cx.listener(move |this, _, _, cx| {
                                    this.action_toggle_versioning(&b_ver, cx);
                                }))
                                .child(toggle_knob(versioning_on, ACCENT_EMERALD)),
                        ),
                )
                .child(div().w_full().h(px(1.0)).bg(rgba(RIM_SUBTLE)))
                .child(
                    div()
                        .flex()
                        .flex_row()
                        .items_center()
                        .justify_between()
                        .gap_4()
                        .child(
                            div()
                                .flex()
                                .flex_col()
                                .gap(px(3.0))
                                .flex_1()
                                .min_w_0()
                                .child(
                                    div()
                                        .text_sm()
                                        .font_weight(FontWeight::SEMIBOLD)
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
                                        .text_color(rgb(INK_SECONDARY))
                                        .child("Encrypt every uploaded file before splitting pieces across the hive."),
                                ),
                        )
                        .child(
                            div()
                                .id("set-knob-encryption")
                                .cursor_pointer()
                                .on_click(cx.listener(move |this, _, _, cx| {
                                    this.action_toggle_encryption(&b_sse, cx);
                                }))
                                .child(toggle_knob(sse_on, ACCENT_BLUE)),
                        ),
                )
                .child(div().w_full().h(px(1.0)).bg(rgba(RIM_SUBTLE)))
                .child(
                    div()
                        .flex()
                        .flex_row()
                        .items_center()
                        .justify_between()
                        .gap_4()
                        .child(
                            div()
                                .flex()
                                .flex_col()
                                .gap(px(3.0))
                                .flex_1()
                                .min_w_0()
                                .child(
                                    div()
                                        .text_sm()
                                        .font_weight(FontWeight::SEMIBOLD)
                                        .text_color(rgb(INK_PRIMARY))
                                        .child("Automatic Ransomware & Bit-Rot Shield"),
                                )
                                .child(
                                    div()
                                        .text_xs()
                                        .text_color(rgb(INK_SECONDARY))
                                        .child("Always active — automatically preserves versions during rapid delete storms and repairs corrupted shards."),
                                ),
                        )
                        .child(soft_chip("Always On", TINT_GREEN_BG, TINT_GREEN_BD, ACCENT_EMERALD)),
                ),
        );

        if tech {
            let g = &self.status.cortex.active_genome;
            page = page.child(
                glass_panel()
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
                            .gap_4()
                            .child(
                                div()
                                    .flex_1()
                                    .min_w_0()
                                    .text_xs()
                                    .text_color(rgb(INK_SECONDARY))
                                    .child(format!(
                                        "Endpoint: {} · Access Key: s3flyadmin · Profile: {} · Hedged Fanout: +{} · L1 Cache: {} MB",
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
                                    .px_3()
                                    .py(px(5.0))
                                    .rounded(px(7.0))
                                    .bg(rgba(GLASS_BTN_BG))
                                    .hover(|s| s.bg(rgb(ACCENT_BLUE)))
                                    .border_1()
                                    .border_color(rgba(RIM_SUBTLE))
                                    .text_xs()
                                    .font_weight(FontWeight::MEDIUM)
                                    .text_color(rgb(INK_PRIMARY))
                                    .flex_shrink_0()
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
