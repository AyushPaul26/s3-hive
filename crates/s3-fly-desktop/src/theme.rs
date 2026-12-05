use gpui::{div, point, prelude::*, px, rgb, rgba, BoxShadow, Div, FontWeight};

// =============================================================================
// S3-Hive Executive Slate-Obsidian Design System
// Calm neutral dark surfaces, crisp 1px specular borders, disciplined accents
// =============================================================================

// Surface elevation ladder (refined obsidian-slate — crisp, high contrast, calm)
pub const VOID_BASE: u32 = 0x09090d;
pub const SURFACE_RAIL: u32 = 0x0e0e14;
pub const SURFACE_CANVAS: u32 = 0x111118;
pub const SURFACE_CARD: u32 = 0x16161f;
pub const SURFACE_ELEVATED: u32 = 0x1d1d28;
pub const SURFACE_WELL: u32 = 0x0c0c12;

// Translucent interactive button surfaces (RRGGBBAA)
pub const GLASS_BTN_BG: u32 = 0xffffff0b;
pub const GLASS_BTN_HOVER: u32 = 0xffffff16;

// Specular hairline rim borders (RRGGBBAA)
pub const RIM_SUBTLE: u32 = 0xffffff12;
pub const RIM_MEDIUM: u32 = 0xffffff20;

// High-contrast legible ink hierarchy
pub const INK_PRIMARY: u32 = 0xf4f5f8;
pub const INK_SECONDARY: u32 = 0xa9adbf;
pub const INK_MUTED: u32 = 0x6f7389;

// Purposeful brand & semantic accents
pub const ACCENT_BLUE: u32 = 0x5b7cfa;
pub const ACCENT_BLUE_HOVER: u32 = 0x4a6be8;
pub const ACCENT_HONEY: u32 = 0xf2b84b;
pub const ACCENT_EMERALD: u32 = 0x3ccf91;
pub const ACCENT_CYAN: u32 = 0x4cb8f0;
pub const ACCENT_VIOLET: u32 = 0xa98bf5;
pub const ACCENT_ROSE: u32 = 0xf2697f;

// Soft translucent semantic tints (RRGGBBAA)
pub const TINT_GREEN_BG: u32 = 0x3ccf911e;
pub const TINT_GREEN_BD: u32 = 0x3ccf914d;
pub const TINT_BLUE_BG: u32 = 0x5b7cfa20;
pub const TINT_BLUE_BD: u32 = 0x5b7cfa58;
pub const TINT_GOLD_BG: u32 = 0xf2b84b1e;
pub const TINT_GOLD_BD: u32 = 0xf2b84b4d;
pub const TINT_RED_BG: u32 = 0xf2697f1e;
pub const TINT_RED_BD: u32 = 0xf2697f4d;
pub const TINT_CYAN_BG: u32 = 0x4cb8f01e;
pub const TINT_CYAN_BD: u32 = 0x4cb8f04d;
pub const TINT_VIOLET_BG: u32 = 0xa98bf520;
pub const TINT_VIOLET_BD: u32 = 0xa98bf550;

pub fn card_shadows() -> Vec<BoxShadow> {
    vec![BoxShadow {
        color: rgba(0x00000038).into(),
        offset: point(px(0.0), px(4.0)),
        blur_radius: px(16.0),
        spread_radius: px(-2.0),
    }]
}

pub fn float_shadows() -> Vec<BoxShadow> {
    vec![BoxShadow {
        color: rgba(0x00000058).into(),
        offset: point(px(0.0), px(12.0)),
        blur_radius: px(32.0),
        spread_radius: px(0.0),
    }]
}

/// Clean minimal monochrome-tinted file monogram tile for the Everyday non-tech view.
pub fn everyday_file_badge(label: &'static str, accent_bg: u32, accent_bd: u32, ink_rgb: u32) -> Div {
    div()
        .w(px(34.0))
        .h(px(34.0))
        .rounded(px(9.0))
        .flex_shrink_0()
        .bg(rgba(accent_bg))
        .border_1()
        .border_color(rgba(accent_bd))
        .flex()
        .items_center()
        .justify_center()
        .text_xs()
        .font_weight(FontWeight::BOLD)
        .text_color(rgb(ink_rgb))
        .child(label)
}

/// Calm semantic colors for Everyday file tiles.
pub fn everyday_file_style(key: &str) -> (&'static str, u32, u32, u32) {
    let ext = key.rsplit('.').next().unwrap_or("").to_ascii_lowercase();
    match ext.as_str() {
        "png" | "jpg" | "jpeg" | "gif" | "webp" | "svg" | "heic" => {
            ("IMG", TINT_VIOLET_BG, TINT_VIOLET_BD, ACCENT_VIOLET)
        }
        "mp4" | "mov" | "mkv" | "webm" | "m4v" => ("VID", TINT_RED_BG, TINT_RED_BD, ACCENT_ROSE),
        "mp3" | "wav" | "flac" | "m4a" | "ogg" => ("AUD", TINT_GOLD_BG, TINT_GOLD_BD, ACCENT_HONEY),
        "pdf" | "doc" | "docx" => ("DOC", TINT_CYAN_BG, TINT_CYAN_BD, ACCENT_CYAN),
        "txt" | "md" | "json" | "csv" | "log" => ("TXT", TINT_GREEN_BG, TINT_GREEN_BD, ACCENT_EMERALD),
        _ => ("FILE", GLASS_BTN_BG, RIM_SUBTLE, INK_SECONDARY),
    }
}

/// Elevated velvet glass panel with subtle specular rim & soft depth shadow.
pub fn glass_panel() -> Div {
    div()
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

/// Translucent semantic status pill.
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

/// Quiet frosted neutral chip.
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

/// Smooth luminous progress track.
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

/// JetBrains Toolbox–inspired vibrant two-tone color pairs for 3D stacked file badges.
pub fn file_badge_style(key: &str) -> (&'static str, u32, u32) {
    let ext = key.rsplit('.').next().unwrap_or("").to_ascii_lowercase();
    match ext.as_str() {
        "png" | "jpg" | "jpeg" | "gif" | "webp" | "svg" | "heic" => ("IMG", 0xe879f9, 0x8b5cf6),
        "mp4" | "mov" | "mkv" | "webm" => ("VID", 0xfb7185, 0xf97316),
        "mp3" | "wav" | "flac" | "m4a" => ("AUD", 0xfbbf24, 0xf43f5e),
        "pdf" => ("PDF", 0xf43f5e, 0xd946ef),
        "json" | "yaml" | "yml" | "toml" | "xml" | "csv" => ("DAT", 0x38bdf8, 0x6366f1),
        "rs" | "ts" | "js" | "py" | "go" | "md" | "txt" | "log" => ("TXT", 0x34d399, 0x06b6d4),
        "zip" | "tar" | "gz" | "zst" => ("ARC", 0xfbbf24, 0xf97316),
        _ => ("BIN", 0x818cf8, 0x4f46e5),
    }
}
