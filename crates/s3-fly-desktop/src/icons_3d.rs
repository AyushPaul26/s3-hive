use crate::theme::*;
use gpui::{canvas, div, point, prelude::*, px, rgb, rgba, FontWeight, IntoElement, PathBuilder, Pixels, Point, Window};
use std::f32::consts::TAU;

/// JetBrains Toolbox–inspired **3D Isometric Shaded Cube Brand Mark** rendered on Apple Metal.
/// Features 3 shaded 3D faces (luminous golden top, warm magenta-orange left, deep obsidian right)
/// with crisp specular edges and gentle breathing shimmer.
pub fn render_3d_hive_cube(t: f32) -> impl IntoElement {
    canvas(
        |bounds, _, _| bounds,
        move |bounds, _, window, _| {
            let cx = f32::from(bounds.origin.x) + f32::from(bounds.size.width) * 0.5;
            let cy = f32::from(bounds.origin.y) + f32::from(bounds.size.height) * 0.5;
            let r = (f32::from(bounds.size.width).min(f32::from(bounds.size.height))) * 0.44;
            let bob = (t * 2.2).sin() * 1.1;
            let cy = cy + bob;

            let dx = r * 0.866;
            let dy = r * 0.5;

            let top = point(px(cx), px(cy - r));
            let tr = point(px(cx + dx), px(cy - dy));
            let br = point(px(cx + dx), px(cy + dy));
            let bot = point(px(cx), px(cy + r));
            let bl = point(px(cx - dx), px(cy + dy));
            let tl = point(px(cx - dx), px(cy - dy));
            let mid = point(px(cx), px(cy));

            // Soft golden-violet ambient glow behind the 3D cube
            paint_disc(window, cx, cy, r * 1.28, 0xe879f926);

            // Top face (bright honey-magenta lit face)
            paint_poly(window, &[top, tr, mid, tl], 0xfbbf24ff);
            // Left face (warm vibrant coral-magenta)
            paint_poly(window, &[tl, mid, bot, bl], 0xe879f9ee);
            // Right face (deep shaded velvet obsidian)
            paint_poly(window, &[mid, tr, br, bot], 0x19172cff);

            // Crisp glowing front bevel highlight along the inner 3D ridges
            let mut ridge = PathBuilder::stroke(px(1.2));
            ridge.move_to(tl);
            ridge.line_to(mid);
            ridge.line_to(tr);
            ridge.move_to(mid);
            ridge.line_to(bot);
            if let Ok(path) = ridge.build() {
                window.paint_path(path, rgba(0xffffff66));
            }
        },
    )
    .w(px(28.0))
    .h(px(28.0))
    .flex_shrink_0()
}

/// JetBrains Toolbox–inspired **3D Layered Stacked-Card Icon** (`PyCharm` / `All Products Pack` style).
/// Renders two offset luminous colored plates peeking behind a crisp dark obsidian front tile with
/// a bold typographic monogram!
pub fn render_3d_layered_badge(label: &'static str, back_rgb: u32, mid_rgb: u32) -> impl IntoElement {
    div()
        .relative()
        .w(px(38.0))
        .h(px(38.0))
        .flex_shrink_0()
        // Back luminous layer (top-right offset)
        .child(
            div()
                .absolute()
                .top(px(0.0))
                .right(px(0.0))
                .w(px(24.0))
                .h(px(24.0))
                .rounded(px(7.0))
                .bg(rgb(back_rgb)),
        )
        // Mid accent layer (bottom-left offset)
        .child(
            div()
                .absolute()
                .bottom(px(0.0))
                .left(px(0.0))
                .w(px(24.0))
                .h(px(24.0))
                .rounded(px(7.0))
                .bg(rgb(mid_rgb)),
        )
        // Front sculpted obsidian card with specular rim & crisp monogram
        .child(
            div()
                .absolute()
                .top(px(5.0))
                .left(px(5.0))
                .w(px(28.0))
                .h(px(28.0))
                .rounded(px(7.0))
                .bg(rgb(0x11101d))
                .border_1()
                .border_color(rgba(0xffffff38))
                .flex()
                .items_center()
                .justify_center()
                .text_xs()
                .font_weight(FontWeight::BOLD)
                .text_color(rgb(INK_PRIMARY))
                .child(label),
        )
}

