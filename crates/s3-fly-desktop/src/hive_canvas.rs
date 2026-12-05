use gpui::{canvas, point, prelude::*, px, rgba, Bounds, IntoElement, PathBuilder, Pixels, Point, Window};
use s3_fly_core::{NodeInfo, NodeState};
use std::f32::consts::{PI, TAU};

/// Lightweight snapshot of a host cell passed into the 60fps GPU canvas painter.
#[derive(Clone)]
pub struct HiveCellSnapshot {
    pub id: String,
    pub state: NodeState,
    pub shard_count: usize,
    pub pheromone: f32,
    pub trust: f32,
    pub is_queen: bool,
}

impl HiveCellSnapshot {
    pub fn from_nodes(nodes: &[NodeInfo], queen_id: &str) -> Vec<Self> {
        // Ensure queen is always index 0 (center of honeycomb)
        let mut out = Vec::with_capacity(nodes.len());
        if let Some(q) = nodes.iter().find(|n| n.id == queen_id) {
            out.push(Self {
                id: q.id.clone(),
                state: q.state,
                shard_count: q.shard_count,
                pheromone: q.pheromone_score as f32,
                trust: q.trust_score as f32,
                is_queen: true,
            });
        }
        for n in nodes {
            if n.id == queen_id {
                continue;
            }
            out.push(Self {
                id: n.id.clone(),
                state: n.state,
                shard_count: n.shard_count,
                pheromone: n.pheromone_score as f32,
                trust: n.trust_score as f32,
                is_queen: false,
            });
        }
        out
    }
}

/// Axial honeycomb spiral coordinates (q, r) starting at center (0,0),
/// Ring 1 (6 cells), Ring 2 (12 cells), Ring 3 (18 cells).
const HEX_SPIRAL: [(i32, i32); 37] = [
    (0, 0),
    // Ring 1
    (1, 0), (0, 1), (-1, 1), (-1, 0), (0, -1), (1, -1),
    // Ring 2
    (2, 0), (1, 1), (0, 2), (-1, 2), (-2, 2), (-2, 1),
    (-2, 0), (-1, -1), (0, -2), (1, -2), (2, -2), (2, -1),
    // Ring 3
    (3, 0), (2, 1), (1, 2), (0, 3), (-1, 3), (-2, 3),
    (-3, 3), (-3, 2), (-3, 1), (-3, 0), (-2, -1), (-1, -2),
    (0, -3), (1, -3), (2, -3), (3, -3), (3, -2), (3, -1),
];

#[derive(Clone, Copy, PartialEq, Eq)]
enum BeeRole {
    Forager, // Warm honey-gold shard carrier
    Healer,  // Cyan Macrophage repair bee
    Guard,   // Violet Immune defense bee
}

/// Render the full 60fps Metal-accelerated Living Honeycomb Hive Canvas.
/// - `time_secs`: monotonic animation clock in seconds
/// - `burst_intensity`: `[0.0, 1.0]` energy surge triggered by uploads, heals, or chaos drills
/// - `compact`: true for the sleek mini hive strip on Files view, false for full Colony stage
pub fn render_hive_canvas(
    cells: Vec<HiveCellSnapshot>,
    time_secs: f32,
    burst_intensity: f32,
    compact: bool,
) -> impl IntoElement {
    canvas(
        move |bounds, _window, _cx| bounds,
        move |bounds, _, window, _cx| {
            paint_living_hive(bounds, window, &cells, time_secs, burst_intensity, compact);
        },
    )
    .size_full()
}

/// Tiny 26x26 animated golden honeycomb emblem for the sidebar brand lockup.
pub fn render_mini_bee_emblem(time_secs: f32) -> impl IntoElement {
    canvas(
        |bounds, _, _| bounds,
        move |bounds, _, window, _| {
            let cx = f32::from(bounds.origin.x) + f32::from(bounds.size.width) * 0.5;
            let cy = f32::from(bounds.origin.y) + f32::from(bounds.size.height) * 0.5;
            let r = (f32::from(bounds.size.width).min(f32::from(bounds.size.height))) * 0.46;

            // Golden translucent hex backdrop
            paint_hex_fill(window, cx, cy, r, 0xf59e0b30);
            paint_hex_stroke(window, cx, cy, r, 1.4, 0xfbbf24cc);

            // Animated tiny golden bee hovering & bobbing inside the hex
            let bob = (time_secs * 3.8).sin() * 1.4;
            let tilt = -0.35 + (time_secs * 2.5).cos() * 0.14;
            paint_bee(window, cx, cy + bob, tilt, 0.72, time_secs, 0.0, BeeRole::Forager);
        },
    )
    .w(px(28.0))
    .h(px(28.0))
}

