use gpui::{div, prelude::*, px, rgb, rgba, Div, FontWeight};

// =============================================================================
// Obsidian Hive Design System — Restrained, high-craft native macOS dark chrome
// Inspired by Linear, Zed, Raycast & Discord Project Phoenix (GPUI)
// =============================================================================

// Surface elevation ladder (subtle 1-step luminance shifts)
pub const SURFACE_SIDEBAR: u32 = 0x0c0d10;
pub const SURFACE_CANVAS: u32 = 0x111318;
pub const SURFACE_CARD: u32 = 0x161920;
pub const SURFACE_RAISED: u32 = 0x1d212b;
pub const SURFACE_HOVER: u32 = 0x242936;
pub const SURFACE_WELL: u32 = 0x0d0f14;

// Hairline borders
pub const BORDER_SUBTLE: u32 = 0x1f2430;
pub const BORDER_STRONG: u32 = 0x2d3446;

// Typography ink hierarchy
pub const INK_PRIMARY: u32 = 0xf3f4f6;
pub const INK_SECONDARY: u32 = 0x9ca3af;
pub const INK_MUTED: u32 = 0x646c7d;

// Single Primary Brand Accent (Electric Indigo)
pub const ACCENT_PRIMARY: u32 = 0x6366f1;
pub const ACCENT_PRIMARY_HOVER: u32 = 0x4f46e5;

// Semantic foreground colors
pub const SEM_GREEN: u32 = 0x34d399;
pub const SEM_AMBER: u32 = 0xfbbf24;
pub const SEM_RED: u32 = 0xfb7185;
pub const SEM_CYAN: u32 = 0x38bdf8;
pub const SEM_PURPLE: u32 = 0xc084fc;

// Translucent semantic tints (RRGGBBAA) for calm, non-glaring chips
pub const TINT_GREEN_BG: u32 = 0x10b9811e;
pub const TINT_GREEN_BD: u32 = 0x10b98144;
pub const TINT_INDIGO_BG: u32 = 0x6366f122;
pub const TINT_INDIGO_BD: u32 = 0x6366f14a;
pub const TINT_AMBER_BG: u32 = 0xf59e0b1e;
pub const TINT_AMBER_BD: u32 = 0xf59e0b44;
pub const TINT_RED_BG: u32 = 0xf43f5e1e;
pub const TINT_RED_BD: u32 = 0xf43f5e44;
pub const TINT_CYAN_BG: u32 = 0x0ea5e91e;
pub const TINT_CYAN_BD: u32 = 0x0ea5e944;
pub const TINT_PURPLE_BG: u32 = 0xa855f71e;
pub const TINT_PURPLE_BD: u32 = 0xa855f744;

/// Calm translucent semantic chip (Linear/Raycast style instead of neon solid blobs).
pub fn soft_chip(label: impl Into<String>, bg_rgba: u32, bd_rgba: u32, ink_rgb: u32) -> Div {
    div()
        .px_2()
        .py(px(2.0))
        .rounded(px(6.0))
        .bg(rgba(bg_rgba))
        .border_1()
        .border_color(rgba(bd_rgba))
        .text_color(rgb(ink_rgb))
        .text_xs()
        .font_weight(FontWeight::MEDIUM)
        .child(label.into())
}

/// Neutral quiet tag chip for metadata like sizes, zones, or RS profile.
pub fn neutral_chip(label: impl Into<String>) -> Div {
    div()
        .px_2()
        .py(px(2.0))
        .rounded(px(6.0))
        .bg(rgb(SURFACE_RAISED))
        .border_1()
        .border_color(rgb(BORDER_SUBTLE))
        .text_color(rgb(INK_SECONDARY))
        .text_xs()
        .font_weight(FontWeight::MEDIUM)
        .child(label.into())
}

/// Clean elevated KPI stat tile with generous breathing room.
pub fn stat_tile(label: &str, value: String, detail: String, dot_rgb: u32) -> Div {
    div()
        .flex()
        .flex_col()
        .flex_1()
        .min_w(px(160.0))
        .px_4()
        .py_3()
        .rounded(px(10.0))
        .bg(rgb(SURFACE_CARD))
        .border_1()
        .border_color(rgb(BORDER_SUBTLE))
        .gap(px(6.0))
        .child(
            div()
                .flex()
                .flex_row()
                .items_center()
                .gap_2()
                .child(div().w(px(6.0)).h(px(6.0)).rounded_full().bg(rgb(dot_rgb)))
                .child(
                    div()
                        .text_xs()
                        .font_weight(FontWeight::MEDIUM)
                        .text_color(rgb(INK_MUTED))
                        .child(label.to_string()),
                ),
        )
        .child(
            div()
                .text_xl()
                .font_weight(FontWeight::SEMIBOLD)
                .text_color(rgb(INK_PRIMARY))
                .child(value),
        )
        .child(
            div()
                .text_xs()
                .text_color(rgb(INK_SECONDARY))
                .child(detail),
        )
}

/// Clean surface panel container.
pub fn panel() -> Div {
    div()
        .flex()
        .flex_col()
        .rounded(px(12.0))
        .bg(rgb(SURFACE_CARD))
        .border_1()
        .border_color(rgb(BORDER_SUBTLE))
}

/// Slim, refined progress meter.
pub fn progress_meter(ratio: f64, fill_rgb: u32) -> Div {
    let clamped = ratio.clamp(0.0, 1.0) as f32;
    div()
        .w_full()
        .h(px(5.0))
        .rounded_full()
        .bg(rgb(SURFACE_WELL))
        .overflow_hidden()
        .child(
            div()
                .h_full()
                .w(gpui::relative(clamped))
                .rounded_full()
                .bg(rgb(fill_rgb)),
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

pub fn file_kind_label(key: &str) -> (&'static str, u32) {
    let ext = key.rsplit('.').next().unwrap_or("").to_ascii_lowercase();
    match ext.as_str() {
        "png" | "jpg" | "jpeg" | "gif" | "webp" | "svg" | "heic" => ("IMG", SEM_PURPLE),
        "mp4" | "mov" | "mkv" | "webm" => ("VID", SEM_RED),
        "mp3" | "wav" | "flac" | "m4a" => ("AUD", SEM_AMBER),
        "pdf" => ("PDF", SEM_RED),
        "json" | "yaml" | "yml" | "toml" | "xml" | "csv" => ("DAT", SEM_CYAN),
        "rs" | "ts" | "js" | "py" | "go" | "md" | "txt" | "log" => ("TXT", SEM_GREEN),
        "zip" | "tar" | "gz" | "zst" => ("ARC", SEM_AMBER),
        _ => ("BIN", INK_SECONDARY),
    }
}
