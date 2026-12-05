use gpui::{div, prelude::*, px, rgb, Div, FontWeight};

// Discord Project Phoenix–inspired dark palette
pub const BG_RAIL: u32 = 0x1e1f22;
pub const BG_SIDEBAR: u32 = 0x2b2d31;
pub const BG_CANVAS: u32 = 0x313338;
pub const BG_CARD: u32 = 0x232428;
pub const BG_ELEVATED: u32 = 0x383a40;
pub const BG_HOVER: u32 = 0x404249;
pub const BORDER: u32 = 0x1b1c1f;

pub const BLURPLE: u32 = 0x5865f2;
pub const BLURPLE_HOVER: u32 = 0x4752c4;
pub const GREEN: u32 = 0x23a55a;
pub const AMBER: u32 = 0xf0b232;
pub const RED: u32 = 0xda373c;
pub const CYAN: u32 = 0x00a8fc;
pub const PURPLE: u32 = 0xa855f7;

pub const TEXT_PRIMARY: u32 = 0xf2f3f5;
pub const TEXT_SECONDARY: u32 = 0xb5bac1;
pub const TEXT_MUTED: u32 = 0x80848e;

pub fn pill(label: impl Into<String>, bg_hex: u32, text_hex: u32) -> Div {
    div()
        .px_2()
        .py(px(2.0))
        .rounded(px(999.0))
        .bg(rgb(bg_hex))
        .text_color(rgb(text_hex))
        .text_xs()
        .font_weight(FontWeight::SEMIBOLD)
        .child(label.into())
}

pub fn metric_card(title: &str, value: String, subtitle: String, accent: u32) -> Div {
    div()
        .flex()
        .flex_col()
        .flex_1()
        .min_w(px(160.0))
        .p_3()
        .rounded_lg()
        .bg(rgb(BG_CARD))
        .border_1()
        .border_color(rgb(BORDER))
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
                        .font_weight(FontWeight::SEMIBOLD)
                        .text_color(rgb(TEXT_MUTED))
                        .child(title.to_string()),
                )
                .child(div().w(px(8.0)).h(px(8.0)).rounded(px(99.0)).bg(rgb(accent))),
        )
        .child(
            div()
                .text_xl()
                .font_weight(FontWeight::BOLD)
                .text_color(rgb(TEXT_PRIMARY))
                .child(value),
        )
        .child(
            div()
                .text_xs()
                .text_color(rgb(TEXT_SECONDARY))
                .child(subtitle),
        )
}

pub fn progress_bar(ratio: f64, fill_hex: u32) -> Div {
    let pct = (ratio.clamp(0.0, 1.0) * 100.0) as f32;
    div()
        .w_full()
        .h(px(6.0))
        .rounded(px(99.0))
        .bg(rgb(BG_RAIL))
        .overflow_hidden()
        .child(
            div()
                .h_full()
                .w(gpui::relative(pct / 100.0))
                .rounded(px(99.0))
                .bg(rgb(fill_hex)),
        )
}

pub fn card_container() -> Div {
    div()
        .flex()
        .flex_col()
        .p_4()
        .rounded_lg()
        .bg(rgb(BG_CARD))
        .border_1()
        .border_color(rgb(BORDER))
        .gap_3()
}

pub fn format_bytes(bytes: u64) -> String {
    const KB: f64 = 1024.0;
    const MB: f64 = KB * 1024.0;
    const GB: f64 = MB * 1024.0;
    let b = bytes as f64;
    if b >= GB {
        format!("{:.2} GiB", b / GB)
    } else if b >= MB {
        format!("{:.2} MiB", b / MB)
    } else if b >= KB {
        format!("{:.1} KiB", b / KB)
    } else {
        format!("{bytes} B")
    }
}
