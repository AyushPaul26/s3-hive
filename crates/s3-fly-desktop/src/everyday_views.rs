use crate::theme::*;
use crate::{ActiveInput, GroupFormMode, S3FlyDesktopApp, UserMode};
use gpui::{
    div, prelude::*, px, rgb, rgba, Context, ExternalPaths, FontWeight, IntoElement, SharedString,
};
use s3_fly_core::{NodeState, StorageVisibility};

impl S3FlyDesktopApp {
    /// Everyday Non-Tech View 1: Clean, distraction-free personal drive (Finder / iCloud inspired).
    pub(crate) fn render_everyday_files_view(&self, cx: &mut Context<Self>) -> impl IntoElement {
        let bucket_name = self.selected_bucket.clone();
        let active_scope = self.active_scope;
        let is_pol = self.is_pollinator_preview();

        let common_cnt = self.browse.as_ref().map(|b| b.common_count).unwrap_or(0);
        let priv_cnt = self.browse.as_ref().map(|b| b.private_count).unwrap_or(0);
        let local_cnt = self.browse.as_ref().map(|b| b.local_count).unwrap_or(0);
        let total_files = self.browse.as_ref().map(|b| b.total_files).unwrap_or(0);
        let total_bytes = self.browse.as_ref().map(|b| b.total_bytes).unwrap_or(0);
        let vault_locked = self.browse.as_ref().map(|b| b.vault_locked).unwrap_or(false);

        let (lane_label, lane_sub) = match active_scope {
            StorageVisibility::Common => (
                "Shared Drive",
                "Backed up automatically and shared with everyone in your family group.",
            ),
            StorageVisibility::PrivateVault => (
                "Private Lockbox",
                "Encrypted privately for you — nobody else can open or see these files.",
            ),
            StorageVisibility::LocalOnly => (
                "This Computer Only",
                "Kept only on this Mac and never synced to other devices.",
            ),
        };

        let can_upload = !is_pol
            || (self.current_viewer().can_upload_common
                && active_scope == StorageVisibility::Common);

        let mut page = div()
            .flex()
            .flex_col()
            .flex_shrink_0()
            .gap_5()
            .w_full()
            .max_w(px(1060.0))
            .mx_auto();

        // 1. Clean Executive Page Header
        let mut header_actions = div().flex().flex_row().items_center().gap_2().flex_shrink_0();
        if can_upload {
            header_actions = header_actions.child(
                div()
                    .id("ev-new-folder-btn")
                    .cursor_pointer()
                    .px(px(12.0))
                    .py(px(7.0))
                    .rounded(px(8.0))
                    .bg(rgba(GLASS_BTN_BG))
                    .hover(|s| s.bg(rgba(GLASS_BTN_HOVER)).border_color(rgba(RIM_MEDIUM)))
                    .border_1()
                    .border_color(rgba(RIM_SUBTLE))
                    .text_xs()
                    .font_weight(FontWeight::MEDIUM)
                    .text_color(rgb(INK_PRIMARY))
                    .on_click(cx.listener(|this, _, window, cx| {
                        this.show_new_folder = !this.show_new_folder;
                        if this.show_new_folder {
                            this.focus_input(ActiveInput::NewFolder, window, cx);
                        } else {
                            cx.notify();
                        }
                    }))
                    .child("+ New Folder"),
            );
        }
        if is_pol {
            header_actions = header_actions.child(
                div()
                    .id("ev-exit-guest")
                    .cursor_pointer()
                    .px(px(12.0))
                    .py(px(7.0))
                    .rounded(px(8.0))
                    .bg(rgba(TINT_GOLD_BG))
                    .border_1()
                    .border_color(rgba(TINT_GOLD_BD))
                    .text_xs()
                    .font_weight(FontWeight::SEMIBOLD)
                    .text_color(rgb(ACCENT_HONEY))
                    .on_click(cx.listener(|this, _, _, cx| {
                        this.action_toggle_pollinator_preview(cx);
                    }))
                    .child("Exit Guest View"),
            );
        }

        page = page.child(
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
                                        .child(bucket_name.clone()),
                                )
                                .child(neutral_chip(lane_label)),
                        )
                        .child(
                            div()
                                .text_xs()
                                .text_color(rgb(INK_SECONDARY))
                                .child(lane_sub),
                        ),
                )
                .child(header_actions),
        );

        // 2. Clean Quick Location Switcher Pills
        if !is_pol {
            let mut lane_bar = div().flex().flex_row().items_center().gap_2();
            for (sc, label, cnt, id) in [
                (
                    StorageVisibility::Common,
                    "Shared Drive",
                    common_cnt,
                    "ev-lane-common",
                ),
                (
                    StorageVisibility::PrivateVault,
                    "Private Lockbox",
                    priv_cnt,
                    "ev-lane-private",
                ),
                (
                    StorageVisibility::LocalOnly,
                    "This Computer",
                    local_cnt,
                    "ev-lane-local",
                ),
            ] {
                let active = active_scope == sc;
                lane_bar = lane_bar.child(
                    div()
                        .id(id)
                        .cursor_pointer()
                        .px(px(12.0))
                        .py(px(6.0))
                        .rounded(px(8.0))
                        .bg(if active {
                            rgb(ACCENT_BLUE).into()
                        } else {
                            rgba(GLASS_BTN_BG)
                        })
                        .hover(|s| {
                            if active {
                                s.bg(rgb(ACCENT_BLUE_HOVER))
                            } else {
                                s.bg(rgba(GLASS_BTN_HOVER))
                            }
                        })
                        .border_1()
                        .border_color(if active {
                            rgb(ACCENT_BLUE).into()
                        } else {
                            rgba(RIM_SUBTLE)
                        })
                        .text_xs()
                        .font_weight(if active {
                            FontWeight::SEMIBOLD
                        } else {
                            FontWeight::MEDIUM
                        })
                        .text_color(rgb(if active { INK_PRIMARY } else { INK_SECONDARY }))
                        .on_click(cx.listener(move |this, _, _, cx| {
                            this.action_set_scope(sc, cx);
                        }))
                        .child(format!("{label} ({cnt})")),
                );
            }
            page = page.child(lane_bar);
        }

        // Inline New Folder Bar
        if self.show_new_folder {
            page = page.child(
                glass_panel().p_4().child(
                    div()
                        .flex()
                        .flex_row()
                        .items_center()
                        .gap_3()
                        .child(self.render_input_field(
                            "ev-new-folder-input",
                            ActiveInput::NewFolder,
                            &self.input_folder,
                            "Folder name (e.g. Summer Photos)…",
                            false,
                            cx,
                        ))
                        .child(
                            div()
                                .id("ev-create-folder-confirm")
                                .cursor_pointer()
                                .px_4()
                                .py(px(7.0))
                                .rounded(px(8.0))
                                .bg(rgb(ACCENT_BLUE))
                                .hover(|s| s.bg(rgb(ACCENT_BLUE_HOVER)))
                                .text_xs()
                                .font_weight(FontWeight::SEMIBOLD)
                                .text_color(rgb(INK_PRIMARY))
                                .on_click(cx.listener(|this, _, _, cx| {
                                    this.action_submit_new_folder(cx);
                                }))
                                .child("Create Folder"),
                        )
                        .child(
                            div()
                                .id("ev-create-folder-cancel")
                                .cursor_pointer()
                                .px_3()
                                .py(px(7.0))
                                .rounded(px(8.0))
                                .bg(rgba(GLASS_BTN_BG))
                                .text_xs()
                                .text_color(rgb(INK_SECONDARY))
                                .on_click(cx.listener(|this, _, _, cx| {
                                    this.show_new_folder = false;
                                    this.active_input = ActiveInput::None;
                                    cx.notify();
                                }))
                                .child("Cancel"),
                        ),
                ),
            );
        }

        // Inline New Space Bar (triggered from sidebar "+ New")
        if self.show_new_space {
            page = page.child(
                glass_panel().p_4().child(
                    div()
                        .flex()
                        .flex_row()
                        .items_center()
                        .gap_3()
                        .child(self.render_input_field(
                            "ev-new-space-input",
                            ActiveInput::NewSpace,
                            &self.input_space,
                            "New top-level folder name (e.g. family-albums)…",
                            false,
                            cx,
                        ))
                        .child(
                            div()
                                .id("ev-create-space-confirm")
                                .cursor_pointer()
                                .px_4()
                                .py(px(7.0))
                                .rounded(px(8.0))
                                .bg(rgb(ACCENT_BLUE))
                                .hover(|s| s.bg(rgb(ACCENT_BLUE_HOVER)))
                                .text_xs()
                                .font_weight(FontWeight::SEMIBOLD)
                                .text_color(rgb(INK_PRIMARY))
                                .on_click(cx.listener(|this, _, _, cx| {
                                    this.action_submit_new_space(cx);
                                }))
                                .child("Create"),
                        )
                        .child(
                            div()
                                .id("ev-create-space-cancel")
                                .cursor_pointer()
                                .px_3()
                                .py(px(7.0))
                                .rounded(px(8.0))
                                .bg(rgba(GLASS_BTN_BG))
                                .text_xs()
                                .text_color(rgb(INK_SECONDARY))
                                .on_click(cx.listener(|this, _, _, cx| {
                                    this.show_new_space = false;
                                    this.active_input = ActiveInput::None;
                                    cx.notify();
                                }))
                                .child("Cancel"),
                        ),
                ),
            );
        }

        // 3. Clean Minimal Dropzone Strip
        if can_upload {
            page = page.child(
                div()
                    .id("ev-upload-dropzone")
                    .cursor_pointer()
                    .w_full()
                    .px_5()
                    .py_4()
                    .rounded(px(12.0))
                    .bg(rgb(SURFACE_CARD))
                    .hover(|s| s.bg(rgb(SURFACE_ELEVATED)).border_color(rgb(ACCENT_BLUE)))
                    .border_1()
                    .border_color(rgba(RIM_MEDIUM))
                    .flex()
                    .flex_row()
                    .items_center()
                    .justify_between()
                    .gap_4()
                    .on_drop(cx.listener(|this, paths: &ExternalPaths, _, cx| {
                        this.action_upload_paths(paths.paths().to_vec(), cx);
                    }))
                    .on_click(cx.listener(|this, _, _, cx| {
                        this.action_pick_and_upload_files(cx);
                    }))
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
                                    .child(format!("Drop files here to save to {lane_label}")),
                            )
                            .child(
                                div()
                                    .text_xs()
                                    .text_color(rgb(INK_MUTED))
                                    .child("Files are encrypted automatically before backup."),
                            ),
                    )
                    .child(
                        div()
                            .px(px(12.0))
                            .py(px(6.0))
                            .rounded(px(8.0))
                            .bg(rgba(GLASS_BTN_BG))
                            .border_1()
                            .border_color(rgba(RIM_MEDIUM))
                            .text_xs()
                            .font_weight(FontWeight::MEDIUM)
                            .text_color(rgb(INK_PRIMARY))
                            .child("Browse Finder"),
                    ),
            );
        }

        // Active transfer progress bar
        if let Some(tr) = self.core.active_transfer() {
            let pct = tr.fraction.clamp(0.0, 1.0);
            page = page.child(
                glass_panel()
                    .p_4()
                    .gap_2()
                    .border_color(rgba(TINT_BLUE_BD))
                    .child(
                        div()
                            .flex()
                            .flex_row()
                            .items_center()
                            .justify_between()
                            .child(
                                div()
                                    .text_xs()
                                    .font_weight(FontWeight::SEMIBOLD)
                                    .text_color(rgb(INK_PRIMARY))
                                    .child(format!("{} — {}", tr.title, tr.detail)),
                            )
                            .child(
                                div()
                                    .text_xs()
                                    .font_weight(FontWeight::BOLD)
                                    .text_color(rgb(ACCENT_BLUE))
                                    .child(format!("{:.0}%", pct * 100.0)),
                            ),
                    )
                    .child(progress_meter(pct, ACCENT_BLUE)),
            );
        }

        // Active Share Link Card
        if let Some(share) = &self.share_link {
            let dl_copy = share.download_url.clone();
            page = page.child(
                glass_panel()
                    .p_4()
                    .gap_2()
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
                                    .child(soft_chip(
                                        "Link Ready (5 min)",
                                        TINT_CYAN_BG,
                                        TINT_CYAN_BD,
                                        ACCENT_CYAN,
                                    ))
                                    .child(
                                        div()
                                            .text_xs()
                                            .font_weight(FontWeight::SEMIBOLD)
                                            .text_color(rgb(INK_PRIMARY))
                                            .child(share.key.clone()),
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
                                            .id("ev-copy-share")
                                            .cursor_pointer()
                                            .px_3()
                                            .py(px(5.0))
                                            .rounded(px(7.0))
                                            .bg(rgb(ACCENT_BLUE))
                                            .text_xs()
                                            .font_weight(FontWeight::SEMIBOLD)
                                            .text_color(rgb(INK_PRIMARY))
                                            .on_click(cx.listener(move |this, _, _, cx| {
                                                this.action_copy_text(
                                                    dl_copy.clone(),
                                                    "Download link copied to clipboard",
                                                    cx,
                                                );
                                            }))
                                            .child("Copy Link"),
                                    )
                                    .child(
                                        div()
                                            .id("ev-close-share")
                                            .cursor_pointer()
                                            .px_2()
                                            .py(px(5.0))
                                            .rounded(px(7.0))
                                            .bg(rgba(GLASS_BTN_BG))
                                            .text_xs()
                                            .text_color(rgb(INK_SECONDARY))
                                            .on_click(cx.listener(|this, _, _, cx| {
                                                this.share_link = None;
                                                cx.notify();
                                            }))
                                            .child("Dismiss"),
                                    ),
                            ),
                    )
                    .child(
                        div()
                            .px_3()
                            .py_2()
                            .rounded(px(8.0))
                            .bg(rgb(SURFACE_WELL))
                            .text_xs()
                            .text_color(rgb(INK_SECONDARY))
                            .truncate()
                            .child(share.download_url.clone()),
                    ),
            );
        }

        // 4. Clean Finder-Style File Table + Optional Side Preview Panel
        let mut table_card = glass_panel().flex_1().min_w_0().overflow_hidden();

        // Breadcrumb bar
        let mut crumbs = div().flex().flex_row().items_center().gap_1().min_w_0();
        if let Some(br) = &self.browse {
            for (idx, c) in br.breadcrumbs.iter().enumerate() {
                if idx > 0 {
                    crumbs = crumbs.child(div().text_xs().text_color(rgb(INK_MUTED)).child("/"));
                }
                let pfx = c.prefix.clone();
                let is_last = idx + 1 == br.breadcrumbs.len();
                crumbs = crumbs.child(
                    div()
                        .id(SharedString::from(format!("ev-crumb-{idx}")))
                        .cursor_pointer()
                        .px(px(6.0))
                        .py(px(3.0))
                        .rounded(px(6.0))
                        .hover(|s| s.bg(rgba(GLASS_BTN_HOVER)))
                        .text_xs()
                        .font_weight(if is_last {
                            FontWeight::SEMIBOLD
                        } else {
                            FontWeight::MEDIUM
                        })
                        .text_color(rgb(if is_last { INK_PRIMARY } else { INK_SECONDARY }))
                        .on_click(cx.listener(move |this, _, _, cx| {
                            this.action_open_folder(&pfx, cx);
                        }))
                        .child(c.label.clone()),
                );
            }
        }

        table_card = table_card.child(
            div()
                .px_4()
                .py(px(10.0))
                .bg(rgb(SURFACE_WELL))
                .border_b_1()
                .border_color(rgba(RIM_SUBTLE))
                .flex()
                .flex_row()
                .items_center()
                .justify_between()
                .gap_3()
                .child(crumbs)
                .child(
                    div()
                        .text_xs()
                        .text_color(rgb(INK_MUTED))
                        .whitespace_nowrap()
                        .child(format!(
                            "{total_files} file{} · {}",
                            if total_files == 1 { "" } else { "s" },
                            format_bytes(total_bytes)
                        )),
                ),
        );

        if vault_locked {
            table_card = table_card.child(
                div()
                    .py_10()
                    .px_6()
                    .flex()
                    .flex_col()
                    .items_center()
                    .gap_2()
                    .child(
                        div()
                            .text_sm()
                            .font_weight(FontWeight::SEMIBOLD)
                            .text_color(rgb(INK_PRIMARY))
                            .child(if is_pol {
                                "Private files are hidden in Guest view"
                            } else {
                                "Private Lockbox (Locked)"
                            }),
                    )
                    .child(
                        div()
                            .text_xs()
                            .text_color(rgb(INK_SECONDARY))
                            .child(if is_pol {
                                "Only files in Shared Drive are visible to guests."
                            } else {
                                "These files belong to another user's private lockbox."
                            }),
                    ),
            );
        } else {
            // Table Column Header
            table_card = table_card.child(
                div()
                    .px_4()
                    .py(px(8.0))
                    .bg(rgb(SURFACE_WELL))
                    .border_b_1()
                    .border_color(rgba(RIM_SUBTLE))
                    .flex()
                    .flex_row()
                    .items_center()
                    .gap_3()
                    .child(
                        div()
                            .flex_1()
                            .min_w_0()
                            .text_xs()
                            .font_weight(FontWeight::SEMIBOLD)
                            .text_color(rgb(INK_MUTED))
                            .child("NAME"),
                    )
                    .child(
                        div()
                            .w(px(120.0))
                            .text_xs()
                            .font_weight(FontWeight::SEMIBOLD)
                            .text_color(rgb(INK_MUTED))
                            .child("ADDED BY"),
                    )
                    .child(
                        div()
                            .w(px(82.0))
                            .text_xs()
                            .font_weight(FontWeight::SEMIBOLD)
                            .text_color(rgb(INK_MUTED))
                            .child("SIZE"),
                    )
                    .child(
                        div()
                            .w(px(184.0))
                            .flex()
                            .justify_end()
                            .text_xs()
                            .font_weight(FontWeight::SEMIBOLD)
                            .text_color(rgb(INK_MUTED))
                            .child("ACTIONS"),
                    ),
            );

            // Up-one-folder row
            if !self.current_prefix.is_empty() {
                let parent = self
                    .current_prefix
                    .trim_end_matches('/')
                    .rsplit_once('/')
                    .map(|(p, _)| format!("{p}/"))
                    .unwrap_or_default();
                table_card = table_card.child(
                    div()
                        .id("ev-row-up")
                        .cursor_pointer()
                        .px_4()
                        .py(px(10.0))
                        .border_b_1()
                        .border_color(rgba(RIM_SUBTLE))
                        .hover(|s| s.bg(rgb(SURFACE_ELEVATED)))
                        .flex()
                        .flex_row()
                        .items_center()
                        .gap_3()
                        .on_click(cx.listener(move |this, _, _, cx| {
                            this.action_open_folder(&parent, cx);
                        }))
                        .child(everyday_file_badge(
                            "..",
                            GLASS_BTN_BG,
                            RIM_SUBTLE,
                            INK_SECONDARY,
                        ))
                        .child(
                            div()
                                .text_xs()
                                .font_weight(FontWeight::MEDIUM)
                                .text_color(rgb(INK_SECONDARY))
                                .child("Back up one folder"),
                        ),
                );
            }

            let folders = self
                .browse
                .as_ref()
                .map(|b| b.folders.clone())
                .unwrap_or_default();
            let files = self
                .browse
                .as_ref()
                .map(|b| b.files.clone())
                .unwrap_or_default();

            for (idx, f) in folders.iter().enumerate() {
                let pfx = f.prefix.clone();
                table_card = table_card.child(
                    div()
                        .id(SharedString::from(format!("ev-dir-{idx}")))
                        .cursor_pointer()
                        .px_4()
                        .py(px(10.0))
                        .border_b_1()
                        .border_color(rgba(RIM_SUBTLE))
                        .hover(|s| s.bg(rgb(SURFACE_ELEVATED)))
                        .flex()
                        .flex_row()
                        .items_center()
                        .gap_3()
                        .on_click(cx.listener(move |this, _, _, cx| {
                            this.action_open_folder(&pfx, cx);
                        }))
                        .child(
                            div()
                                .flex_1()
                                .min_w_0()
                                .flex()
                                .flex_row()
                                .items_center()
                                .gap_3()
                                .child(everyday_file_badge(
                                    "DIR",
                                    TINT_GOLD_BG,
                                    TINT_GOLD_BD,
                                    ACCENT_HONEY,
                                ))
                                .child(
                                    div()
                                        .flex()
                                        .flex_col()
                                        .min_w_0()
                                        .child(
                                            div()
                                                .text_sm()
                                                .font_weight(FontWeight::SEMIBOLD)
                                                .text_color(rgb(INK_PRIMARY))
                                                .truncate()
                                                .child(f.name.clone()),
                                        )
                                        .child(
                                            div()
                                                .text_xs()
                                                .text_color(rgb(INK_MUTED))
                                                .child(format!(
                                                    "{} item{}",
                                                    f.file_count,
                                                    if f.file_count == 1 { "" } else { "s" }
                                                )),
                                        ),
                                ),
                        )
                        .child(
                            div()
                                .w(px(120.0))
                                .text_xs()
                                .text_color(rgb(INK_MUTED))
                                .child("Folder"),
                        )
                        .child(
                            div()
                                .w(px(82.0))
                                .text_xs()
                                .text_color(rgb(INK_SECONDARY))
                                .child(format_bytes(f.total_bytes)),
                        )
                        .child(
                            div()
                                .w(px(184.0))
                                .flex()
                                .justify_end()
                                .child(neutral_chip("Open")),
                        ),
                );
            }

            for (idx, f) in files.iter().enumerate() {
                let (badge_lbl, bg_t, bd_t, ink_t) = everyday_file_style(&f.name);
                let sel = self.selected_preview_key.as_deref() == Some(f.key.as_str());
                let key_prev = f.key.clone();
                let key_dl = f.key.clone();
                let key_sh = f.key.clone();
                let key_del = f.key.clone();
                let b_dl = bucket_name.clone();
                let b_sh = bucket_name.clone();
                let b_del = bucket_name.clone();

                let mut actions = div()
                    .w(px(184.0))
                    .flex()
                    .flex_row()
                    .items_center()
                    .justify_end()
                    .gap_1()
                    .child(
                        div()
                            .id(SharedString::from(format!("ev-dl-{idx}")))
                            .cursor_pointer()
                            .px(px(8.0))
                            .py(px(4.0))
                            .rounded(px(6.0))
                            .bg(rgba(GLASS_BTN_BG))
                            .hover(|s| s.bg(rgba(GLASS_BTN_HOVER)))
                            .border_1()
                            .border_color(rgba(RIM_SUBTLE))
                            .text_xs()
                            .text_color(rgb(INK_PRIMARY))
                            .on_click(cx.listener(move |this, _, _, cx| {
                                cx.stop_propagation();
                                this.action_download_object(&b_dl, &key_dl, cx);
                            }))
                            .child("Download"),
                    );

                if !is_pol {
                    actions = actions
                        .child(
                            div()
                                .id(SharedString::from(format!("ev-share-{idx}")))
                                .cursor_pointer()
                                .px(px(8.0))
                                .py(px(4.0))
                                .rounded(px(6.0))
                                .bg(rgba(GLASS_BTN_BG))
                                .hover(|s| s.bg(rgba(GLASS_BTN_HOVER)))
                                .border_1()
                                .border_color(rgba(RIM_SUBTLE))
                                .text_xs()
                                .text_color(rgb(INK_SECONDARY))
                                .on_click(cx.listener(move |this, _, _, cx| {
                                    cx.stop_propagation();
                                    this.action_copy_presign(&b_sh, &key_sh, cx);
                                }))
                                .child("Link"),
                        )
                        .child(
                            div()
                                .id(SharedString::from(format!("ev-del-{idx}")))
                                .cursor_pointer()
                                .px(px(7.0))
                                .py(px(4.0))
                                .rounded(px(6.0))
                                .bg(rgba(TINT_RED_BG))
                                .hover(|s| s.border_color(rgba(TINT_RED_BD)))
                                .border_1()
                                .border_color(rgba(RIM_SUBTLE))
                                .text_xs()
                                .text_color(rgb(ACCENT_ROSE))
                                .on_click(cx.listener(move |this, _, _, cx| {
                                    cx.stop_propagation();
                                    this.action_delete_object(&b_del, &key_del, cx);
                                }))
                                .child("×"),
                        );
                }

                table_card = table_card.child(
                    div()
                        .id(SharedString::from(format!("ev-file-{idx}")))
                        .cursor_pointer()
                        .px_4()
                        .py(px(10.0))
                        .border_b_1()
                        .border_color(rgba(RIM_SUBTLE))
                        .bg(if sel {
                            rgba(TINT_BLUE_BG)
                        } else {
                            rgba(0x00000000)
                        })
                        .hover(|s| s.bg(rgb(SURFACE_ELEVATED)))
                        .flex()
                        .flex_row()
                        .items_center()
                        .gap_3()
                        .on_click(cx.listener(move |this, _, _, cx| {
                            this.action_select_preview(&key_prev, cx);
                        }))
                        .child(
                            div()
                                .flex_1()
                                .min_w_0()
                                .flex()
                                .flex_row()
                                .items_center()
                                .gap_3()
                                .child(everyday_file_badge(badge_lbl, bg_t, bd_t, ink_t))
                                .child(
                                    div()
                                        .flex()
                                        .flex_col()
                                        .min_w_0()
                                        .child(
                                            div()
                                                .text_sm()
                                                .font_weight(FontWeight::MEDIUM)
                                                .text_color(rgb(INK_PRIMARY))
                                                .truncate()
                                                .child(f.name.clone()),
                                        )
                                        .child(
                                            div()
                                                .text_xs()
                                                .text_color(rgb(INK_MUTED))
                                                .child(f.created_at.format("%b %d, %Y").to_string()),
                                        ),
                                ),
                        )
                        .child(
                            div()
                                .w(px(120.0))
                                .text_xs()
                                .text_color(rgb(INK_SECONDARY))
                                .truncate()
                                .child(f.uploaded_by_name.clone()),
                        )
                        .child(
                            div()
                                .w(px(82.0))
                                .text_xs()
                                .text_color(rgb(INK_SECONDARY))
                                .child(format_bytes(f.size)),
                        )
                        .child(actions),
                );
            }

            if folders.is_empty() && files.is_empty() {
                table_card = table_card.child(
                    div()
                        .py_12()
                        .px_6()
                        .flex()
                        .flex_col()
                        .items_center()
                        .gap_1()
                        .child(
                            div()
                                .text_sm()
                                .font_weight(FontWeight::SEMIBOLD)
                                .text_color(rgb(INK_PRIMARY))
                                .child("This folder is empty"),
                        )
                        .child(
                            div()
                                .text_xs()
                                .text_color(rgb(INK_MUTED))
                                .child(format!(
                                    "Drop files above or click Upload to save them safely in {lane_label}."
                                )),
                        ),
                );
            }
        }

        let mut split = div().flex().flex_row().items_start().gap_4().w_full().child(table_card);

        if let Some(sel_key) = &self.selected_preview_key {
            let fname = sel_key.rsplit('/').next().unwrap_or(sel_key).to_string();
            let b_dl = bucket_name.clone();
            let k_dl = sel_key.clone();
            let b_sh = bucket_name.clone();
            let k_sh = sel_key.clone();

            let preview_body = match &self.selected_preview {
                None => "Loading preview…".to_string(),
                Some(p) => {
                    if let Some(txt) = &p.text_preview {
                        txt.clone()
                    } else {
                        format!(
                            "Type: {}\nSize: {}\n\nClick Download to open this file on your Mac.",
                            p.content_type,
                            format_bytes(p.size)
                        )
                    }
                }
            };

            let mut pv_actions = div().flex().flex_row().items_center().gap_2().child(
                div()
                    .id("ev-prev-dl")
                    .cursor_pointer()
                    .px_3()
                    .py(px(6.0))
                    .rounded(px(8.0))
                    .bg(rgb(ACCENT_BLUE))
                    .hover(|s| s.bg(rgb(ACCENT_BLUE_HOVER)))
                    .text_xs()
                    .font_weight(FontWeight::SEMIBOLD)
                    .text_color(rgb(INK_PRIMARY))
                    .on_click(cx.listener(move |this, _, _, cx| {
                        this.action_download_object(&b_dl, &k_dl, cx);
                    }))
                    .child("Download"),
            );
            if !is_pol {
                pv_actions = pv_actions.child(
                    div()
                        .id("ev-prev-link")
                        .cursor_pointer()
                        .px_3()
                        .py(px(6.0))
                        .rounded(px(8.0))
                        .bg(rgba(GLASS_BTN_BG))
                        .border_1()
                        .border_color(rgba(RIM_SUBTLE))
                        .text_xs()
                        .text_color(rgb(INK_PRIMARY))
                        .on_click(cx.listener(move |this, _, _, cx| {
                            this.action_copy_presign(&b_sh, &k_sh, cx);
                        }))
                        .child("Share Link"),
                );
            }

            split = split.child(
                glass_panel()
                    .w(px(300.0))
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
                                    .flex_1()
                                    .min_w_0()
                                    .truncate()
                                    .text_sm()
                                    .font_weight(FontWeight::SEMIBOLD)
                                    .text_color(rgb(INK_PRIMARY))
                                    .child(fname),
                            )
                            .child(
                                div()
                                    .id("ev-prev-close")
                                    .cursor_pointer()
                                    .px_2()
                                    .py(px(2.0))
                                    .rounded(px(6.0))
                                    .bg(rgba(GLASS_BTN_BG))
                                    .text_xs()
                                    .text_color(rgb(INK_SECONDARY))
                                    .on_click(cx.listener(|this, _, _, cx| {
                                        this.selected_preview_key = None;
                                        this.selected_preview = None;
                                        cx.notify();
                                    }))
                                    .child("×"),
                            ),
                    )
                    .child(
                        div()
                            .p_3()
                            .rounded(px(9.0))
                            .bg(rgb(SURFACE_WELL))
                            .border_1()
                            .border_color(rgba(RIM_SUBTLE))
                            .max_h(px(260.0))
                            .overflow_hidden()
                            .text_xs()
                            .text_color(rgb(INK_SECONDARY))
                            .child(preview_body),
                    )
                    .child(pv_actions),
            );
        }

        page.child(split)
    }

    /// Everyday Non-Tech View 2: Family & Sharing (plain-English Guest Links + Family Groups).
    pub(crate) fn render_everyday_sharing_view(&self, cx: &mut Context<Self>) -> impl IntoElement {
        let active_guests = self.pollinators.iter().filter(|p| !p.revoked).count();
        let base_web = self
            .p2p_status
            .lan_web_ui_url
            .trim_end_matches('/')
            .to_string();

        let mut page = div()
            .flex()
            .flex_col()
            .flex_shrink_0()
            .gap_5()
            .w_full()
            .max_w(px(1060.0))
            .mx_auto();

        page = page.child(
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
                        .child(
                            div()
                                .text_xl()
                                .font_weight(FontWeight::BOLD)
                                .text_color(rgb(INK_PRIMARY))
                                .child("Family & Sharing"),
                        )
                        .child(
                            div()
                                .text_xs()
                                .text_color(rgb(INK_SECONDARY))
                                .child("Invite a guest to view shared files or connect another family computer."),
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
                                .id("ev-join-clipboard")
                                .cursor_pointer()
                                .px_3()
                                .py(px(7.0))
                                .rounded(px(8.0))
                                .bg(rgba(GLASS_BTN_BG))
                                .hover(|s| s.bg(rgba(GLASS_BTN_HOVER)))
                                .border_1()
                                .border_color(rgba(RIM_SUBTLE))
                                .text_xs()
                                .font_weight(FontWeight::MEDIUM)
                                .text_color(rgb(INK_PRIMARY))
                                .on_click(cx.listener(|this, _, _, cx| {
                                    this.action_join_group_from_clipboard(cx);
                                }))
                                .child("Paste Invite Link"),
                        )
                        .child(
                            div()
                                .id("ev-new-family-grp")
                                .cursor_pointer()
                                .px_3()
                                .py(px(7.0))
                                .rounded(px(8.0))
                                .bg(rgb(ACCENT_BLUE))
                                .hover(|s| s.bg(rgb(ACCENT_BLUE_HOVER)))
                                .text_xs()
                                .font_weight(FontWeight::SEMIBOLD)
                                .text_color(rgb(INK_PRIMARY))
                                .on_click(cx.listener(|this, _, _, cx| {
                                    this.action_create_group(cx);
                                }))
                                .child("+ New Family Group"),
                        ),
                ),
        );

        // Card 1: Invite a Guest (Pollinator Pass in plain English)
        let mut guest_card = glass_panel()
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
                                    .text_sm()
                                    .font_weight(FontWeight::BOLD)
                                    .text_color(rgb(INK_PRIMARY))
                                    .child("Invite a Guest to View Shared Files"),
                            )
                            .child(
                                div()
                                    .text_xs()
                                    .text_color(rgb(INK_SECONDARY))
                                    .child("Guests only see your Shared Drive. Your Private Lockbox is always hidden."),
                            ),
                    )
                    .child(neutral_chip(format!("{active_guests} Active"))),
            )
            .child(
                div()
                    .flex()
                    .flex_row()
                    .items_center()
                    .gap_3()
                    .child(self.render_input_field(
                        "ev-guest-name-input",
                        ActiveInput::PollinatorName,
                        &self.input_pollinator_name,
                        "Guest's name (e.g. Mom, Alex)…",
                        false,
                        cx,
                    ))
                    .child(
                        div()
                            .id("ev-create-guest-link")
                            .cursor_pointer()
                            .px_4()
                            .py(px(7.0))
                            .rounded(px(8.0))
                            .bg(rgb(ACCENT_BLUE))
                            .hover(|s| s.bg(rgb(ACCENT_BLUE_HOVER)))
                            .text_xs()
                            .font_weight(FontWeight::SEMIBOLD)
                            .text_color(rgb(INK_PRIMARY))
                            .on_click(cx.listener(|this, _, _, cx| {
                                this.action_submit_pollinator_pass(cx);
                            }))
                            .child("Create Guest Link"),
                    ),
            );

        for (idx, p) in self.pollinators.iter().enumerate() {
            let link = format!("{base_web}?pass={}", p.pass_id);
            let link_copy = link.clone();
            let pid_prev = p.pass_id.clone();
            let pid_rev = p.pass_id.clone();
            let mut row_btns = div().flex().flex_row().items_center().gap_2();
            if !p.revoked {
                row_btns = row_btns
                    .child(
                        div()
                            .id(SharedString::from(format!("ev-gcopy-{idx}")))
                            .cursor_pointer()
                            .px_3()
                            .py(px(5.0))
                            .rounded(px(7.0))
                            .bg(rgba(GLASS_BTN_BG))
                            .border_1()
                            .border_color(rgba(RIM_SUBTLE))
                            .text_xs()
                            .text_color(rgb(INK_PRIMARY))
                            .on_click(cx.listener(move |this, _, _, cx| {
                                this.action_copy_text(link_copy.clone(), "Guest link copied", cx);
                            }))
                            .child("Copy Link"),
                    )
                    .child(
                        div()
                            .id(SharedString::from(format!("ev-gprev-{idx}")))
                            .cursor_pointer()
                            .px_3()
                            .py(px(5.0))
                            .rounded(px(7.0))
                            .bg(rgba(GLASS_BTN_BG))
                            .border_1()
                            .border_color(rgba(RIM_SUBTLE))
                            .text_xs()
                            .text_color(rgb(INK_SECONDARY))
                            .on_click(cx.listener(move |this, _, _, cx| {
                                this.action_preview_specific_pollinator(&pid_prev, cx);
                            }))
                            .child("Preview"),
                    )
                    .child(
                        div()
                            .id(SharedString::from(format!("ev-grev-{idx}")))
                            .cursor_pointer()
                            .px_3()
                            .py(px(5.0))
                            .rounded(px(7.0))
                            .bg(rgba(TINT_RED_BG))
                            .border_1()
                            .border_color(rgba(TINT_RED_BD))
                            .text_xs()
                            .text_color(rgb(ACCENT_ROSE))
                            .on_click(cx.listener(move |this, _, _, cx| {
                                this.action_revoke_pollinator(&pid_rev, cx);
                            }))
                            .child("Remove"),
                    );
            }
            guest_card = guest_card.child(
                div()
                    .px_4()
                    .py_3()
                    .rounded(px(10.0))
                    .bg(rgb(SURFACE_WELL))
                    .border_1()
                    .border_color(rgba(RIM_SUBTLE))
                    .flex()
                    .flex_row()
                    .items_center()
                    .justify_between()
                    .gap_3()
                    .child(
                        div()
                            .flex()
                            .flex_col()
                            .gap(px(2.0))
                            .min_w_0()
                            .flex_1()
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
                                            .text_color(rgb(INK_PRIMARY))
                                            .child(p.guest_name.clone()),
                                    )
                                    .child(if p.revoked {
                                        soft_chip("Removed", TINT_RED_BG, TINT_RED_BD, ACCENT_ROSE)
                                    } else {
                                        soft_chip(
                                            "Active",
                                            TINT_GREEN_BG,
                                            TINT_GREEN_BD,
                                            ACCENT_EMERALD,
                                        )
                                    }),
                            )
                            .child(
                                div()
                                    .text_xs()
                                    .text_color(rgb(INK_MUTED))
                                    .truncate()
                                    .child(link),
                            ),
                    )
                    .child(row_btns),
            );
        }
        page = page.child(guest_card);

        // Card 2: Connect Another Computer (Create or Join by Name + Password)
        let is_create = self.group_form_mode == GroupFormMode::Create;
        page = page.child(
            glass_panel()
                .p_5()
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
                                .flex_col()
                                .gap(px(3.0))
                                .child(
                                    div()
                                        .text_sm()
                                        .font_weight(FontWeight::BOLD)
                                        .text_color(rgb(INK_PRIMARY))
                                        .child("Connect Another Family Computer"),
                                )
                                .child(
                                    div()
                                        .text_xs()
                                        .text_color(rgb(INK_SECONDARY))
                                        .child("Use the same group name and password on any Mac or PC to sync automatically."),
                                ),
                        )
                        .child(
                            div()
                                .flex()
                                .flex_row()
                                .gap_1()
                                .p(px(3.0))
                                .rounded(px(8.0))
                                .bg(rgb(SURFACE_WELL))
                                .border_1()
                                .border_color(rgba(RIM_SUBTLE))
                                .child(
                                    div()
                                        .id("ev-gf-create")
                                        .cursor_pointer()
                                        .px_3()
                                        .py(px(4.0))
                                        .rounded(px(6.0))
                                        .bg(if is_create {
                                            rgb(SURFACE_ELEVATED)
                                        } else {
                                            rgb(SURFACE_WELL)
                                        })
                                        .text_xs()
                                        .text_color(rgb(if is_create {
                                            INK_PRIMARY
                                        } else {
                                            INK_MUTED
                                        }))
                                        .on_click(cx.listener(|this, _, _, cx| {
                                            this.group_form_mode = GroupFormMode::Create;
                                            cx.notify();
                                        }))
                                        .child("Create"),
                                )
                                .child(
                                    div()
                                        .id("ev-gf-join")
                                        .cursor_pointer()
                                        .px_3()
                                        .py(px(4.0))
                                        .rounded(px(6.0))
                                        .bg(if !is_create {
                                            rgb(SURFACE_ELEVATED)
                                        } else {
                                            rgb(SURFACE_WELL)
                                        })
                                        .text_xs()
                                        .text_color(rgb(if !is_create {
                                            INK_PRIMARY
                                        } else {
                                            INK_MUTED
                                        }))
                                        .on_click(cx.listener(|this, _, _, cx| {
                                            this.group_form_mode = GroupFormMode::JoinPassphrase;
                                            cx.notify();
                                        }))
                                        .child("Join Existing"),
                                ),
                        ),
                )
                .child(
                    div()
                        .flex()
                        .flex_row()
                        .items_center()
                        .gap_3()
                        .child(self.render_input_field(
                            "ev-grp-name",
                            ActiveInput::GroupName,
                            &self.input_group_name,
                            "Family group name…",
                            false,
                            cx,
                        ))
                        .child(self.render_input_field(
                            "ev-grp-pass",
                            ActiveInput::GroupPassphrase,
                            &self.input_group_pass,
                            "Shared password…",
                            false,
                            cx,
                        ))
                        .child(
                            div()
                                .id("ev-grp-submit")
                                .cursor_pointer()
                                .px_4()
                                .py(px(7.0))
                                .rounded(px(8.0))
                                .bg(rgb(ACCENT_BLUE))
                                .hover(|s| s.bg(rgb(ACCENT_BLUE_HOVER)))
                                .text_xs()
                                .font_weight(FontWeight::SEMIBOLD)
                                .text_color(rgb(INK_PRIMARY))
                                .on_click(cx.listener(|this, _, _, cx| {
                                    this.action_submit_group_form(cx);
                                }))
                                .child(if is_create { "Create Group" } else { "Join Group" }),
                        ),
                ),
        );

        // Card 3: Active Family Groups
        let mut groups_card = glass_panel().p_5().gap_3().child(
            div()
                .text_sm()
                .font_weight(FontWeight::BOLD)
                .text_color(rgb(INK_PRIMARY))
                .child("Your Family Groups"),
        );
        for (idx, ov) in self.groups.iter().enumerate() {
            let dev_count = ov.group.devices.len();
            let first_bucket = ov
                .group
                .buckets
                .first()
                .cloned()
                .unwrap_or_else(|| self.selected_bucket.clone());
            let invite = ov.magnet_uri.clone();
            groups_card = groups_card.child(
                div()
                    .px_4()
                    .py_3()
                    .rounded(px(10.0))
                    .bg(rgb(SURFACE_WELL))
                    .border_1()
                    .border_color(rgba(RIM_SUBTLE))
                    .flex()
                    .flex_row()
                    .items_center()
                    .justify_between()
                    .gap_3()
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
                                            .text_color(rgb(INK_PRIMARY))
                                            .child(ov.group.name.clone()),
                                    )
                                    .child(soft_chip(
                                        format!(
                                            "{dev_count} device{}",
                                            if dev_count == 1 { "" } else { "s" }
                                        ),
                                        TINT_GREEN_BG,
                                        TINT_GREEN_BD,
                                        ACCENT_EMERALD,
                                    )),
                            )
                            .child(
                                div()
                                    .text_xs()
                                    .text_color(rgb(INK_MUTED))
                                    .child(format!("Shared folders: {}", ov.group.buckets.join(", "))),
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
                                    .id(SharedString::from(format!("ev-gopen-{idx}")))
                                    .cursor_pointer()
                                    .px_3()
                                    .py(px(5.0))
                                    .rounded(px(7.0))
                                    .bg(rgba(GLASS_BTN_BG))
                                    .border_1()
                                    .border_color(rgba(RIM_SUBTLE))
                                    .text_xs()
                                    .text_color(rgb(INK_PRIMARY))
                                    .on_click(cx.listener(move |this, _, _, cx| {
                                        this.action_select_bucket(&first_bucket, "", cx);
                                    }))
                                    .child("Open Folder"),
                            )
                            .child(
                                div()
                                    .id(SharedString::from(format!("ev-ginv-{idx}")))
                                    .cursor_pointer()
                                    .px_3()
                                    .py(px(5.0))
                                    .rounded(px(7.0))
                                    .bg(rgb(ACCENT_BLUE))
                                    .text_xs()
                                    .font_weight(FontWeight::SEMIBOLD)
                                    .text_color(rgb(INK_PRIMARY))
                                    .on_click(cx.listener(move |this, _, _, cx| {
                                        this.action_copy_text(
                                            invite.clone(),
                                            "Family invite link copied to clipboard",
                                            cx,
                                        );
                                    }))
                                    .child("Copy Invite"),
                            ),
                    ),
            );
        }
        page.child(groups_card)
    }

    /// Everyday Non-Tech View 3: Backup & Safety (calm backup summary, devices, recovery words & view switcher).
    pub(crate) fn render_everyday_safety_view(&self, cx: &mut Context<Self>) -> impl IntoElement {
        let alive = self.status.alive_nodes;
        let total = self.status.total_nodes;
        let losses = self.status.durability.max_simultaneous_losses;
        let has_warn = self.status.durability.quorum_warning.is_some();
        let phrase_copy = self.vault_info.recovery_phrase.clone();

        let mut page = div()
            .flex()
            .flex_col()
            .flex_shrink_0()
            .gap_5()
            .w_full()
            .max_w(px(1060.0))
            .mx_auto();

        page = page.child(
            div()
                .flex()
                .flex_col()
                .gap(px(4.0))
                .child(
                    div()
                        .text_xl()
                        .font_weight(FontWeight::BOLD)
                        .text_color(rgb(INK_PRIMARY))
                        .child("Backup & Safety"),
                )
                .child(
                    div()
                        .text_xs()
                        .text_color(rgb(INK_SECONDARY))
                        .child("Check your backup health, connected devices, and private recovery words."),
                ),
        );

        // 1. Peace-of-Mind Hero Card
        page = page.child(
            glass_panel()
                .p_5()
                .border_color(rgba(if has_warn { TINT_GOLD_BD } else { TINT_GREEN_BD }))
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
                                .flex_row()
                                .items_center()
                                .gap_4()
                                .flex_1()
                                .min_w_0()
                                .child(everyday_file_badge(
                                    if has_warn { "!" } else { "OK" },
                                    if has_warn { TINT_GOLD_BG } else { TINT_GREEN_BG },
                                    if has_warn { TINT_GOLD_BD } else { TINT_GREEN_BD },
                                    if has_warn { ACCENT_HONEY } else { ACCENT_EMERALD },
                                ))
                                .child(
                                    div()
                                        .flex()
                                        .flex_col()
                                        .gap(px(3.0))
                                        .min_w_0()
                                        .child(
                                            div()
                                                .text_base()
                                                .font_weight(FontWeight::BOLD)
                                                .text_color(rgb(INK_PRIMARY))
                                                .child(if has_warn {
                                                    "Your files are encrypted — tip to strengthen backups"
                                                } else {
                                                    "Your files are safely backed up"
                                                }),
                                        )
                                        .child(
                                            div()
                                                .text_xs()
                                                .text_color(rgb(INK_SECONDARY))
                                                .child(if has_warn {
                                                    "Adding one more computer or cloud backup keeps files available even when laptops sleep.".to_string()
                                                } else {
                                                    format!("Encrypted and safely distributed across {alive} of {total} connected devices. Even if {losses} device{} stop working at once, nothing is lost.", if losses == 1 { "" } else { "s" })
                                                }),
                                        ),
                                ),
                        )
                        .child(
                            div()
                                .id("ev-check-files-now")
                                .cursor_pointer()
                                .px_4()
                                .py(px(7.0))
                                .rounded(px(8.0))
                                .bg(rgba(GLASS_BTN_BG))
                                .hover(|s| s.bg(rgba(GLASS_BTN_HOVER)))
                                .border_1()
                                .border_color(rgba(RIM_SUBTLE))
                                .text_xs()
                                .font_weight(FontWeight::MEDIUM)
                                .text_color(rgb(INK_PRIMARY))
                                .on_click(cx.listener(|this, _, _, cx| {
                                    this.action_heal_swarm(cx);
                                }))
                                .child("Check Files Now"),
                        ),
                ),
        );

        // 2. Connected Devices Card (Plain English)
        let mut dev_card = glass_panel().p_5().gap_3().child(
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
                                .text_sm()
                                .font_weight(FontWeight::BOLD)
                                .text_color(rgb(INK_PRIMARY))
                                .child("Connected Devices"),
                        )
                        .child(
                            div()
                                .text_xs()
                                .text_color(rgb(INK_SECONDARY))
                                .child("Computers holding encrypted backup copies of your drive."),
                        ),
                )
                .child(neutral_chip(format!("{alive} Online"))),
        );

        let mut dev_rows = div().flex().flex_col().gap_2();
        for n in &self.nodes {
            let up = n.state == NodeState::Alive;
            let aging = n.device_profile.is_aging();
            let client_only = !n.device_profile.storage_eligible;
            let status_chip = if !up {
                soft_chip("Offline", TINT_RED_BG, TINT_RED_BD, ACCENT_ROSE)
            } else if client_only {
                neutral_chip("Viewing Only")
            } else if aging {
                soft_chip("Older Device", TINT_GOLD_BG, TINT_GOLD_BD, ACCENT_HONEY)
            } else {
                soft_chip("Backed Up", TINT_GREEN_BG, TINT_GREEN_BD, ACCENT_EMERALD)
            };
            dev_rows = dev_rows.child(
                div()
                    .px_4()
                    .py_3()
                    .rounded(px(10.0))
                    .bg(rgb(SURFACE_WELL))
                    .border_1()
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
                            .gap_3()
                            .child(
                                div()
                                    .w(px(7.0))
                                    .h(px(7.0))
                                    .rounded_full()
                                    .bg(rgb(if !up {
                                        ACCENT_ROSE
                                    } else if aging {
                                        ACCENT_HONEY
                                    } else {
                                        ACCENT_EMERALD
                                    })),
                            )
                            .child(
                                div()
                                    .flex()
                                    .flex_col()
                                    .child(
                                        div()
                                            .text_xs()
                                            .font_weight(FontWeight::SEMIBOLD)
                                            .text_color(rgb(INK_PRIMARY))
                                            .child(n.device_profile.model_name.clone()),
                                    )
                                    .child(
                                        div()
                                            .text_xs()
                                            .text_color(rgb(INK_MUTED))
                                            .child(if client_only {
                                                "Client access only".to_string()
                                            } else {
                                                format!("{} stored", format_bytes(n.bytes_stored))
                                            }),
                                    ),
                            ),
                    )
                    .child(status_chip),
            );
        }
        dev_card = dev_card.child(dev_rows);
        page = page.child(dev_card);

        // 3. Private Recovery Words Card
        page = page.child(
            glass_panel()
                .p_5()
                .gap_3()
                .child(
                    div()
                        .flex()
                        .flex_col()
                        .gap(px(2.0))
                        .child(
                            div()
                                .text_sm()
                                .font_weight(FontWeight::BOLD)
                                .text_color(rgb(INK_PRIMARY))
                                .child("Your Private Recovery Words"),
                        )
                        .child(
                            div()
                                .text_xs()
                                .text_color(rgb(INK_SECONDARY))
                                .child("Save these 16 words in a safe place to unlock your Private Lockbox on a new Mac or phone."),
                        ),
                )
                .child(
                    div()
                        .px_3()
                        .py(px(10.0))
                        .rounded(px(9.0))
                        .bg(rgb(SURFACE_WELL))
                        .border_1()
                        .border_color(rgba(RIM_SUBTLE))
                        .flex()
                        .flex_row()
                        .items_center()
                        .justify_between()
                        .gap_3()
                        .child(
                            div()
                                .flex_1()
                                .min_w_0()
                                .text_xs()
                                .text_color(rgb(INK_PRIMARY))
                                .child(self.vault_info.recovery_phrase.clone()),
                        )
                        .child(
                            div()
                                .id("ev-copy-words")
                                .cursor_pointer()
                                .px_3()
                                .py(px(5.0))
                                .rounded(px(7.0))
                                .bg(rgba(GLASS_BTN_BG))
                                .border_1()
                                .border_color(rgba(RIM_SUBTLE))
                                .text_xs()
                                .text_color(rgb(INK_PRIMARY))
                                .on_click(cx.listener(move |this, _, _, cx| {
                                    this.action_copy_text(
                                        phrase_copy.clone(),
                                        "16 recovery words copied",
                                        cx,
                                    );
                                }))
                                .child("Copy Words"),
                        ),
                )
                .child(
                    div()
                        .flex()
                        .flex_row()
                        .items_center()
                        .gap_3()
                        .child(self.render_input_field(
                            "ev-recover-input",
                            ActiveInput::VaultRecover,
                            &self.input_vault_phrase,
                            "Moving to a new Mac? Paste your 16 recovery words…",
                            false,
                            cx,
                        ))
                        .child(
                            div()
                                .id("ev-recover-submit")
                                .cursor_pointer()
                                .px_4()
                                .py(px(7.0))
                                .rounded(px(8.0))
                                .bg(rgba(GLASS_BTN_BG))
                                .border_1()
                                .border_color(rgba(RIM_MEDIUM))
                                .text_xs()
                                .font_weight(FontWeight::SEMIBOLD)
                                .text_color(rgb(INK_PRIMARY))
                                .on_click(cx.listener(|this, _, _, cx| {
                                    this.action_submit_vault_recover(cx);
                                }))
                                .child("Restore Private Files"),
                        ),
                ),
        );

        // 4. Clean 3-Card Interface View Switcher
        let mut mode_row = div().flex().flex_row().gap_3();
        for (mode, id, title, desc) in [
            (
                UserMode::Everyday,
                "ev-pick-everyday",
                "Everyday",
                "Clean, jargon-free drive for everyday files, photos & family sharing.",
            ),
            (
                UserMode::Simple,
                "ev-pick-standard",
                "Standard",
                "Adds the live 3D Hive visualization, device weights & youth migration.",
            ),
            (
                UserMode::Tech,
                "ev-pick-pro",
                "Pro Workbench",
                "Full S3 engineering console with AI Cortex, Immune defense & API.",
            ),
        ] {
            let active = self.mode == mode;
            mode_row = mode_row.child(
                div()
                    .id(id)
                    .cursor_pointer()
                    .flex_1()
                    .min_w_0()
                    .p_4()
                    .rounded(px(11.0))
                    .bg(if active {
                        rgba(TINT_BLUE_BG)
                    } else {
                        rgb(SURFACE_WELL).into()
                    })
                    .hover(|s| s.bg(rgb(SURFACE_ELEVATED)))
                    .border_1()
                    .border_color(if active {
                        rgba(TINT_BLUE_BD)
                    } else {
                        rgba(RIM_SUBTLE)
                    })
                    .flex()
                    .flex_col()
                    .gap_2()
                    .on_click(cx.listener(move |this, _, _, cx| {
                        this.set_mode(mode, cx);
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
                                    .font_weight(FontWeight::BOLD)
                                    .text_color(rgb(INK_PRIMARY))
                                    .child(title),
                            )
                            .child(if active {
                                soft_chip("Active", TINT_BLUE_BG, TINT_BLUE_BD, ACCENT_BLUE)
                            } else {
                                neutral_chip("Switch")
                            }),
                    )
                    .child(
                        div()
                            .text_xs()
                            .text_color(rgb(INK_SECONDARY))
                            .child(desc),
                    ),
            );
        }

        page.child(
            glass_panel()
                .p_5()
                .gap_3()
                .child(
                    div()
                        .flex()
                        .flex_col()
                        .gap(px(2.0))
                        .child(
                            div()
                                .text_sm()
                                .font_weight(FontWeight::BOLD)
                                .text_color(rgb(INK_PRIMARY))
                                .child("Interface View"),
                        )
                        .child(
                            div()
                                .text_xs()
                                .text_color(rgb(INK_SECONDARY))
                                .child("Switch anytime between Everyday, Standard, and Pro Workbench."),
                        ),
                )
                .child(mode_row),
        )
    }
}