fn paint_living_hive(
    bounds: Bounds<Pixels>,
    window: &mut Window,
    cells: &[HiveCellSnapshot],
    t: f32,
    burst: f32,
    compact: bool,
) {
    let origin_x = f32::from(bounds.origin.x);
    let origin_y = f32::from(bounds.origin.y);
    let width = f32::from(bounds.size.width);
    let height = f32::from(bounds.size.height);
    if width < 20.0 || height < 20.0 {
        return;
    }

    let center_x = origin_x + width * 0.5;
    let center_y = origin_y + height * 0.5;
    let hex_r = if compact {
        (height * 0.18).clamp(16.0, 24.0)
    } else {
        (height * 0.125).clamp(24.0, 38.0)
    };
    let spacing = hex_r * 1.12;

    // 1. Subtle ambient honey-gold radial atmosphere behind the hive
    let glow_pulse = 0.85 + 0.15 * (t * 1.4).sin() + burst * 0.35;
    paint_circle_fill(
        window,
        center_x,
        center_y,
        hex_r * (if compact { 4.2 } else { 5.4 }),
        with_alpha(0xf59e0b00, (14.0 * glow_pulse).min(42.0) as u32),
    );
    paint_circle_fill(
        window,
        center_x,
        center_y,
        hex_r * (if compact { 2.4 } else { 3.1 }),
        with_alpha(0xfbbf2400, (18.0 * glow_pulse).min(52.0) as u32),
    );

    // Expanding golden pheromone ripple ring from Queen cell during uploads / heals / bursts
    if burst > 0.02 {
        let wave = 1.0 - burst;
        let ripple_r = hex_r * (1.1 + wave * (if compact { 3.6 } else { 5.2 }));
        paint_hex_stroke(
            window,
            center_x,
            center_y,
            ripple_r,
            1.8,
            with_alpha(0xfbbf2400, (burst * 145.0) as u32),
        );
    }

    // 2. Decorative faint architectural honeycomb background lattice
    let bg_cols = if compact { 7 } else { 8 };
    let bg_rows = if compact { 3 } else { 4 };
    for q in -bg_cols..=bg_cols {
        for r in -bg_rows..=bg_rows {
            let (px_x, px_y) = axial_to_pixel(q, r, spacing, center_x, center_y);
            if px_x < origin_x - hex_r
                || px_x > origin_x + width + hex_r
                || px_y < origin_y - hex_r
                || px_y > origin_y + height + hex_r
            {
                continue;
            }
            let dist = ((px_x - center_x).hypot(px_y - center_y) / (width * 0.52)).min(1.0);
            let alpha = ((1.0 - dist) * 28.0) as u32;
            if alpha > 3 {
                paint_hex_stroke(
                    window,
                    px_x,
                    px_y,
                    hex_r * 0.98,
                    1.0,
                    with_alpha(0x94a3b800, alpha),
                );
            }
        }
    }

    // 3. Compute exact screen positions of all live host cells
    let mut cell_positions: Vec<(f32, f32, &HiveCellSnapshot)> = Vec::with_capacity(cells.len());
    for (idx, cell) in cells.iter().enumerate() {
        let (q, r) = if compact {
            // Wider horizontal honeycomb cluster in compact mode
            compact_hex_slot(idx)
        } else {
            HEX_SPIRAL[idx % HEX_SPIRAL.len()]
        };
        let (x, y) = axial_to_pixel(q, r, spacing, center_x, center_y);
        cell_positions.push((x, y, cell));
    }

    // 4. Pheromone synaptic links between Queen (index 0) and active worker cells
    if let Some(&(qx, qy, _)) = cell_positions.first() {
        for (i, &(wx, wy, cell)) in cell_positions.iter().enumerate().skip(1) {
            let (line_rgb, base_alpha) = match cell.state {
                NodeState::Alive => (0xf59e0b00, 32.0 + burst * 45.0),
                NodeState::Suspect => (0xfbbf2400, 26.0),
                NodeState::Dead => (0xfb718500, 24.0),
                NodeState::Quarantined => (0xc084fc00, 30.0),
            };
            paint_line(
                window,
                qx,
                qy,
                wx,
                wy,
                1.0,
                with_alpha(line_rgb, base_alpha as u32),
            );

            // Tiny luminous nectar pulse traveling along active pheromone links
            if cell.state == NodeState::Alive {
                let speed = 0.35 + burst * 0.55;
                let u = ((t * speed + i as f32 * 0.23) % 1.0 + 1.0) % 1.0;
                let dot_x = qx + (wx - qx) * u;
                let dot_y = qy + (wy - qy) * u;
                paint_circle_fill(window, dot_x, dot_y, 2.2, 0xfde68aaa);
            }
        }
    }

    // 5. Render each Host Honeycomb Cell
    for (idx, &(x, y, cell)) in cell_positions.iter().enumerate() {
        let phase = idx as f32 * 0.7;
        let breath = 0.5 + 0.5 * (t * 2.1 + phase).sin();
        let r_cell = if cell.is_queen { hex_r * 1.06 } else { hex_r * 0.92 };

        match cell.state {
            NodeState::Alive => {
                // Dark obsidian cell interior
                paint_hex_fill(window, x, y, r_cell, 0x141720ee);

                // Warm honey fill proportional to shard storage + gentle breathing
                let fill_ratio = (0.38 + (cell.shard_count.min(20) as f32 / 20.0) * 0.45)
                    .clamp(0.35, 0.86);
                let honey_alpha = if cell.is_queen {
                    (58.0 + breath * 36.0 + burst * 45.0).min(150.0) as u32
                } else {
                    (28.0 + breath * 26.0 + burst * 38.0).min(120.0) as u32
                };
                paint_hex_fill(
                    window,
                    x,
                    y,
                    r_cell * fill_ratio,
                    with_alpha(if cell.is_queen { 0xfbbf2400 } else { 0xf59e0b00 }, honey_alpha),
                );

                // Crisp outer hex border
                let stroke_col = if cell.is_queen {
                    0xfbbf24f0
                } else {
                    with_alpha(0xf59e0b00, (145.0 + breath * 75.0) as u32)
                };
                paint_hex_stroke(
                    window,
                    x,
                    y,
                    r_cell,
                    if cell.is_queen { 2.0 } else { 1.35 },
                    stroke_col,
                );

                // Tiny emerald liveness core dot in cell center
                paint_circle_fill(
                    window,
                    x,
                    y,
                    if cell.is_queen { 3.6 } else { 2.4 },
                    if cell.is_queen { 0xfef08aff } else { 0x34d399dd },
                );
            }
            NodeState::Suspect => {
                paint_hex_fill(window, x, y, r_cell, 0x1c1710ee);
                paint_hex_stroke(
                    window,
                    x,
                    y,
                    r_cell,
                    1.6,
                    with_alpha(0xfbbf2400, (100.0 + breath * 140.0) as u32),
                );
                paint_circle_fill(window, x, y, 2.5, 0xfbbf24cc);
            }
            NodeState::Dead => {
                // Hollow wounded cell with pulsing red danger border
                paint_hex_fill(window, x, y, r_cell, 0x1b1014ee);
                paint_hex_stroke(
                    window,
                    x,
                    y,
                    r_cell,
                    1.7,
                    with_alpha(0xfb718500, (120.0 + breath * 120.0) as u32),
                );
                // Crisp subtle X fracture inside dead cell
                let d = r_cell * 0.28;
                paint_line(window, x - d, y - d, x + d, y + d, 1.4, 0xfb7185bb);
                paint_line(window, x + d, y - d, x - d, y + d, 1.4, 0xfb7185bb);
            }
            NodeState::Quarantined => {
                // Immune containment violet double-hex shield
                paint_hex_fill(window, x, y, r_cell, 0x191225ee);
                paint_hex_stroke(
                    window,
                    x,
                    y,
                    r_cell * (1.04 + breath * 0.08),
                    1.8,
                    0xc084fcdd,
                );
                paint_hex_stroke(window, x, y, r_cell * 0.65, 1.2, 0xc084fc88);
            }
        }
    }

    if cell_positions.is_empty() {
        return;
    }

    // 6. Animated Vector Bees flying organically across the honeycomb!
    let alive_indices: Vec<usize> = cell_positions
        .iter()
        .enumerate()
        .filter(|(_, (_, _, c))| c.state == NodeState::Alive)
        .map(|(i, _)| i)
        .collect();

    let damaged_indices: Vec<usize> = cell_positions
        .iter()
        .enumerate()
        .filter(|(_, (_, _, c))| c.state == NodeState::Dead || c.state == NodeState::Suspect)
        .map(|(i, _)| i)
        .collect();

    let quarantined_indices: Vec<usize> = cell_positions
        .iter()
        .enumerate()
        .filter(|(_, (_, _, c))| c.state == NodeState::Quarantined)
        .map(|(i, _)| i)
        .collect();

    let forager_count = if compact { 6 } else { 11 };
    let speed_mult = 1.0 + burst * 1.15;

    // 6a. Golden Forager Bees weaving smooth curved foraging arcs between alive cells
    if !alive_indices.is_empty() {
        for b in 0..forager_count {
            let bf = b as f32;
            let cycle_dur = (3.4 + (bf * 0.61) % 2.2) / speed_mult;
            let raw_t = t / cycle_dur + bf * 0.37;
            let seg = raw_t.floor() as usize;
            let u = raw_t.fract();

            let from_idx = alive_indices[(seg + b * 3) % alive_indices.len()];
            let to_idx = alive_indices[(seg + b * 3 + 1 + (b % 3)) % alive_indices.len()];
            let (x0, y0, _) = cell_positions[from_idx];
            let (x2, y2, _) = cell_positions[to_idx];

            // Smooth organic curved flight control point (subtle banking arc + figure-8 sway)
            let mx = (x0 + x2) * 0.5;
            let my = (y0 + y2) * 0.5;
            let dx = x2 - x0;
            let dy = y2 - y0;
            let sign = if b % 2 == 0 { 1.0 } else { -1.0 };
            let arch = 0.42 * sign;
            let cx_ctrl = mx - dy * arch + (t * 1.5 + bf).sin() * 12.0;
            let cy_ctrl = my + dx * arch + (t * 1.3 + bf * 1.7).cos() * 10.0;

            let (bx, by, angle) = eval_quad_bezier(x0, y0, cx_ctrl, cy_ctrl, x2, y2, u);
            let scale = if compact { 0.88 } else { 1.12 + (b % 3) as f32 * 0.10 };

            // Delicate golden pollen trail behind the bee
            paint_nectar_trail(
                window,
                x0,
                y0,
                cx_ctrl,
                cy_ctrl,
                x2,
                y2,
                u,
                0xfbbf2400,
                compact,
            );

            paint_bee(window, bx, by, angle, scale, t, bf * 1.9, BeeRole::Forager);
        }
    }

    // 6b. Cyan Macrophage Healer Bees swarming to repair any Dead/Suspect cells (or patrolling on burst!)
    let healer_targets: Vec<usize> = if !damaged_indices.is_empty() {
        damaged_indices
    } else if burst > 0.15 && alive_indices.len() > 1 {
        vec![alive_indices[1]]
    } else {
        Vec::new()
    };

    for (h, &target_idx) in healer_targets.iter().take(4).enumerate() {
        let (tx, ty, _) = cell_positions[target_idx];
        let (qx, qy, _) = cell_positions[0];
        let hf = h as f32;
        let u = ((t * 0.55 + hf * 0.31) % 1.0 + 1.0) % 1.0;

        // Orbit and dart between Queen and wounded cell
        let (bx, by, angle) = if u < 0.6 {
            let p = u / 0.6;
            let cx_c = (qx + tx) * 0.5 - (ty - qy) * 0.38;
            let cy_c = (qy + ty) * 0.5 + (tx - qx) * 0.38;
            paint_nectar_trail(window, qx, qy, cx_c, cy_c, tx, ty, p, 0x38bdf800, compact);
            eval_quad_bezier(qx, qy, cx_c, cy_c, tx, ty, p)
        } else {
            // Tight healing hover orbit directly over the damaged cell
            let orbit_a = (u - 0.6) / 0.4 * TAU + hf;
            let r_orb = hex_r * 0.65;
            let bx = tx + orbit_a.cos() * r_orb;
            let by = ty + orbit_a.sin() * r_orb;
            (bx, by, orbit_a + PI * 0.5)
        };

        paint_bee(
            window,
            bx,
            by,
            angle,
            if compact { 0.8 } else { 1.05 },
            t * 1.25,
            hf * 2.4,
            BeeRole::Healer,
        );
    }

    // 6c. Violet Immune Guard Bees circling any Quarantined cells
    for (g, &q_idx) in quarantined_indices.iter().take(3).enumerate() {
        let (tx, ty, _) = cell_positions[q_idx];
        let orbit_a = t * 2.8 + g as f32 * 2.1;
        let r_orb = hex_r * 1.15;
        let bx = tx + orbit_a.cos() * r_orb;
        let by = ty + orbit_a.sin() * r_orb;
        paint_bee(
            window,
            bx,
            by,
            orbit_a + PI * 0.5,
            0.95,
            t * 1.3,
            g as f32,
            BeeRole::Guard,
        );
    }
}

