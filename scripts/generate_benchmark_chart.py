#!/usr/bin/env python3
"""Render the Pages and README benchmark chart from the checked-in simulation."""

import json
from pathlib import Path
from xml.sax.saxutils import escape


DOCS = Path(__file__).resolve().parents[1] / "docs"
SOURCE = DOCS / "book/assets/sim_benchmark_results.json"
OUTPUT = DOCS / "assets/benchmark-224-node.svg"

SERIES = (
    ("mesh_hold_replication", "MeshHold 3×", "#8e9a84"),
    ("static_reed_solomon", "Static RS(6,4)", "#b2c73a"),
    ("s3_hive_adaptive_v3", "S3-Hive v3", "#d2ff00"),
)


def metric_panel(y, title, scale, values, lower, upper, format_value, note=""):
    elements = [
        f'<g transform="translate(30 {y})">',
        '  <rect width="540" height="116" rx="10" fill="#1e231a" stroke="#373e32"/>',
        f'  <text class="metric" x="16" y="26">{title}</text>',
        f'  <text class="scale" x="524" y="25" text-anchor="end">{scale}</text>',
    ]
    for row, (value, (_, _, color)) in enumerate(zip(values, SERIES)):
        row_y = 38 + row * 20
        length = 404 * (value - lower) / (upper - lower)
        elements.extend((
            f'  <rect x="16" y="{row_y}" width="404" height="10" rx="2" fill="#30372b"/>',
            f'  <rect x="16" y="{row_y}" width="{length:.2f}" height="10" rx="2" fill="{color}"/>',
            f'  <text class="value" x="524" y="{row_y + 10}" fill="{color}" '
            f'text-anchor="end">{format_value(value)}</text>',
        ))
    if note:
        elements.append(f'  <text class="note" x="16" y="106">{note}</text>')
    elements.append('</g>')
    return "\n".join(elements)


def main():
    data = json.loads(SOURCE.read_text(encoding="utf-8"))
    by_architecture = {result["architecture"]: result for result in data["results"]}
    results = [by_architecture[architecture] for architecture, _, _ in SERIES]
    availability = [result["read_availability_percent"] for result in results]
    repair = [result["repair_bandwidth_gb"] for result in results]
    storage = [result["storage_amplification"] for result in results]
    loss = max(result["data_loss_probability"] for result in results) * 100
    repair_reduction = 100 * (1 - repair[2] / repair[1])
    storage_reduction = 100 * (1 - storage[2] / storage[0])

    legend = []
    for x, (_, label, color) in zip((30, 197, 402), SERIES):
        legend.append(f'<rect x="{x}" y="105" width="12" height="12" rx="2" fill="{color}"/>')
        legend.append(f'<text class="series" x="{x + 20}" y="116" fill="{color}">{label}</text>')

    panels = [
        metric_panel(135, "Read availability", "99%–100% scale", availability, 99, 100,
                     lambda value: f"{value:.3f}%", "Higher is better"),
        metric_panel(260, "Repair traffic", "0–6,000 GB scale", repair, 0, 6000,
                     lambda value: f"{value:,.1f} GB", f"S3-Hive v3 · {repair_reduction:.1f}% less than Static RS"),
        metric_panel(385, "Storage amplification", "0–3× scale", storage, 0, 3,
                     lambda value: f"{value:.2f}×", f"S3-Hive v3 · {storage_reduction:.1f}% less than MeshHold"),
    ]
    summary = " ".join(
        f"{label} recorded {availability[index]:.3f}% read availability, "
        f"{repair[index]:,.1f} GB repair traffic, and {storage[index]:.2f}× storage amplification."
        for index, (_, label, _) in enumerate(SERIES)
    )
    legend_markup = "\n".join(legend)
    panel_markup = "\n".join(panels)
    svg = f'''<svg xmlns="http://www.w3.org/2000/svg" width="600" height="550" viewBox="0 0 600 550" role="img" aria-labelledby="title description">
<title id="title">224-node deterministic simulation benchmark</title>
<desc id="description">Seed {data['seed']}, {data['simulated_days']:g} simulated days. {escape(data['fleet_summary'])}. {summary} Highest data loss across the three architectures was {loss:.4f}%.</desc>
<style>
  text {{ font-family: system-ui, sans-serif; }}
  .heading {{ font-size: 40px; font-weight: 750; letter-spacing: -1.8px; fill: #f4f4ee; }}
  .series {{ font-size: 16px; font-weight: 650; }}
  .metric {{ font-size: 21px; font-weight: 700; letter-spacing: -.4px; fill: #f4f4ee; }}
  .meta, .scale, .value, .note {{ font-family: ui-monospace, 'SFMono-Regular', Consolas, monospace; }}
  .meta {{ font-size: 14px; font-weight: 650; letter-spacing: 1px; fill: #a6ae9d; }}
  .scale {{ font-size: 13px; fill: #a6ae9d; }}
  .value {{ font-size: 15px; font-weight: 650; }}
  .note {{ font-size: 13px; fill: #a6ae9d; }}
</style>
<rect width="600" height="550" rx="14" fill="#141811"/>
<g fill="none" stroke="#dce0d5" stroke-opacity=".11">
  <path d="M337 0c20 30 91 6 150 40 44 25 71 5 113 18"/>
  <path d="M354 0c24 17 88 3 139 29 40 20 76 3 107 17"/>
  <path d="M387 0c31 10 75 6 109 19 40 15 75 2 104 12"/>
  <path d="M448 0c22 4 47 6 64 13 31 9 60 0 88 5"/>
</g>
<rect x="30" y="27" width="18" height="4" fill="#d2ff00"/>
<text class="meta" x="59" y="35">SEED {data['seed']} · {data['simulated_days']:g} SIMULATED DAYS</text>
<text class="heading" x="30" y="80">224-node lab</text>
{legend_markup}
{panel_markup}
<text class="meta" x="30" y="530">MAXIMUM DATA LOSS · {loss:.4f}%</text>
</svg>
'''
    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    OUTPUT.write_text(svg, encoding="utf-8")


if __name__ == "__main__":
    main()