/// MongoDB Compass × Apple Arcade–inspired **3D Floating Isometric Vault Prism Sculpture**
/// hovering gently over a soft ground shadow with 2 tiny golden orbital bees — used inside the
/// File Upload Dropzone and empty states.
pub fn render_3d_upload_prism(t: f32) -> impl IntoElement {
    canvas(
        |bounds, _, _| bounds,
        move |bounds, _, window, _| {
            let cx = f32::from(bounds.origin.x) + f32::from(bounds.size.width) * 0.5;
            let cy = f32::from(bounds.origin.y) + f32::from(bounds.size.height) * 0.5;
            let hover = (t * 2.4).sin() * 3.2;

            // Soft ground shadow oval underneath the hovering 3D vault
            let shadow_scale = 1.0 - hover * 0.03;
            paint_oval(window, cx, cy + 20.0, 22.0 * shadow_scale, 7.0 * shadow_scale, 0x00000055);
            paint_oval(window, cx, cy + 19.0, 26.0 * shadow_scale, 8.5 * shadow_scale, 0xfbbf2418);

            // 3D Isometric Vault Cube hovering at (cx, cy - 3 + hover)
            let vy = cy - 3.0 + hover;
            let r = 18.0;
            let dx = r * 0.866;
            let dy = r * 0.48;

            let top = point(px(cx), px(vy - r));
            let tr = point(px(cx + dx), px(vy - dy));
            let br = point(px(cx + dx), px(vy + dy));
            let bot = point(px(cx), px(vy + r));
            let bl = point(px(cx - dx), px(vy + dy));
            let tl = point(px(cx - dx), px(vy - dy));
            let mid = point(px(cx), px(vy));

            // Glowing top cap + lit left + deep right
            paint_poly(window, &[top, tr, mid, tl], 0x6366f1ee);
            paint_poly(window, &[tl, mid, bot, bl], 0x3b82f6dd);
            paint_poly(window, &[mid, tr, br, bot], 0x1e1b4bff);

            // Inner glowing honey core diamond on top face
            let inner_r = 9.0;
            let idx = inner_r * 0.866;
            let idy = inner_r * 0.48;
            paint_poly(
                window,
                &[
                    point(px(cx), px(vy - r + 4.5)),
                    point(px(cx + idx), px(vy - dy + 0.5)),
                    point(px(cx), px(vy - 3.5)),
                    point(px(cx - idx), px(vy - dy + 0.5)),
                ],
                0xfbbf24ee,
            );
            let _ = idy;

            // Crisp specular edges
            let mut edges = PathBuilder::stroke(px(1.2));
            edges.move_to(top);
            edges.line_to(tr);
            edges.line_to(br);
            edges.line_to(bot);
            edges.line_to(bl);
            edges.line_to(tl);
            edges.line_to(top);
            edges.move_to(tl);
            edges.line_to(mid);
            edges.line_to(tr);
            edges.move_to(mid);
            edges.line_to(bot);
            if let Ok(path) = edges.build() {
                window.paint_path(path, rgba(0xffffff55));
            }

            // 2 tiny golden orbital spark bees circling the 3D upload prism
            for i in 0..2 {
                let a = t * 2.1 + i as f32 * 3.14159;
                let ox = cx + a.cos() * 27.0;
                let oy = vy + a.sin() * 11.0;
                paint_disc(window, ox, oy, 4.6, 0xfbbf2430);
                paint_disc(window, ox, oy, 2.3, 0xfde047ff);
            }
        },
    )
    .w(px(64.0))
    .h(px(58.0))
    .flex_shrink_0()
}

/// Atmospheric Apple Arcade / JetBrains Toolbox velvet aurora glow strip painted across the top
/// of the window behind the floating frosted glass navigation pill.
pub fn render_top_aurora_wash(t: f32) -> impl IntoElement {
    canvas(
        |bounds, _, _| bounds,
        move |bounds, _, window, _| {
            let x0 = f32::from(bounds.origin.x);
            let y0 = f32::from(bounds.origin.y);
            let w = f32::from(bounds.size.width);
            let h = f32::from(bounds.size.height);
            let drift = (t * 0.35).sin() * 22.0;

            // Silky feathered multi-ring aurora blooms (zero hard oval/polygon edges)
            paint_soft_bloom(window, x0 + w * 0.24 + drift, y0 + h * 0.12, w * 0.46, h * 1.65, 0x6d28d9, 34);
            paint_soft_bloom(window, x0 + w * 0.52 - drift * 0.5, y0 + h * 0.05, w * 0.40, h * 1.50, 0xc026d3, 24);
            paint_soft_bloom(window, x0 + w * 0.80 + drift * 0.4, y0 + h * 0.16, w * 0.38, h * 1.50, 0xf59e0b, 22);
        },
    )
    .size_full()
}

fn paint_soft_bloom(
    window: &mut Window,
    cx: f32,
    cy: f32,
    rx: f32,
    ry: f32,
    color_rgb: u32,
    total_alpha: u32,
) {
    let layers = 5u32;
    let step_alpha = (total_alpha / layers).max(2).min(255);
    for i in 0..layers {
        let scale = 1.0 - (i as f32) * 0.16;
        let rgba_u32 = (color_rgb << 8) | step_alpha;
        paint_oval(window, cx, cy, rx * scale, ry * scale, rgba_u32);
    }
}

fn paint_poly(window: &mut Window, pts: &[Point<Pixels>], color_rgba: u32) {
    if pts.len() < 3 {
        return;
    }
    let mut b = PathBuilder::fill();
    b.move_to(pts[0]);
    for &p in &pts[1..] {
        b.line_to(p);
    }
    b.close();
    if let Ok(path) = b.build() {
        window.paint_path(path, rgba(color_rgba));
    }
}

fn paint_disc(window: &mut Window, cx: f32, cy: f32, r: f32, color_rgba: u32) {
    paint_oval(window, cx, cy, r, r, color_rgba);
}

fn paint_oval(window: &mut Window, cx: f32, cy: f32, rx: f32, ry: f32, color_rgba: u32) {
    let mut b = PathBuilder::fill();
    let segs = 48;
    for i in 0..segs {
        let a = (i as f32 / segs as f32) * TAU;
        let pt = point(px(cx + rx * a.cos()), px(cy + ry * a.sin()));
        if i == 0 {
            b.move_to(pt);
        } else {
            b.line_to(pt);
        }
    }
    b.close();
    if let Ok(path) = b.build() {
        window.paint_path(path, rgba(color_rgba));
    }
}