/// Sculpted minimalist vector bee painted on GPU with fluttering wings, golden-striped body,
/// head, antennae, and subtle ambient halo.
fn paint_bee(
    window: &mut Window,
    x: f32,
    y: f32,
    angle: f32,
    scale: f32,
    t: f32,
    phase: f32,
    role: BeeRole,
) {
    let cos_a = angle.cos();
    let sin_a = angle.sin();

    // Helper: transform local bee coordinates (lx = forward, ly = right) into screen point
    let xf = |lx: f32, ly: f32| -> Point<Pixels> {
        let sx = lx * scale;
        let sy = ly * scale;
        point(
            px(x + sx * cos_a - sy * sin_a),
            px(y + sx * sin_a + sy * cos_a),
        )
    };

    let (body_col, glow_rgb, wing_rgb) = match role {
        BeeRole::Forager => (0xfbbf24ff, 0xf59e0b00, 0xe2e8f000),
        BeeRole::Healer => (0x38bdf8ff, 0x0ea5e900, 0xbae6fd00),
        BeeRole::Guard => (0xc084fcff, 0xa855f700, 0xe9d5ff00),
    };

    // 1. Soft atmospheric glow halo around the bee
    paint_circle_fill(window, x, y, 10.5 * scale, with_alpha(glow_rgb, 34));

    // 2. Fluttering iridescent wings (26 Hz wingbeat!)
    let flap = (t * 28.0 + phase).sin();
    let wing_span = 7.2 + flap * 3.0;
    let wing_sweep = -2.2 + flap * 1.1;
    let wing_alpha = (115.0 + flap.abs() * 70.0) as u32;
    let wing_color = with_alpha(wing_rgb, wing_alpha);

    for side in [-1.0_f32, 1.0_f32] {
        let mut w = PathBuilder::fill();
        w.move_to(xf(0.6, side * 1.2));
        w.line_to(xf(wing_sweep + 2.6, side * (wing_span * 0.75)));
        w.line_to(xf(wing_sweep - 0.6, side * wing_span));
        w.line_to(xf(wing_sweep - 2.6, side * (wing_span * 0.55)));
        w.close();
        if let Ok(path) = w.build() {
            window.paint_path(path, rgba(wing_color));
        }
    }

    // 3. Sculpted oval bee body (pointed tail -> plump golden abdomen -> thorax)
    let mut body = PathBuilder::fill();
    let segs = 12;
    for i in 0..segs {
        let a = (i as f32 / segs as f32) * TAU;
        let lx = a.cos() * 6.4 - 0.6;
        let ly = a.sin() * 3.4;
        let pt = xf(lx, ly);
        if i == 0 {
            body.move_to(pt);
        } else {
            body.line_to(pt);
        }
    }
    body.close();
    if let Ok(path) = body.build() {
        window.paint_path(path, rgba(body_col));
    }

    // 4. Crisp obsidian stripes across the bee's abdomen
    for stripe_x in [-3.4_f32, -0.8_f32] {
        let mut s = PathBuilder::stroke(px(1.5 * scale));
        s.move_to(xf(stripe_x, -2.7));
        s.line_to(xf(stripe_x, 2.7));
        if let Ok(path) = s.build() {
            window.paint_path(path, rgba(0x111318ee));
        }
    }

    // 5. Tiny dark head + stinger tip + delicate antennae
    let head = xf(5.4, 0.0);
    paint_circle_fill(window, f32::from(head.x), f32::from(head.y), 2.2 * scale, 0x181b24ff);

    for side in [-1.0_f32, 1.0_f32] {
        let mut ant = PathBuilder::stroke(px(0.9 * scale));
        ant.move_to(xf(6.6, side * 0.8));
        ant.line_to(xf(9.2, side * 2.4));
        if let Ok(path) = ant.build() {
            window.paint_path(path, rgba(0xfde68aaa));
        }
    }
}

