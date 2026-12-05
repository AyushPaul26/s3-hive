use gpui::{div, point, prelude::*, px, rgb, rgba, BoxShadow, Div, FontWeight};

// =============================================================================
// S3-Hive Dual Design System
// 1. Everyday Mode: Apple HIG Daylight (macOS Sequoia Finder / iCloud Drive)
// 2. Standard & Pro Modes: Apple Dark / Linear Pro Charcoal
// =============================================================================

// --- Apple HIG Daylight Palette (Everyday Non-Tech View) ---
pub const LIGHT_CANVAS: u32 = 0xf5f5f7;
pub const LIGHT_SIDEBAR: u32 = 0xfbfbfd;
pub const LIGHT_CARD: u32 = 0xffffff;
pub const LIGHT_WELL: u32 = 0xededf0;
pub const LIGHT_HOVER: u32 = 0xf2f2f7;
pub const LIGHT_DROP_BG: u32 = 0xf0f7ff;
pub const LIGHT_DROP_BD: u32 = 0xb6d8ffff;
pub const LIGHT_RIM: u32 = 0x00000012;
pub const LIGHT_RIM_SUBTLE: u32 = 0x0000000c;
pub const LIGHT_INK_PRIMARY: u32 = 0x1d1d1f;
pub const LIGHT_INK_SECONDARY: u32 = 0x6e6e73;
pub const LIGHT_INK_MUTED: u32 = 0x86868b;
pub const APPLE_BLUE: u32 = 0x0071e3;
pub const APPLE_BLUE_HOVER: u32 = 0x0077ed;
pub const APPLE_BLUE_TINT: u32 = 0x0071e318;
pub const APPLE_GREEN: u32 = 0x248a3d;
pub const APPLE_GREEN_DOT: u32 = 0x30b050;
pub const APPLE_GREEN_TINT: u32 = 0x34c7591f;
pub const APPLE_AMBER: u32 = 0xb25000;
pub const APPLE_AMBER_DOT: u32 = 0xff9500;
pub const APPLE_AMBER_TINT: u32 = 0xff95001f;
pub const APPLE_RED: u32 = 0xd70015;
pub const APPLE_RED_TINT: u32 = 0xff3b301a;
pub const APPLE_VIOLET: u32 = 0x7d4cdb;
pub const APPLE_VIOLET_TINT: u32 = 0xaf52de1a;
pub const APPLE_CYAN: u32 = 0x007aff;

// --- Apple Dark / Linear Pro Palette (Standard & Pro Views) ---
pub const VOID_BASE: u32 = 0x0a0b0e;
pub const SURFACE_RAIL: u32 = 0x111217;
pub const SURFACE_CANVAS: u32 = 0x0d0e12;
pub const SURFACE_CARD: u32 = 0x16181f;
pub const SURFACE_ELEVATED: u32 = 0x1e212b;
pub const SURFACE_WELL: u32 = 0x0e1015;

pub const GLASS_BTN_BG: u32 = 0xffffff0b;
pub const GLASS_BTN_HOVER: u32 = 0xffffff16;

pub const RIM_SUBTLE: u32 = 0xffffff10;
pub const RIM_MEDIUM: u32 = 0xffffff1e;

pub const INK_PRIMARY: u32 = 0xf5f5f7;
pub const INK_SECONDARY: u32 = 0xa1a5b4;
pub const INK_MUTED: u32 = 0x6c7080;

pub const ACCENT_BLUE: u32 = 0x3b82f6;
pub const ACCENT_BLUE_HOVER: u32 = 0x2563eb;
pub const ACCENT_HONEY: u32 = 0xf5b841;
pub const ACCENT_EMERALD: u32 = 0x34d399;
pub const ACCENT_CYAN: u32 = 0x38bdf8;
pub const ACCENT_VIOLET: u32 = 0xa78bfa;
pub const ACCENT_ROSE: u32 = 0xfb7185;

pub const TINT_GREEN_BG: u32 = 0x34d3991e;
pub const TINT_GREEN_BD: u32 = 0x34d39948;
pub const TINT_BLUE_BG: u32 = 0x3b82f620;
pub const TINT_BLUE_BD: u32 = 0x3b82f654;
pub const TINT_GOLD_BG: u32 = 0xf5b8411e;
pub const TINT_GOLD_BD: u32 = 0xf5b84148;
pub const TINT_RED_BG: u32 = 0xfb71851e;
pub const TINT_RED_BD: u32 = 0xfb718548;
pub const TINT_CYAN_BG: u32 = 0x38bdf81e;
pub const TINT_CYAN_BD: u32 = 0x38bdf848;
pub const TINT_VIOLET_BG: u32 = 0xa78bfa20;
pub const TINT_VIOLET_BD: u32 = 0xa78bfa4c;

pub fn card_shadows() -> Vec<BoxShadow> {
    vec![BoxShadow {
        color: rgba(0x00000032).into(),
        offset: point(px(0.0), px(4.0)),
        blur_radius: px(16.0),
        spread_radius: px(-2.0),
    }]
}