fn paint_nectar_trail(
    window: &mut Window,
    x0: f32,
    y0: f32,
    cx: f32,
    cy: f32,
    x2: f32,
    y2: f32,
    u: f32,
    rgb_base: u32,
    compact: bool,
) {
    let steps = if compact { 3 } else { 5 };
    for s in 1..=steps {
        let tu = (u - s as f32 * 0.032).max(0.0);
        if tu <= 0.001 {
            continue;
        }
        let (tx, ty, _) = eval_quad_bezier(x0, y0, cx, cy, x2, y2, tu);
        let fade = 1.0 - (s as f32 / (steps as f32 + 1.0));
        paint_circle_fill(
            window,
            tx,
            ty,
            (1.9 * fade).max(0.8),
            with_alpha(rgb_base, (fade * 95.0) as u32),
        );
    }
}

fn eval_quad_bezier(
    x0: f32,
    y0: f32,
    cx: f32,
    cy: f32,
    x2: f32,
    y2: f32,
    u: f32,
) -> (f32, f32, f32) {
    let inv = 1.0 - u;
    let x = inv * inv * x0 + 2.0 * inv * u * cx + u * u * x2;
    let y = inv * inv * y0 + 2.0 * inv * u * cy + u * u * y2;
    let dx = 2.0 * inv * (cx - x0) + 2.0 * u * (x2 - cx);
    let dy = 2.0 * inv * (cy - y0) + 2.0 * u * (y2 - cy);
    (x, y, dy.atan2(dx))
}

fn axial_to_pixel(q: i32, r: i32, size: f32, cx: f32, cy: f32) -> (f32, f32) {
    let qf = q as f32;
    let rf = r as f32;
    // Pointy-top hexagon axial projection
    let x = cx + size * (3.0_f32.sqrt() * qf + 3.0_f32.sqrt() * 0.5 * rf);
    let y = cy + size * (1.5 * rf);
    (x, y)
}

fn compact_hex_slot(idx: usize) -> (i32, i32) {
    const WIDE: [(i32, i32); 15] = [
        (0, 0),
        (1, 0), (-1, 0), (0, -1), (1, -1), (0, 1), (-1, 1),
        (2, 0), (-2, 0), (2, -1), (-2, 1), (3, 0), (-3, 0), (3, -1), (-3, 1),
    ];
    WIDE[idx % WIDE.len()]
}

fn paint_hex_fill(window: &mut Window, cx: f32, cy: f32, radius: f32, color_rgba: u32) {
    let mut b = PathBuilder::fill();
    for i in 0..6 {
        let angle = (i as f32) * (PI / 3.0) - PI / 6.0;
        let pt = point(px(cx + radius * angle.cos()), px(cy + radius * angle.sin()));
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

fn paint_hex_stroke(
    window: &mut Window,
    cx: f32,
    cy: f32,
    radius: f32,
    stroke_w: f32,
    color_rgba: u32,
) {
    let mut b = PathBuilder::stroke(px(stroke_w));
    for i in 0..=6 {
        let angle = ((i % 6) as f32) * (PI / 3.0) - PI / 6.0;
        let pt = point(px(cx + radius * angle.cos()), px(cy + radius * angle.sin()));
        if i == 0 {
            b.move_to(pt);
        } else {
            b.line_to(pt);
        }
    }
    if let Ok(path) = b.build() {
        window.paint_path(path, rgba(color_rgba));
    }
}

fn paint_circle_fill(window: &mut Window, cx: f32, cy: f32, radius: f32, color_rgba: u32) {
    let mut b = PathBuilder::fill();
    let segs = 14;
    for i in 0..segs {
        let a = (i as f32 / segs as f32) * TAU;
        let pt = point(px(cx + radius * a.cos()), px(cy + radius * a.sin()));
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

fn paint_line(
    window: &mut Window,
    x0: f32,
    y0: f32,
    x1: f32,
    y1: f32,
    stroke_w: f32,
    color_rgba: u32,
) {
    let mut b = PathBuilder::stroke(px(stroke_w));
    b.move_to(point(px(x0), px(y0)));
    b.line_to(point(px(x1), px(y1)));
    if let Ok(path) = b.build() {
        window.paint_path(path, rgba(color_rgba));
    }
}

fn with_alpha(rgb_shifted: u32, alpha: u32) -> u32 {
    (rgb_shifted & 0xFFFF_FF00) | (alpha.min(255))
}