pub fn float_shadows() -> Vec<BoxShadow> {
    vec![BoxShadow {
        color: rgba(0x00000050).into(),
        offset: point(px(0.0), px(12.0)),
        blur_radius: px(32.0),
        spread_radius: px(0.0),
    }]
}

/// Apple-style soft multi-layer diffuse elevation shadow for Daylight cards.
pub fn light_card_shadows() -> Vec<BoxShadow> {
    vec![
        BoxShadow {
            color: rgba(0x0000000c).into(),
            offset: point(px(0.0), px(1.0)),
            blur_radius: px(3.0),
            spread_radius: px(0.0),
        },
        BoxShadow {
            color: rgba(0x0000000a).into(),
            offset: point(px(0.0), px(8.0)),
            blur_radius: px(24.0),
            spread_radius: px(-4.0),
        },
    ]
}

/// Pure white Apple-style elevated sheet for Everyday view (zero heavy borders).
pub fn light_sheet() -> Div {
    div()
        .w_full()
        .flex()
        .flex_col()
        .flex_shrink_0()
        .min_w_0()
        .rounded(px(16.0))
        .bg(rgb(LIGHT_CARD))
        .border_1()
        .border_color(rgba(LIGHT_RIM_SUBTLE))
        .shadow(light_card_shadows())
}

/// Clean Apple pill badge for Everyday Daylight mode.
pub fn light_pill(label: impl Into<String>, bg_rgba: u32, ink_rgb: u32) -> Div {
    div()
        .px(px(10.0))
        .py(px(4.0))
        .rounded_full()
        .bg(rgba(bg_rgba))
        .text_color(rgb(ink_rgb))
        .text_xs()
        .font_weight(FontWeight::SEMIBOLD)
        .whitespace_nowrap()
        .flex_shrink_0()
        .child(label.into())
}

/// Crisp Apple rounded-square icon tile for Everyday Daylight mode.
pub fn light_icon_tile(label: &'static str, bg_rgba: u32, ink_rgb: u32) -> Div {
    div()
        .w(px(36.0))
        .h(px(36.0))
        .rounded(px(10.0))
        .flex_shrink_0()
        .bg(rgba(bg_rgba))
        .flex()
        .items_center()
        .justify_center()
        .text_xs()
        .font_weight(FontWeight::BOLD)
        .text_color(rgb(ink_rgb))
        .child(label)
}

/// Clean semantic colors for Everyday Daylight file tiles.
pub fn light_file_style(key: &str) -> (&'static str, u32, u32) {
    let ext = key.rsplit('.').next().unwrap_or("").to_ascii_lowercase();
    match ext.as_str() {
        "png" | "jpg" | "jpeg" | "gif" | "webp" | "svg" | "heic" => {
            ("IMG", APPLE_VIOLET_TINT, APPLE_VIOLET)
        }
        "mp4" | "mov" | "mkv" | "webm" | "m4v" => ("VID", APPLE_RED_TINT, APPLE_RED),
        "mp3" | "wav" | "flac" | "m4a" | "ogg" => ("AUD", APPLE_AMBER_TINT, APPLE_AMBER),
        "pdf" | "doc" | "docx" => ("DOC", APPLE_BLUE_TINT, APPLE_BLUE),
        "txt" | "md" | "json" | "csv" | "log" => ("TXT", APPLE_GREEN_TINT, APPLE_GREEN),
        _ => ("FILE", 0x0000000a, LIGHT_INK_SECONDARY),
    }
}

/// Convert raw S3 bucket slug (`family-cloud`, `dna-backups`) into clean Title Case (`Family Cloud`).
pub fn humanize_space_name(slug: &str) -> String {
    slug.split(['-', '_'])
        .filter(|w| !w.is_empty())
        .map(|w| {
            let mut chars = w.chars();
            match chars.next() {
                Some(c) => c.to_uppercase().collect::<String>() + chars.as_str(),
                None => String::new(),
            }
        })
        .collect::<Vec<_>>()
        .join(" ")
}

/// Elevated dark card panel with subtle specular rim & soft depth shadow (Standard & Pro).
pub fn glass_panel() -> Div {
    div()
        .w_full()
        .flex()
        .flex_col()
        .flex_shrink_0()
        .min_w_0()
        .rounded(px(14.0))
        .bg(rgb(SURFACE_CARD))
        .border_1()
        .border_color(rgba(RIM_SUBTLE))
        .shadow(card_shadows())
}

/// Translucent semantic status pill (Standard & Pro).
pub fn soft_chip(label: impl Into<String>, bg_rgba: u32, bd_rgba: u32, ink_rgb: u32) -> Div {
    div()
        .px(px(9.0))
        .py(px(3.0))
        .rounded_full()
        .bg(rgba(bg_rgba))
        .border_1()
        .border_color(rgba(bd_rgba))
        .text_color(rgb(ink_rgb))
        .text_xs()
        .font_weight(FontWeight::MEDIUM)
        .whitespace_nowrap()
        .flex_shrink_0()
        .child(label.into())
}

/// Quiet frosted neutral chip (Standard & Pro).
pub fn neutral_chip(label: impl Into<String>) -> Div {
    div()
        .px(px(9.0))
        .py(px(3.0))
        .rounded_full()
        .bg(rgba(GLASS_BTN_BG))
        .border_1()
        .border_color(rgba(RIM_SUBTLE))
        .text_color(rgb(INK_SECONDARY))
        .text_xs()
        .font_weight(FontWeight::MEDIUM)
        .whitespace_nowrap()
        .flex_shrink_0()
        .child(label.into())
}

/// Strictly non-overflowing (`min_w_0`) elevated KPI stat card.
pub fn stat_tile(label: &str, value: String, detail: String, accent_rgb: u32) -> Div {
    glass_panel()
        .flex_1()
        .min_w_0()
        .px_4()
        .py_4()
        .gap(px(6.0))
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
                        .flex_shrink_0()
                        .bg(rgb(accent_rgb)),
                )
                .child(
                    div()
                        .text_xs()
                        .font_weight(FontWeight::SEMIBOLD)
                        .text_color(rgb(INK_MUTED))
                        .whitespace_nowrap()
                        .child(label.to_string()),
                ),
        )
        .child(
            div()
                .text_xl()
                .font_weight(FontWeight::BOLD)
                .text_color(rgb(INK_PRIMARY))
                .whitespace_nowrap()
                .child(value),
        )
        .child(
            div()
                .w_full()
                .text_xs()
                .text_color(rgb(INK_SECONDARY))
                .child(detail),
        )
}

/// Smooth progress track.
pub fn progress_meter(ratio: f64, fill_rgb: u32) -> Div {
    let clamped = ratio.clamp(0.0, 1.0) as f32;
    div()
        .w_full()
        .h(px(6.0))
        .rounded_full()
        .bg(rgb(SURFACE_WELL))
        .border_1()
        .border_color(rgba(RIM_SUBTLE))
        .overflow_hidden()
        .child(
            div()
                .h_full()
                .w(gpui::relative(clamped))
                .rounded_full()
                .bg(rgb(fill_rgb)),
        )
}

/// Apple-style daylight progress bar.
pub fn light_progress_meter(ratio: f64, fill_rgb: u32) -> Div {
    let clamped = ratio.clamp(0.0, 1.0) as f32;
    div()
        .w_full()
        .h(px(6.0))
        .rounded_full()
        .bg(rgb(LIGHT_WELL))
        .overflow_hidden()
        .child(
            div()
                .h_full()
                .w(gpui::relative(clamped))
                .rounded_full()
                .bg(rgb(fill_rgb)),
        )
}

/// Tactile macOS-style sliding toggle knob.
pub fn toggle_knob(on: bool, accent_rgb: u32) -> Div {
    let mut track = div()
        .w(px(46.0))
        .h(px(26.0))
        .rounded_full()
        .p(px(3.0))
        .bg(if on {
            rgb(accent_rgb)
        } else {
            rgb(SURFACE_ELEVATED)
        })
        .border_1()
        .border_color(if on {
            rgba(RIM_MEDIUM)
        } else {
            rgba(RIM_SUBTLE)
        })
        .flex()
        .flex_row()
        .items_center()
        .flex_shrink_0();

    track = if on {
        track.justify_end()
    } else {
        track.justify_start()
    };

    track.child(
        div()
            .w(px(18.0))
            .h(px(18.0))
            .rounded_full()
            .bg(rgb(INK_PRIMARY))
            .shadow(card_shadows()),
    )
}

pub fn format_bytes(bytes: u64) -> String {
    const KB: f64 = 1024.0;
    const MB: f64 = KB * 1024.0;
    const GB: f64 = MB * 1024.0;
    let b = bytes as f64;
    if b >= GB {
        format!("{:.2} GB", b / GB)
    } else if b >= MB {
        format!("{:.2} MB", b / MB)
    } else if b >= KB {
        format!("{:.1} KB", b / KB)
    } else {
        format!("{bytes} B")
    }
}

/// Two-tone color pairs for 3D stacked file badges (Standard / Pro).
pub fn file_badge_style(key: &str) -> (&'static str, u32, u32) {
    let ext = key.rsplit('.').next().unwrap_or("").to_ascii_lowercase();
    match ext.as_str() {
        "png" | "jpg" | "jpeg" | "gif" | "webp" | "svg" | "heic" => ("IMG", 0xa78bfa, 0x7c3aed),
        "mp4" | "mov" | "mkv" | "webm" => ("VID", 0xfb7185, 0xf97316),
        "mp3" | "wav" | "flac" | "m4a" => ("AUD", 0xf5b841, 0xf43f5e),
        "pdf" => ("PDF", 0xf43f5e, 0xd946ef),
        "json" | "yaml" | "yml" | "toml" | "xml" | "csv" => ("DAT", 0x38bdf8, 0x3b82f6),
        "rs" | "ts" | "js" | "py" | "go" | "md" | "txt" | "log" => ("TXT", 0x34d399, 0x06b6d4),
        "zip" | "tar" | "gz" | "zst" => ("ARC", 0xf5b841, 0xf97316),
        _ => ("BIN", 0x6366f1, 0x3b82f6),
    }
}
