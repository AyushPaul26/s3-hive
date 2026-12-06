#!/usr/bin/env python3
"""
S3-Hive Visual Architecture Engine
Generates:
  1. 8 editable Excalidraw v2 (.excalidraw) diagrams with rich multi-primitive
     realistic hardware objects (MacBook Pro, Mac Studio, 4-Bay NAS Tower, iPhone,
     Cloud Witness Vault, Hexagonal RS Shards, Zero-Knowledge Safe, Finder Folder),
     never boring plain boxes.
  2. 8 publication-grade, infinitely crisp vector SVGs (docs/diagrams/*.svg)
     with gradients, brushed-metal hardware shading, glowing LEDs, and O'Reilly
     editorial typography for both GitHub README and the 120+ page PDF book.
  3. 4 smooth supersampled animated GIFs (docs/diagrams/animated/*.gif) showing
     real hardware nodes performing Reed-Solomon self-healing, 3-Lane privacy
     isolation, Hedged Quorum read races, and 3-Way Bidirectional Folder Sync.
"""

import json
import math
import os
import random
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

ROOT = Path("/Users/samarthmahendra/Downloads/s3")
DIAG_DIR = ROOT / "docs" / "diagrams"
ANIM_DIR = DIAG_DIR / "animated"
DIAG_DIR.mkdir(parents=True, exist_ok=True)
ANIM_DIR.mkdir(parents=True, exist_ok=True)

# =============================================================================
# PART 1: EXCALIDRAW v2 REALISTIC-OBJECT BUILDER
# =============================================================================

class ExcalidrawDoc:
    def __init__(self, name: str, width: int = 1280, height: int = 740):
        self.name = name
        self.width = width
        self.height = height
        self.elements = []
        self._rng = random.Random(hash(name) & 0xFFFFFFFF)
        self._id_counter = 0

    def _next_id(self, prefix="el"):
        self._id_counter += 1
        return f"{prefix}_{self._id_counter:04d}"

    def _base(self, typ, x, y, w, h, stroke="#1d1d1f", bg="transparent",
              fill_style="solid", sw=2, ss="solid", rough=1, opacity=100,
              roundness=None, groups=None):
        el = {
            "id": self._next_id(typ[:3]),
            "type": typ,
            "x": round(x, 1),
            "y": round(y, 1),
            "width": round(w, 1),
            "height": round(h, 1),
            "angle": 0,
            "strokeColor": stroke,
            "backgroundColor": bg,
            "fillStyle": fill_style,
            "strokeWidth": sw,
            "strokeStyle": ss,
            "roughness": rough,
            "opacity": opacity,
            "groupIds": list(groups) if groups else [],
            "frameId": None,
            "roundness": roundness,
            "seed": self._rng.randint(1, 2_000_000_000),
            "version": 1,
            "versionNonce": self._rng.randint(1, 2_000_000_000),
            "isDeleted": False,
            "boundElements": None,
            "updated": 1733440000000,
            "link": None,
            "locked": False,
        }
        return el

    def rect(self, x, y, w, h, stroke="#1d1d1f", bg="transparent", fill_style="solid",
             sw=2, ss="solid", rough=1, rounded=True, opacity=100, groups=None):
        el = self._base("rectangle", x, y, w, h, stroke, bg, fill_style, sw, ss, rough,
                        opacity, {"type": 3} if rounded else None, groups)
        self.elements.append(el)
        return el

    def ellipse(self, x, y, w, h, stroke="#1d1d1f", bg="transparent", fill_style="solid",
                sw=2, ss="solid", rough=1, opacity=100, groups=None):
        el = self._base("ellipse", x, y, w, h, stroke, bg, fill_style, sw, ss, rough,
                        opacity, {"type": 2}, groups)
        self.elements.append(el)
        return el

    def polygon(self, pts, stroke="#1d1d1f", bg="transparent", fill_style="solid",
                sw=2, ss="solid", rough=1, opacity=100, groups=None, closed=True):
        xs = [p[0] for p in pts]
        ys = [p[1] for p in pts]
        x0, y0 = min(xs), min(ys)
        w, h = max(xs) - x0, max(ys) - y0
        rel = [[round(p[0] - x0, 1), round(p[1] - y0, 1)] for p in pts]
        if closed and rel[0] != rel[-1]:
            rel.append(rel[0])
        el = self._base("line", x0, y0, max(w, 1), max(h, 1), stroke, bg, fill_style,
                        sw, ss, rough, opacity, None, groups)
        el["points"] = rel
        el["lastCommittedPoint"] = None
        el["startBinding"] = None
        el["endBinding"] = None
        el["startArrowhead"] = None
        el["endArrowhead"] = None
        self.elements.append(el)
        return el

    def arrow(self, pts, stroke="#0071e3", sw=2.5, ss="solid", start_head=None,
              end_head="arrow", label=None, label_color=None, rough=1):
        xs = [p[0] for p in pts]
        ys = [p[1] for p in pts]
        x0, y0 = pts[0][0], pts[0][1]
        rel = [[round(p[0] - x0, 1), round(p[1] - y0, 1)] for p in pts]
        w = max(max(xs) - min(xs), 1)
        h = max(max(ys) - min(ys), 1)
        el = self._base("arrow", x0, y0, w, h, stroke, "transparent", "solid", sw, ss, rough,
                        100, {"type": 2}, None)
        el["points"] = rel
        el["lastCommittedPoint"] = None
        el["startBinding"] = None
        el["endBinding"] = None
        el["startArrowhead"] = start_head
        el["endArrowhead"] = end_head
        self.elements.append(el)
        if label:
            mid = pts[len(pts) // 2]
            if len(pts) == 2:
                mx = (pts[0][0] + pts[1][0]) / 2
                my = (pts[0][1] + pts[1][1]) / 2 - 16
            else:
                mx, my = mid[0], mid[1] - 18
            self.text(mx - len(label) * 3.4, my, label, size=13,
                      color=label_color or stroke, align="center", font=1)
        return el

    def text(self, x, y, content, size=16, color="#1d1d1f", align="left", font=1,
             groups=None):
        lines = content.split("\n")
        max_len = max(len(l) for l in lines) if lines else 1
        w = max(max_len * size * 0.56, 20)
        h = len(lines) * size * 1.3
        el = self._base("text", x, y, w, h, color, "transparent", "solid", 1, "solid",
                        0, 100, None, groups)
        el["text"] = content
        el["fontSize"] = size
        el["fontFamily"] = font  # 1=Virgil, 2=Helvetica, 3=Cascadia/Mono
        el["textAlign"] = align
        el["verticalAlign"] = "top"
        el["containerId"] = None
        el["originalText"] = content
        el["lineHeight"] = 1.25
        self.elements.append(el)
        return el

    # --- REALISTIC HARDWARE & OBJECT STAMPS (multi-primitive grouped art) ---

    def title_banner(self, title, subtitle):
        self.rect(24, 18, self.width - 48, 72, stroke="#e2e4ea", bg="#fbfbfd",
                  sw=1.5, rough=0)
        self.rect(24, 18, 6, 72, stroke="#b83b28", bg="#b83b28", sw=1, rough=0, rounded=False)
        self.text(46, 28, title, size=22, color="#1d1d1f", font=2)
        self.text(46, 58, subtitle, size=13, color="#6e6e73", font=2)

    def macbook(self, x, y, label, sub="", accent="#0071e3", badge=None, weathered=False):
        g = [self._next_id("grp_mb")]
        chassis = "#d9a77c" if weathered else "#d8dce3"
        chassis_st = "#8c562c" if weathered else "#5a6270"
        screen_bg = "#2b1d14" if weathered else "#151924"
        # Screen lid outer aluminum
        self.rect(x + 14, y, 128, 82, stroke=chassis_st, bg=chassis, sw=2, groups=g)
        # Dark display bezel
        self.rect(x + 20, y + 6, 116, 68, stroke="#2d3340", bg=screen_bg, sw=1.5, groups=g)
        # Tiny camera notch
        self.ellipse(x + 76, y + 8, 4, 4, stroke="#6c7080", bg="#6c7080", sw=1, rough=0, groups=g)
        # Glowing mini UI bars on screen
        self.rect(x + 28, y + 18, 36, 48, stroke=accent, bg=accent, fill_style="hachure", sw=1, opacity=75, groups=g)
        self.rect(x + 70, y + 18, 58, 18, stroke="#e5e7eb", bg="#2c3448", sw=1, groups=g)
        self.rect(x + 70, y + 42, 58, 24, stroke="#e5e7eb", bg="#232a3b", sw=1, groups=g)
        # Angled aluminum keyboard deck (trapezoid)
        self.polygon([
            (x + 12, y + 83), (x + 144, y + 83),
            (x + 158, y + 105), (x - 2, y + 105)
        ], stroke=chassis_st, bg=chassis, sw=2, groups=g)
        # Keyboard dark recess & trackpad
        self.polygon([
            (x + 22, y + 86), (x + 134, y + 86),
            (x + 140, y + 95), (x + 16, y + 95)
        ], stroke="#4b5563", bg="#374151", sw=1, groups=g)
        self.rect(x + 62, y + 97, 32, 6, stroke="#6b7280", bg="#bfc5cf", sw=1, rough=0, groups=g)
        # Label + sub
        self.text(x + 6, y + 112, label, size=14, color="#1d1d1f", font=2, groups=g)
        if sub:
            self.text(x + 6, y + 131, sub, size=11, color="#6e6e73", font=3, groups=g)
        if badge:
            btxt, bcol, bbg = badge
            self.rect(x + 92, y - 14, max(len(btxt) * 7 + 16, 62), 22, stroke=bcol, bg=bbg, sw=1.5, rough=0, groups=g)
            self.text(x + 100, y - 10, btxt, size=11, color=bcol, font=2, groups=g)

    def mac_studio(self, x, y, label, sub="", badge=None):
        g = [self._next_id("grp_ms")]
        # Top anodized deck (perspective)
        self.polygon([
            (x + 16, y), (x + 116, y), (x + 132, y + 20), (x, y + 20)
        ], stroke="#6e7685", bg="#eef0f4", sw=2, groups=g)
        # Front brushed aluminum chassis
        self.rect(x, y + 20, 132, 58, stroke="#5a6270", bg="#d5dae2", sw=2, groups=g)
        # Dark recessed vent base
        self.rect(x + 12, y + 78, 108, 9, stroke="#374151", bg="#1f2937", sw=1.5, groups=g)
        # Front Thunderbolt USB-C ports + SD slot
        self.rect(x + 18, y + 44, 14, 5, stroke="#1f2937", bg="#111827", sw=1, rough=0, groups=g)
        self.rect(x + 38, y + 44, 14, 5, stroke="#1f2937", bg="#111827", sw=1, rough=0, groups=g)
        self.rect(x + 60, y + 43, 24, 6, stroke="#1f2937", bg="#111827", sw=1, rough=0, groups=g)
        # Glowing emerald LED
        self.ellipse(x + 112, y + 60, 7, 7, stroke="#16a34a", bg="#22c55e", sw=1, rough=0, groups=g)
        self.text(x + 4, y + 95, label, size=14, color="#1d1d1f", font=2, groups=g)
        if sub:
            self.text(x + 4, y + 114, sub, size=11, color="#6e6e73", font=3, groups=g)
        if badge:
            btxt, bcol, bbg = badge
            self.rect(x + 62, y - 16, max(len(btxt) * 7 + 16, 62), 22, stroke=bcol, bg=bbg, sw=1.5, rough=0, groups=g)
            self.text(x + 70, y - 12, btxt, size=11, color=bcol, font=2, groups=g)

    def nas_tower(self, x, y, label, sub="", fault_bay=None, badge=None):
        g = [self._next_id("grp_nas")]
        # Main slate aluminum tower
        self.rect(x, y, 124, 108, stroke="#334155", bg="#475569", sw=2, groups=g)
        # Top subtle bevel
        self.polygon([
            (x + 8, y - 10), (x + 132, y - 10), (x + 124, y), (x, y)
        ], stroke="#475569", bg="#64748b", sw=1.5, groups=g)
        # 4 Hot-swap drive bays
        for i in range(4):
            by = y + 10 + i * 22
            is_fault = (fault_bay == i)
            bay_bg = "#7f1d1d" if is_fault else "#1e293b"
            bay_st = "#ef4444" if is_fault else "#94a3b8"
            led_col = "#ef4444" if is_fault else "#22c55e"
            self.rect(x + 10, by, 84, 16, stroke=bay_st, bg=bay_bg, sw=1.5, rough=0, groups=g)
            # Latch handle
            self.rect(x + 16, by + 5, 22, 6, stroke="#64748b", bg="#334155", sw=1, rough=0, groups=g)
            # Status LED
            self.ellipse(x + 102, by + 4, 8, 8, stroke=led_col, bg=led_col, sw=1, rough=0, groups=g)
        self.text(x + 2, y + 115, label, size=14, color="#1d1d1f", font=2, groups=g)
        if sub:
            self.text(x + 2, y + 134, sub, size=11, color="#6e6e73", font=3, groups=g)
        if badge:
            btxt, bcol, bbg = badge
            self.rect(x + 56, y - 24, max(len(btxt) * 7 + 16, 62), 22, stroke=bcol, bg=bbg, sw=1.5, rough=0, groups=g)
            self.text(x + 64, y - 20, btxt, size=11, color=bcol, font=2, groups=g)

    def iphone(self, x, y, label, sub=""):
        g = [self._next_id("grp_ip")]
        self.rect(x, y, 56, 102, stroke="#374151", bg="#1f2937", sw=2.5, groups=g)
        self.rect(x + 5, y + 6, 46, 90, stroke="#4b5563", bg="#f5f5f7", sw=1, groups=g)
        # Dynamic Island
        self.rect(x + 19, y + 10, 18, 5, stroke="#111827", bg="#111827", sw=1, rough=0, groups=g)
        # Mini app cards
        self.rect(x + 9, y + 22, 38, 18, stroke="#0071e3", bg="#dbeafe", sw=1, rough=0, groups=g)
        self.rect(x + 9, y + 45, 38, 14, stroke="#cbd5e1", bg="#ffffff", sw=1, rough=0, groups=g)
        self.rect(x + 9, y + 63, 38, 14, stroke="#cbd5e1", bg="#ffffff", sw=1, rough=0, groups=g)
        # Home bar
        self.rect(x + 18, y + 89, 20, 3, stroke="#9ca3af", bg="#9ca3af", sw=1, rough=0, groups=g)
        self.text(x - 16, y + 109, label, size=13, color="#1d1d1f", font=2, groups=g)
        if sub:
            self.text(x - 22, y + 127, sub, size=11, color="#6e6e73", font=3, groups=g)

    def cloud_witness(self, x, y, label, sub="", badge=None):
        g = [self._next_id("grp_cw")]
        # Sculpted cloud silhouette (3 overlapping ellipses + base rect)
        self.ellipse(x + 6, y + 26, 60, 48, stroke="#d97706", bg="#fef3c7", sw=2, groups=g)
        self.ellipse(x + 36, y + 4, 78, 64, stroke="#d97706", bg="#fef3c7", sw=2, groups=g)
        self.ellipse(x + 86, y + 24, 58, 50, stroke="#d97706", bg="#fef3c7", sw=2, groups=g)
        self.rect(x + 26, y + 42, 98, 34, stroke="#fef3c7", bg="#fef3c7", sw=1, rough=0, groups=g)
        # Internal encrypted vault cylinder + golden padlock
        self.rect(x + 48, y + 28, 54, 40, stroke="#92400e", bg="#ffffff", sw=1.8, groups=g)
        # Padlock shackle + body
        self.ellipse(x + 66, y + 32, 18, 18, stroke="#b45309", bg="transparent", sw=2, groups=g)
        self.rect(x + 63, y + 43, 24, 18, stroke="#92400e", bg="#f59e0b", sw=1.8, groups=g)
        self.text(x + 4, y + 84, label, size=14, color="#1d1d1f", font=2, groups=g)
        if sub:
            self.text(x + 4, y + 103, sub, size=11, color="#92400e", font=3, groups=g)
        if badge:
            btxt, bcol, bbg = badge
            self.rect(x + 64, y - 16, max(len(btxt) * 7 + 16, 62), 22, stroke=bcol, bg=bbg, sw=1.5, rough=0, groups=g)
            self.text(x + 72, y - 12, btxt, size=11, color=bcol, font=2, groups=g)

    def hex_shard(self, cx, cy, r, label, stroke="#b45309", bg="#fef3c7", cracked=False):
        g = [self._next_id("grp_hex")]
        pts = []
        for i in range(6):
            ang = math.radians(60 * i - 30)
            pts.append((cx + r * math.cos(ang), cy + r * math.sin(ang)))
        self.polygon(pts, stroke=stroke, bg=bg, sw=2, groups=g)
        if cracked:
            self.polygon([(cx - r*0.4, cy - r*0.5), (cx + r*0.1, cy), (cx - r*0.2, cy + r*0.55)],
                         stroke="#dc2626", bg="transparent", sw=2.5, closed=False, groups=g)
        self.text(cx - len(label) * 3.8, cy - 8, label, size=12, color=stroke, font=3, groups=g)

    def vault_safe(self, x, y, label, sub="", accent="#7d4cdb"):
        g = [self._next_id("grp_vf")]
        self.rect(x, y, 108, 96, stroke=accent, bg="#f3e8ff", sw=2.5, groups=g)
        self.rect(x + 10, y + 10, 88, 76, stroke=accent, bg="#ffffff", sw=1.5, groups=g)
        # Vault locking wheel
        self.ellipse(x + 34, y + 28, 40, 40, stroke=accent, bg="#ede9fe", sw=2, groups=g)
        self.ellipse(x + 48, y + 42, 12, 12, stroke="#b45309", bg="#fbbf24", sw=1.5, groups=g)
        self.text(x, y + 104, label, size=14, color="#1d1d1f", font=2, groups=g)
        if sub:
            self.text(x, y + 123, sub, size=11, color="#6e6e73", font=3, groups=g)

    def finder_folder(self, x, y, label, sub=""):
        g = [self._next_id("grp_fd")]
        self.polygon([
            (x, y + 10), (x + 38, y + 10), (x + 48, y + 22),
            (x + 112, y + 22), (x + 112, y + 84), (x, y + 84)
        ], stroke="#0071e3", bg="#dbeafe", sw=2, groups=g)
        self.rect(x + 6, y + 32, 100, 46, stroke="#3b82f6", bg="#eff6ff", sw=1.5, groups=g)
        self.text(x + 4, y + 92, label, size=14, color="#1d1d1f", font=2, groups=g)
        if sub:
            self.text(x + 4, y + 111, sub, size=11, color="#6e6e73", font=3, groups=g)

    def save(self, path: Path):
        payload = {
            "type": "excalidraw",
            "version": 2,
            "source": "https://github.com/samarthmahendraneu/s3-fly",
            "elements": self.elements,
            "appState": {
                "gridSize": None,
                "viewBackgroundColor": "#ffffff",
            },
            "files": {},
        }
        path.write_text(json.dumps(payload, indent=2), encoding="utf-8")


# =============================================================================
# PART 2: PUBLICATION-GRADE REALISTIC-HARDWARE SVG RENDERER
# =============================================================================

SVG_DEFS = """
  <defs>
    <style>
      .t-title { font-family: -apple-system, BlinkMacSystemFont, "SF Pro Display", "Helvetica Neue", Arial, sans-serif; font-weight: 700; fill: #1d1d1f; }
      .t-sub   { font-family: -apple-system, BlinkMacSystemFont, "SF Pro Text", "Helvetica Neue", Arial, sans-serif; font-weight: 400; fill: #6e6e73; }
      .t-lbl   { font-family: -apple-system, BlinkMacSystemFont, "SF Pro Text", "Helvetica Neue", Arial, sans-serif; font-weight: 600; fill: #1d1d1f; }
      .t-mono  { font-family: "SF Mono", Menlo, Consolas, monospace; font-weight: 500; }
      .t-pill  { font-family: -apple-system, BlinkMacSystemFont, "SF Pro Text", sans-serif; font-weight: 600; }
    </style>
    <filter id="cardShadow" x="-10%" y="-10%" width="125%" height="130%">
      <feDropShadow dx="0" dy="6" stdDeviation="8" flood-color="#0f172a" flood-opacity="0.09"/>
    </filter>
    <filter id="softGlow" x="-20%" y="-20%" width="140%" height="140%">
      <feDropShadow dx="0" dy="2" stdDeviation="4" flood-color="#d97706" flood-opacity="0.28"/>
    </filter>
    <linearGradient id="aluGrad" x1="0%" y1="0%" x2="0%" y2="100%">
      <stop offset="0%" stop-color="#f1f3f7"/>
      <stop offset="50%" stop-color="#dde1e8"/>
      <stop offset="100%" stop-color="#c3c9d4"/>
    </linearGradient>
    <linearGradient id="copperGrad" x1="0%" y1="0%" x2="100%" y2="100%">
      <stop offset="0%" stop-color="#e3b087"/>
      <stop offset="55%" stop-color="#c78352"/>
      <stop offset="100%" stop-color="#9e5d33"/>
    </linearGradient>
    <linearGradient id="nasGrad" x1="0%" y1="0%" x2="100%" y2="100%">
      <stop offset="0%" stop-color="#5a6577"/>
      <stop offset="100%" stop-color="#2e3748"/>
    </linearGradient>
    <linearGradient id="screenGrad" x1="0%" y1="0%" x2="100%" y2="100%">
      <stop offset="0%" stop-color="#1c2438"/>
      <stop offset="100%" stop-color="#0f1422"/>
    </linearGradient>
    <linearGradient id="amberShard" x1="0%" y1="0%" x2="0%" y2="100%">
      <stop offset="0%" stop-color="#fde68a"/>
      <stop offset="55%" stop-color="#f59e0b"/>
      <stop offset="100%" stop-color="#b45309"/>
    </linearGradient>
    <linearGradient id="blueShard" x1="0%" y1="0%" x2="0%" y2="100%">
      <stop offset="0%" stop-color="#bfdbfe"/>
      <stop offset="55%" stop-color="#3b82f6"/>
      <stop offset="100%" stop-color="#1d4ed8"/>
    </linearGradient>
    <linearGradient id="violetShard" x1="0%" y1="0%" x2="0%" y2="100%">
      <stop offset="0%" stop-color="#e9d5ff"/>
      <stop offset="55%" stop-color="#8b5cf6"/>
      <stop offset="100%" stop-color="#5b21b6"/>
    </linearGradient>
    <linearGradient id="redShard" x1="0%" y1="0%" x2="0%" y2="100%">
      <stop offset="0%" stop-color="#fecaca"/>
      <stop offset="55%" stop-color="#ef4444"/>
      <stop offset="100%" stop-color="#991b1b"/>
    </linearGradient>
    <linearGradient id="cloudGrad" x1="0%" y1="0%" x2="0%" y2="100%">
      <stop offset="0%" stop-color="#fffbeb"/>
      <stop offset="100%" stop-color="#fde68a"/>
    </linearGradient>
    <marker id="arrBlue" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="6.5" markerHeight="6.5" orient="auto-start-reverse">
      <path d="M 0 1.2 L 9 5 L 0 8.8 z" fill="#0071e3"/>
    </marker>
    <marker id="arrAmber" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="6.5" markerHeight="6.5" orient="auto-start-reverse">
      <path d="M 0 1.2 L 9 5 L 0 8.8 z" fill="#b45309"/>
    </marker>
    <marker id="arrGreen" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="6.5" markerHeight="6.5" orient="auto-start-reverse">
      <path d="M 0 1.2 L 9 5 L 0 8.8 z" fill="#15803d"/>
    </marker>
    <marker id="arrViolet" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="6.5" markerHeight="6.5" orient="auto-start-reverse">
      <path d="M 0 1.2 L 9 5 L 0 8.8 z" fill="#6d28d9"/>
    </marker>
    <marker id="arrRed" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="6.5" markerHeight="6.5" orient="auto-start-reverse">
      <path d="M 0 1.2 L 9 5 L 0 8.8 z" fill="#dc2626"/>
    </marker>
    <marker id="arrSlate" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="6.5" markerHeight="6.5" orient="auto-start-reverse">
      <path d="M 0 1.2 L 9 5 L 0 8.8 z" fill="#475569"/>
    </marker>
  </defs>
"""


def esc_xml(s: str) -> str:
    return (s.replace("&", "&amp;").replace("<", "&lt;")
             .replace(">", "&gt;").replace('"', "&quot;"))


class RichSvg:
    def __init__(self, width=1240, height=700, title="", subtitle=""):
        self.w = width
        self.h = height
        self.parts = []
        # Clean Apple/O'Reilly alabaster-white canvas
        self.parts.append(f'<rect x="0" y="0" width="{width}" height="{height}" rx="16" fill="#ffffff" stroke="#e5e7eb" stroke-width="1.5"/>')
        if title:
            self.parts.append(f'<rect x="20" y="16" width="{width - 40}" height="64" rx="10" fill="#fbfbfd" stroke="#ebedf2" stroke-width="1"/>')
            self.parts.append(f'<rect x="20" y="16" width="5" height="64" rx="2.5" fill="#b83b28"/>')
            self.parts.append(f'<text x="40" y="42" class="t-title" font-size="19">{esc_xml(title)}</text>')
            self.parts.append(f'<text x="40" y="65" class="t-sub" font-size="12.5">{esc_xml(subtitle)}</text>')

    def add(self, raw: str):
        self.parts.append(raw)

    def zone_box(self, x, y, w, h, title, color="#475569", bg="#f8fafc", dashed=True):
        dash = ' stroke-dasharray="6,5"' if dashed else ''
        self.add(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="14" fill="{bg}" stroke="{color}" stroke-opacity="0.35" stroke-width="1.5"{dash}/>')
        self.add(f'<text x="{x+14}" y="{y+22}" class="t-pill" font-size="11" fill="{color}" letter-spacing="0.06em">{esc_xml(title.upper())}</text>')

    def pill(self, x, y, text, color="#0071e3", bg="#e0f2fe", w=None):
        pw = w if w else max(len(text) * 6.8 + 18, 56)
        self.add(f'<rect x="{x}" y="{y}" width="{pw}" height="21" rx="10.5" fill="{bg}" stroke="{color}" stroke-opacity="0.3" stroke-width="1"/>')
        self.add(f'<text x="{x + pw/2}" y="{y + 14.5}" text-anchor="middle" class="t-pill" font-size="10.5" fill="{color}">{esc_xml(text)}</text>')

    def macbook(self, x, y, label, sub="", accent="#0071e3", badge=None, weathered=False, sleeping=False):
        body_grad = "url(#copperGrad)" if weathered else "url(#aluGrad)"
        stroke_c = "#8c562c" if weathered else "#8e96a4"
        screen_fill = "#241913" if weathered else ("#1a1e29" if sleeping else "url(#screenGrad)")
        s = [f'<g transform="translate({x},{y})" filter="url(#cardShadow)">']
        # Aluminum display lid
        s.append(f'<rect x="12" y="0" width="126" height="82" rx="8" fill="{body_grad}" stroke="{stroke_c}" stroke-width="1.5"/>')
        # Bezel + glowing screen
        s.append(f'<rect x="18" y="6" width="114" height="69" rx="4" fill="{screen_fill}"/>')
        # Camera dot / notch
        s.append('<rect x="65" y="6" width="20" height="4" rx="2" fill="#0b0d14"/>')
        if sleeping:
            s.append('<text x="75" y="45" text-anchor="middle" class="t-mono" font-size="13" fill="#94a3b8">z Z z</text>')
        else:
            # Mini Apple HIG dashboard preview inside screen!
            s.append('<rect x="24" y="15" width="26" height="53" rx="3" fill="#ffffff" fill-opacity="0.12"/>')
            s.append(f'<rect x="55" y="15" width="71" height="20" rx="3" fill="{accent}" fill-opacity="0.32"/>')
            s.append('<rect x="55" y="39" width="33" height="29" rx="3" fill="#ffffff" fill-opacity="0.10"/>')
            s.append('<rect x="93" y="39" width="33" height="29" rx="3" fill="#ffffff" fill-opacity="0.10"/>')
            s.append('<circle cx="31" cy="24" r="2.5" fill="#34d399"/>')
            s.append('<circle cx="31" cy="34" r="2.5" fill="#a78bfa"/>')
            s.append('<circle cx="31" cy="44" r="2.5" fill="#38bdf8"/>')
        # Angled unibody keyboard base
        s.append(f'<polygon points="10,83 140,83 154,104 -4,104" fill="{body_grad}" stroke="{stroke_c}" stroke-width="1.5" stroke-linejoin="round"/>')
        # Keyboard keys recess
        s.append('<polygon points="20,86 130,86 136,95 14,95" fill="#2d3340"/>')
        # Trackpad
        s.append('<rect x="60" y="97" width="30" height="5" rx="1.5" fill="#aeb6c4"/>')
        # Bottom edge lip
        s.append('<rect x="-4" y="104" width="158" height="3.5" rx="1.8" fill="#8e96a4"/>')
        s.append('</g>')
        self.add("\n".join(s))
        self.add(f'<text x="{x+75}" y="{y+124}" text-anchor="middle" class="t-lbl" font-size="13">{esc_xml(label)}</text>')
        if sub:
            self.add(f'<text x="{x+75}" y="{y+140}" text-anchor="middle" class="t-mono" font-size="10.5" fill="#6e6e73">{esc_xml(sub)}</text>')
        if badge:
            self.pill(x + 78, y - 13, badge[0], badge[1], badge[2])

    def mac_studio(self, x, y, label, sub="", badge=None):
        s = [f'<g transform="translate({x},{y})" filter="url(#cardShadow)">']
        # Top anodized aluminum surface
        s.append('<polygon points="14,0 116,0 130,18 0,18" fill="#f3f5f8" stroke="#9aa3b2" stroke-width="1.4" stroke-linejoin="round"/>')
        # Front curved brushed-aluminum block
        s.append('<rect x="0" y="18" width="130" height="56" rx="9" fill="url(#aluGrad)" stroke="#8b94a3" stroke-width="1.5"/>')
        # Subtle top seam
        s.append('<line x1="8" y1="20" x2="122" y2="20" stroke="#ffffff" stroke-opacity="0.8" stroke-width="1.2"/>')
        # Front dual USB-C + SDXC slot + white/emerald status LED
        s.append('<rect x="18" y="45" width="12" height="4.5" rx="2" fill="#1e2430"/>')
        s.append('<rect x="36" y="45" width="12" height="4.5" rx="2" fill="#1e2430"/>')
        s.append('<rect x="56" y="44.5" width="22" height="5.5" rx="1.5" fill="#1e2430"/>')
        s.append('<circle cx="110" cy="56" r="3.5" fill="#22c55e"/>')
        s.append('<circle cx="110" cy="56" r="6" fill="#22c55e" fill-opacity="0.22"/>')
        # Recessed dark circular base foot
        s.append('<rect x="14" y="74" width="102" height="8" rx="3" fill="#272c36"/>')
        s.append('</g>')
        self.add("\n".join(s))
        self.add(f'<text x="{x+65}" y="{y+99}" text-anchor="middle" class="t-lbl" font-size="13">{esc_xml(label)}</text>')
        if sub:
            self.add(f'<text x="{x+65}" y="{y+115}" text-anchor="middle" class="t-mono" font-size="10.5" fill="#6e6e73">{esc_xml(sub)}</text>')
        if badge:
            self.pill(x + 56, y - 14, badge[0], badge[1], badge[2])

    def nas_tower(self, x, y, label, sub="", fault_bay=None, badge=None):
        s = [f'<g transform="translate({x},{y})" filter="url(#cardShadow)">']
        # Top perspective bevel
        s.append('<polygon points="10,-10 124,-10 116,0 0,0" fill="#64748b" stroke="#334155" stroke-width="1.2" stroke-linejoin="round"/>')
        # Right 3D side panel
        s.append('<polygon points="116,0 124,-10 124,96 116,106" fill="#1e293b" stroke="#334155" stroke-width="1.2" stroke-linejoin="round"/>')
        # Front brushed-slate face
        s.append('<rect x="0" y="0" width="116" height="106" rx="7" fill="url(#nasGrad)" stroke="#334155" stroke-width="1.5"/>')
        # 4 Hot-swap NVMe/HDD bays
        for i in range(4):
            by = 10 + i * 22
            fault = (fault_bay == i)
            bfill = "#450a0a" if fault else "#111827"
            bstr = "#ef4444" if fault else "#64748b"
            led = "#ef4444" if fault else "#22c55e"
            s.append(f'<rect x="10" y="{by}" width="78" height="16" rx="3" fill="{bfill}" stroke="{bstr}" stroke-width="1.2"/>')
            s.append(f'<rect x="16" y="{by+5}" width="24" height="6" rx="1.5" fill="#334155"/>')
            # Tiny cooling perforations
            for d in range(4):
                s.append(f'<circle cx="{52 + d*7}" cy="{by+8}" r="1.2" fill="#475569"/>')
            # Glowing status LED
            s.append(f'<circle cx="100" cy="{by+8}" r="3.5" fill="{led}"/>')
            s.append(f'<circle cx="100" cy="{by+8}" r="6.5" fill="{led}" fill-opacity="0.24"/>')
        s.append('</g>')
        self.add("\n".join(s))
        self.add(f'<text x="{x+60}" y="{y+123}" text-anchor="middle" class="t-lbl" font-size="13">{esc_xml(label)}</text>')
        if sub:
            self.add(f'<text x="{x+60}" y="{y+139}" text-anchor="middle" class="t-mono" font-size="10.5" fill="#6e6e73">{esc_xml(sub)}</text>')
        if badge:
            self.pill(x + 42, y - 24, badge[0], badge[1], badge[2])

    def iphone(self, x, y, label, sub="", badge=None):
        s = [f'<g transform="translate({x},{y})" filter="url(#cardShadow)">']
        # Titanium frame
        s.append('<rect x="0" y="0" width="54" height="100" rx="12" fill="#2c313c" stroke="#64748b" stroke-width="1.8"/>')
        # Glass screen
        s.append('<rect x="4" y="4" width="46" height="92" rx="9" fill="#f5f5f7"/>')
        # Dynamic Island
        s.append('<rect x="18" y="8" width="18" height="4.5" rx="2.2" fill="#111827"/>')
        # App header & cards
        s.append('<rect x="8" y="18" width="38" height="16" rx="4" fill="#0071e3" fill-opacity="0.16"/>')
        s.append('<rect x="12" y="24" width="22" height="4" rx="2" fill="#0071e3"/>')
        s.append('<rect x="8" y="38" width="38" height="14" rx="4" fill="#ffffff" stroke="#e5e7eb" stroke-width="1"/>')
        s.append('<rect x="8" y="56" width="38" height="14" rx="4" fill="#ffffff" stroke="#e5e7eb" stroke-width="1"/>')
        s.append('<rect x="8" y="74" width="38" height="12" rx="4" fill="#dcfce7"/>')
        # Home indicator
        s.append('<rect x="17" y="90" width="20" height="2.5" rx="1.2" fill="#9ca3af"/>')
        s.append('</g>')
        self.add("\n".join(s))
        self.add(f'<text x="{x+27}" y="{y+117}" text-anchor="middle" class="t-lbl" font-size="12.5">{esc_xml(label)}</text>')
        if sub:
            self.add(f'<text x="{x+27}" y="{y+133}" text-anchor="middle" class="t-mono" font-size="10" fill="#6e6e73">{esc_xml(sub)}</text>')
        if badge:
            self.pill(x - 16, y - 16, badge[0], badge[1], badge[2])

    def cloud_witness(self, x, y, label, sub="", badge=None):
        s = [f'<g transform="translate({x},{y})" filter="url(#cardShadow)">']
        # Sculpted volumetric cloud path
        s.append('<path d="M 34 76 C 14 76 4 64 4 50 C 4 38 14 28 26 27 C 31 11 47 2 66 2 C 87 2 104 14 108 32 C 122 33 134 43 134 56 C 134 68 123 76 108 76 Z" fill="url(#cloudGrad)" stroke="#d97706" stroke-width="1.8"/>')
        # Internal encrypted S3 storage module
        s.append('<rect x="42" y="25" width="54" height="42" rx="7" fill="#ffffff" stroke="#b45309" stroke-width="1.5"/>')
        # Golden padlock inside
        s.append('<path d="M 61 42 V 36 A 8 8 0 0 1 77 36 V 42" fill="none" stroke="#b45309" stroke-width="2.4" stroke-linecap="round"/>')
        s.append('<rect x="57" y="42" width="24" height="18" rx="4" fill="url(#amberShard)" stroke="#92400e" stroke-width="1.3"/>')
        s.append('<circle cx="69" cy="50" r="2.2" fill="#ffffff"/>')
        s.append('</g>')
        self.add("\n".join(s))
        self.add(f'<text x="{x+69}" y="{y+95}" text-anchor="middle" class="t-lbl" font-size="13">{esc_xml(label)}</text>')
        if sub:
            self.add(f'<text x="{x+69}" y="{y+111}" text-anchor="middle" class="t-mono" font-size="10.5" fill="#92400e">{esc_xml(sub)}</text>')
        if badge:
            self.pill(x + 28, y - 16, badge[0], badge[1], badge[2])

    def hex_shard(self, cx, cy, r, label, kind="amber", cracked=False):
        fills = {
            "amber": ("url(#amberShard)", "#92400e", "#ffffff"),
            "blue": ("url(#blueShard)", "#1e40af", "#ffffff"),
            "violet": ("url(#violetShard)", "#4c1d95", "#ffffff"),
            "red": ("url(#redShard)", "#991b1b", "#ffffff"),
            "green": ("#22c55e", "#166534", "#ffffff"),
        }
        fill, st, txt = fills[kind]
        pts = " ".join(f"{cx + r*math.cos(math.radians(60*i-30)):.1f},{cy + r*math.sin(math.radians(60*i-30)):.1f}" for i in range(6))
        inner = " ".join(f"{cx + r*0.72*math.cos(math.radians(60*i-30)):.1f},{cy + r*0.72*math.sin(math.radians(60*i-30)):.1f}" for i in range(6))
        self.add(f'<g filter="url(#softGlow)"><polygon points="{pts}" fill="{fill}" stroke="{st}" stroke-width="1.6"/>'
                 f'<polygon points="{inner}" fill="none" stroke="#ffffff" stroke-opacity="0.45" stroke-width="1"/></g>')
        if cracked:
            self.add(f'<polyline points="{cx-r*0.35:.1f},{cy-r*0.55:.1f} {cx+r*0.1:.1f},{cy-r*0.05:.1f} {cx-r*0.15:.1f},{cy+r*0.55:.1f}" fill="none" stroke="#fef2f2" stroke-width="2.4" stroke-linecap="round"/>')
            self.add(f'<circle cx="{cx}" cy="{cy}" r="{r+7}" fill="none" stroke="#dc2626" stroke-width="2" stroke-dasharray="4,3"/>')
        self.add(f'<text x="{cx}" y="{cy+4}" text-anchor="middle" class="t-mono" font-size="10.5" font-weight="700" fill="{txt}">{esc_xml(label)}</text>')

    def vault_safe(self, x, y, label, sub="", accent="#7d4cdb"):
        s = [f'<g transform="translate({x},{y})" filter="url(#cardShadow)">']
        s.append(f'<rect x="0" y="0" width="96" height="88" rx="14" fill="#2e1065" stroke="{accent}" stroke-width="2"/>')
        s.append(f'<rect x="9" y="9" width="78" height="70" rx="9" fill="#4c1d95" stroke="#a78bfa" stroke-width="1.2"/>')
        # Steel hinges
        s.append('<rect x="-3" y="18" width="6" height="14" rx="2" fill="#94a3b8"/>')
        s.append('<rect x="-3" y="56" width="6" height="14" rx="2" fill="#94a3b8"/>')
        # Vault combination dial + golden keyhole
        s.append('<circle cx="48" cy="44" r="22" fill="#1e1b4b" stroke="#c4b5fd" stroke-width="2"/>')
        for a in range(0, 360, 45):
            rx = 48 + 15 * math.cos(math.radians(a))
            ry = 44 + 15 * math.sin(math.radians(a))
            s.append(f'<line x1="48" y1="44" x2="{rx:.1f}" y2="{ry:.1f}" stroke="#a78bfa" stroke-width="1.5"/>')
        s.append('<circle cx="48" cy="44" r="8" fill="url(#amberShard)" stroke="#fef3c7" stroke-width="1.2"/>')
        s.append('</g>')
        self.add("\n".join(s))
        self.add(f'<text x="{x+48}" y="{y+106}" text-anchor="middle" class="t-lbl" font-size="13">{esc_xml(label)}</text>')
        if sub:
            self.add(f'<text x="{x+48}" y="{y+122}" text-anchor="middle" class="t-mono" font-size="10" fill="#6e6e73">{esc_xml(sub)}</text>')

    def finder_folder(self, x, y, label, sub="", accent="#0071e3"):
        s = [f'<g transform="translate({x},{y})" filter="url(#cardShadow)">']
        s.append(f'<path d="M 4 14 Q 4 4 14 4 H 42 L 54 16 H 102 Q 112 16 112 26 V 76 Q 112 86 102 86 H 14 Q 4 86 4 76 Z" fill="{accent}" fill-opacity="0.16" stroke="{accent}" stroke-width="1.8"/>')
        s.append(f'<rect x="6" y="26" width="104" height="58" rx="8" fill="#ffffff" stroke="{accent}" stroke-opacity="0.45" stroke-width="1.2"/>')
        s.append(f'<rect x="18" y="38" width="44" height="6" rx="3" fill="{accent}" fill-opacity="0.35"/>')
        s.append(f'<rect x="18" y="50" width="76" height="5" rx="2.5" fill="#cbd5e1"/>')
        s.append(f'<rect x="18" y="61" width="60" height="5" rx="2.5" fill="#cbd5e1"/>')
        s.append('</g>')
        self.add("\n".join(s))
        self.add(f'<text x="{x+58}" y="{y+104}" text-anchor="middle" class="t-lbl" font-size="13">{esc_xml(label)}</text>')
        if sub:
            self.add(f'<text x="{x+58}" y="{y+120}" text-anchor="middle" class="t-mono" font-size="10.5" fill="#6e6e73">{esc_xml(sub)}</text>')

    def card(self, x, y, w, h, title, lines, accent="#0071e3", bg="#ffffff"):
        self.add(f'<g filter="url(#cardShadow)">'
                 f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="12" fill="{bg}" stroke="#e5e7eb" stroke-width="1.2"/>'
                 f'<rect x="{x}" y="{y}" width="{w}" height="4" rx="2" fill="{accent}"/></g>')
        self.add(f'<text x="{x+14}" y="{y+25}" class="t-lbl" font-size="12.5" fill="{accent}">{esc_xml(title)}</text>')
        for i, ln in enumerate(lines):
            self.add(f'<text x="{x+14}" y="{y+45 + i*17}" class="t-mono" font-size="10.0" fill="#374151">{esc_xml(ln)}</text>')

    def arrow(self, d_path, color="#0071e3", marker="arrBlue", sw=2.2, dashed=False,
              both=False, label=None, lx=0, ly=0):
        dash = ' stroke-dasharray="6,4"' if dashed else ''
        mstart = f' marker-start="url(#{marker})"' if both else ''
        self.add(f'<path d="{d_path}" fill="none" stroke="{color}" stroke-width="{sw}"{dash}{mstart} marker-end="url(#{marker})" stroke-linecap="round"/>')
        if label:
            pw = max(len(label) * 6.3 + 14, 48)
            self.add(f'<rect x="{lx - pw/2:.1f}" y="{ly - 13:.1f}" width="{pw:.1f}" height="20" rx="10" fill="#ffffff" stroke="{color}" stroke-opacity="0.35" stroke-width="1"/>')
            self.add(f'<text x="{lx:.1f}" y="{ly+1:.1f}" text-anchor="middle" class="t-mono" font-size="10" fill="{color}">{esc_xml(label)}</text>')

    def save(self, path: Path):
        out = f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {self.w} {self.h}" width="{self.w}" height="{self.h}">\n{SVG_DEFS}\n' + "\n".join(self.parts) + "\n</svg>\n"
        path.write_text(out, encoding="utf-8")


# =============================================================================
# BUILD ALL 8 EXCALIDRAW + VECTOR SVG DIAGRAMS
# =============================================================================

def build_01_system_architecture():
    title = "1. S3-Hive Bio-Distributed Organism: Physical Hardware Mesh"
    sub = "Stateless S3 REST + iroh QUIC v2 P2P + Device-Aware RS(k,m) across Real Personal Devices & Cloud Witness"

    # --- Excalidraw ---
    ex = ExcalidrawDoc("01-system-architecture", 1280, 740)
    ex.title_banner(title, sub)
    ex.rect(36, 118, 250, 580, stroke="#0071e3", bg="#f0f7ff", sw=1.5, ss="dashed")
    ex.text(52, 130, "CLIENTS & INTERFACES", size=12, color="#0071e3", font=2)
    ex.macbook(72, 170, "Rust GPUI Desktop", "Everyday · Standard · Pro", accent="#0071e3", badge=("60fps Metal", "#0071e3", "#dbeafe"))
    ex.iphone(128, 355, "iPhone / PWA", "ClientOnly · 0 shards")
    ex.rect(58, 535, 206, 130, stroke="#374151", bg="#ffffff", sw=1.8)
    ex.text(72, 548, "S3 Ecosystem Tools", size=14, color="#1d1d1f", font=2)
    ex.text(72, 574, "• aws s3 (SigV4 Auth)\n• restic encrypted backup\n• rclone mount / sync\n• curl / HTTP Range 206", size=11, color="#475569", font=3)

    ex.rect(340, 155, 236, 510, stroke="#b45309", bg="#fffbeb", sw=2)
    ex.text(358, 170, "S3-HIVE LOCAL ORGANISM", size=13, color="#b45309", font=2)
    for i, (nm, desc, col) in enumerate([
        ("S3 REST XML + SigV4", "Put/Get/Range/Multipart", "#0071e3"),
        ("AEAD + 3 Privacy Lanes", "AES-256-GCM · Argon2id", "#7d4cdb"),
        ("Striped RS(6,4) Engine", "4 MiB stripes · GF(2^8)", "#b45309"),
        ("ACID redb + HLC CRDT", "catalog.redb · L1 Cache", "#15803d"),
        ("AI Cortex + Immune", "UCB1 Bandit · Quarantine", "#dc2626"),
        ("iroh QUIC v2 + LPD", "SH\\x02\\x00 postcard MAC", "#0284c7"),
    ]):
        ry = 204 + i * 74
        ex.rect(356, ry, 204, 60, stroke=col, bg="#ffffff", sw=1.6)
        ex.text(368, ry + 10, nm, size=13, color=col, font=2)
        ex.text(368, ry + 32, desc, size=11, color="#6e6e73", font=3)

    ex.rect(632, 118, 614, 580, stroke="#15803d", bg="#f0fdf4", sw=1.5, ss="dashed")
    ex.text(650, 130, "HETEROGENEOUS STORAGE COLONY (MULTI-ZONE)", size=12, color="#15803d", font=2)
    ex.mac_studio(680, 175, "Mac Studio (Zone A)", "100% weight · AC Power", badge=("Prime", "#15803d", "#dcfce7"))
    ex.nas_tower(980, 165, "Home Linux NAS (Zone B)", "96% weight · 4x NVMe", badge=("24/7", "#15803d", "#dcfce7"))
    ex.macbook(672, 370, "MacBook Pro M4 (Zone C)", "92% weight · 0.2 yrs", accent="#15803d", badge=("Youth Target", "#0071e3", "#dbeafe"))
    ex.cloud_witness(975, 395, "Cloud Witness (Offsite)", "B2 / R2 / S3 · .shard only", badge=("24/7 Quorum", "#b45309", "#fef3c7"))
    for i, lbl in enumerate(["D0", "D1", "D2", "D3", "D4", "D5", "P0", "P1", "P2", "P3"]):
        is_p = lbl.startswith("P")
        ex.hex_shard(690 + i * 54, 625, 22, lbl,
                     stroke="#1d4ed8" if is_p else "#b45309",
                     bg="#dbeafe" if is_p else "#fef3c7")
    ex.text(668, 660, "Content-addressed BLAKE3 shards · Any 6 of 10 reconstruct 100% of bytes", size=12, color="#475569", font=3)

    ex.arrow([(232, 230), (340, 235)], stroke="#0071e3", label="HTTP / GPUI")
    ex.arrow([(196, 405), (340, 350)], stroke="#0071e3", label="LAN PWA")
    ex.arrow([(264, 595), (340, 560)], stroke="#374151", label="SigV4 XML")
    ex.arrow([(576, 260), (676, 225)], stroke="#15803d", label="LAN /_peer")
    ex.arrow([(576, 360), (976, 230)], stroke="#15803d", label="iroh QUIC")
    ex.arrow([(576, 440), (670, 440)], stroke="#0284c7", label="QUIC v2")
    ex.arrow([(576, 520), (972, 455)], stroke="#b45309", ss="dashed", label="SigV4 Parity")
    ex.save(DIAG_DIR / "01-system-architecture.excalidraw")

    # --- Publication SVG ---
    svg = RichSvg(1240, 700, title, sub)
    svg.zone_box(24, 98, 250, 578, "Clients & Interfaces", "#0071e3", "#f4f9ff")
    svg.macbook(74, 148, "Rust GPUI Desktop", "Everyday · Standard · Pro", accent="#0071e3", badge=("60fps Metal", "#0071e3", "#dbeafe"))
    svg.iphone(122, 330, "iPhone / Android PWA", "ClientOnly · 0 shards", badge=("0 Shards", "#0284c7", "#e0f2fe"))
    svg.card(42, 496, 214, 158, "Drop-In S3 Clients", [
        "• AWS CLI v2 (SigV4)",
        "• Restic snapshots",
        "• Rclone mount/sync",
        "• HTTP Range 206 seek",
        "• Presigned URLs",
    ], accent="#1d1d1f")

    svg.zone_box(316, 98, 256, 578, "Local S3-Hive Engine", "#b45309", "#fffdf5", dashed=False)
    layers = [
        ("S3 REST XML & SigV4 Auth", "Buckets, Multipart, Range 206", "#0071e3"),
        ("AEAD + 3 Privacy Lanes", "AES-256-GCM · Argon2id · Sealed", "#7d4cdb"),
        ("4 MiB Striped RS(6,4)", "GF(2⁸) Reed-Solomon · BLAKE3", "#b45309"),
        ("ACID redb + L1 Hot Cache", "catalog.redb · HLC CRDT merge", "#15803d"),
        ("AI Cortex + Immune", "UCB1 Bandit · Byzantine Cage", "#dc2626"),
        ("iroh QUIC v2 & Folder Sync", "SH\\x02\\x00 postcard · 3-way sync", "#0284c7"),
    ]
    for i, (lt, ls, col) in enumerate(layers):
        svg.card(334, 138 + i * 87, 220, 74, lt, [ls], accent=col)

    svg.zone_box(616, 98, 600, 578, "Decentralized Storage Colony (Real Multi-Zone Hardware)", "#15803d", "#f4fdf7")
    svg.mac_studio(676, 154, "Mac Studio · Zone A", "weight 1.00 · AC · 1.8ms", badge=("Prime", "#15803d", "#dcfce7"))
    svg.nas_tower(978, 146, "4-Bay Linux NAS · Zone B", "weight 0.96 · 4×NVMe", badge=("24/7 LAN", "#15803d", "#dcfce7"))
    svg.macbook(666, 344, "MacBook Pro M4 · Zone C", "weight 0.92 · 0.2 yrs", accent="#15803d", badge=("Youth Target", "#0071e3", "#dbeafe"))
    svg.cloud_witness(968, 368, "S3 Cloud Witness · Offsite", "B2 / R2 / S3 · .shard only", badge=("Zero-Knowledge", "#b45309", "#fef3c7"))

    for i, lbl in enumerate(["D0", "D1", "D2", "D3", "D4", "D5", "P0", "P1", "P2", "P3"]):
        svg.hex_shard(668 + i * 55, 594, 21, lbl, kind="blue" if lbl.startswith("P") else "amber")
    svg.add('<text x="916" y="644" text-anchor="middle" class="t-mono" font-size="10.2" fill="#475569">RS(6,4) over GF(2⁸): 6 Data + 4 Parity shards · survives ANY 4 simultaneous failures</text>')

    svg.arrow("M 232 204 C 276 204, 280 182, 330 182", "#0071e3", "arrBlue", label="GPUI / Web", lx=284, ly=172)
    svg.arrow("M 182 378 C 254 378, 276 266, 330 266", "#0071e3", "arrBlue", label="PWA + Pass", lx=272, ly=326)
    svg.arrow("M 258 574 C 292 574, 294 210, 330 210", "#475569", "arrSlate", label="SigV4", lx=294, ly=478)
    svg.arrow("M 556 186 C 612 186, 622 194, 670 194", "#15803d", "arrGreen", label="LAN /_peer", lx=612, ly=174)
    svg.arrow("M 556 352 C 745 344, 855 248, 972 214", "#15803d", "arrGreen", label="iroh QUIC v2", lx=876, ly=294)
    svg.arrow("M 556 440 C 606 440, 616 408, 660 408", "#0284c7", "arrBlue", label="X-Hive-Auth", lx=610, ly=450)
    svg.arrow("M 556 534 C 720 554, 882 512, 964 426", "#b45309", "arrAmber", dashed=True, label="AWS SigV4 Parity", lx=808, ly=532)
    svg.save(DIAG_DIR / "01-system-architecture.svg")


def build_02_striped_reed_solomon():
    title = "2. Fixed 4 MiB Striped Reed-Solomon RS(6,4) & O(1) Video Range Seeking"
    sub = "Independent AEAD-encrypted stripes enable instant HTTP 206 video seeking without buffering full multi-GB objects"

    ex = ExcalidrawDoc("02-striped-reed-solomon", 1280, 720)
    ex.title_banner(title, sub)
    ex.rect(40, 140, 210, 440, stroke="#0071e3", bg="#f0f7ff", sw=2)
    ex.text(58, 154, "4K Video Object (16 MiB)", size=14, color="#0071e3", font=2)
    for i in range(4):
        sy = 192 + i * 90
        act = (i == 2)
        ex.rect(56, sy, 178, 74, stroke="#b45309" if act else "#94a3b8", bg="#fef3c7" if act else "#ffffff", sw=2 if act else 1.5)
        ex.text(68, sy + 12, f"Stripe #{i} (4 MiB)", size=13, color="#b45309" if act else "#1d1d1f", font=2)
        ex.text(68, sy + 36, f"bytes {i*4}..{(i+1)*4} MiB", size=11, color="#6e6e73", font=3)
    ex.rect(310, 240, 240, 170, stroke="#7d4cdb", bg="#f5f3ff", sw=2)
    ex.text(326, 258, "AES-256-GCM AEAD", size=14, color="#7d4cdb", font=2)
    ex.text(326, 286, "Random 96-bit Nonce\nAAD = {bucket}/{key}/\n  {version_id}#s=2", size=11, color="#4c1d95", font=3)
    ex.rect(310, 450, 240, 120, stroke="#b45309", bg="#fffbeb", sw=2)
    ex.text(326, 466, "GF(2^8) Vandermonde", size=14, color="#b45309", font=2)
    ex.text(326, 494, "6 Data + 4 Parity Shards\nBLAKE3-256 Content Hash\nSurvives any 4 losses", size=11, color="#92400e", font=3)
    for i in range(6):
        ex.hex_shard(660 + (i % 3) * 76, 210 + (i // 3) * 86, 28, f"D{i}", stroke="#b45309", bg="#fef3c7")
    for i in range(4):
        ex.hex_shard(685 + (i % 2) * 90, 430 + (i // 2) * 86, 28, f"P{i}", stroke="#1d4ed8", bg="#dbeafe")
    ex.mac_studio(980, 145, "Zone A · Mac Studio", "holds D0, D3")
    ex.nas_tower(985, 315, "Zone B · Home NAS", "holds D1, D4, P0")
    ex.cloud_witness(975, 515, "Offsite Cloud Witness", "holds P2, P3 only")
    ex.arrow([(234, 405), (310, 325)], stroke="#7d4cdb", label="Stripe #2 only")
    ex.arrow([(430, 410), (430, 450)], stroke="#b45309", label="Ciphertext")
    ex.arrow([(550, 490), (620, 310)], stroke="#b45309", label="RS(6,4)")
    ex.arrow([(845, 245), (975, 200)], stroke="#15803d", label="HRW Zone A")
    ex.arrow([(845, 340), (980, 365)], stroke="#15803d", label="HRW Zone B")
    ex.arrow([(810, 515), (970, 550)], stroke="#b45309", ss="dashed", label="SigV4 Offsite")
    ex.save(DIAG_DIR / "02-striped-reed-solomon.excalidraw")

    svg = RichSvg(1240, 680, title, sub)
    svg.zone_box(24, 96, 244, 488, "1. Input Object (16 MiB)", "#0071e3", "#f4f9ff")
    for i in range(4):
        sy = 138 + i * 106
        act = (i == 2)
        bg = "#fffbeb" if act else "#ffffff"
        ac = "#b45309" if act else "#94a3b8"
        svg.card(40, sy, 212, 90, f"Stripe #{i} · 4 MiB" + ("  ◀ SEEK HIT" if act else ""), [
            f"Offset: {i*4} MiB → {(i+1)*4} MiB",
            "Independent nonce + RS(6,4)",
            "Skipped on seek" if not act else "Fetched on Range 9..11 MiB",
        ], accent=ac, bg=bg)

    svg.zone_box(306, 96, 268, 488, "2. Encrypt Before Sharding", "#7d4cdb", "#faf5ff")
    svg.vault_safe(392, 148, "AES-256-GCM AEAD", "Per-stripe 96-bit CSPRNG nonce")
    svg.card(324, 292, 232, 118, "Authenticated AAD Binding", [
        "{bucket}/{key}/{version_id}",
        "  #s={stripe_index}",
        "Prevents stripe swapping,",
        "replay & cross-key splicing",
    ], accent="#7d4cdb")
    svg.card(324, 434, 232, 130, "Vandermonde Matrix GF(2⁸)", [
        "Irreducible poly: x⁸+x⁴+x³+x²+1",
        "k = 6 data · m = 4 parity",
        "Pad to k-multiple, compute",
        "BLAKE3-256 hash per shard",
    ], accent="#b45309")

    svg.zone_box(612, 96, 260, 488, "3. 10 Content-Addressed Shards", "#b45309", "#fffdf5")
    svg.add('<text x="742" y="146" text-anchor="middle" class="t-pill" font-size="11" fill="#b45309">6 DATA SHARDS (D0 to D5)</text>')
    for i in range(6):
        svg.hex_shard(668 + (i % 3) * 74, 198 + (i // 3) * 76, 25, f"D{i}", kind="amber")
    svg.add('<text x="742" y="366" text-anchor="middle" class="t-pill" font-size="11" fill="#1d4ed8">4 PARITY SHARDS (P0 to P3)</text>')
    for i in range(4):
        svg.hex_shard(696 + (i % 2) * 92, 418 + (i // 2) * 76, 25, f"P{i}", kind="blue")
    svg.add('<text x="742" y="556" text-anchor="middle" class="t-mono" font-size="10.5" fill="#475569">Any 6 shards → exact 4 MiB stripe</text>')

    svg.zone_box(910, 96, 306, 488, "4. Zone-Diverse Placement", "#15803d", "#f4fdf7")
    svg.mac_studio(992, 136, "Mac Studio · Zone A", "D0, D3 · 1.8ms RTT", badge=("Zone A", "#15803d", "#dcfce7"))
    svg.nas_tower(1002, 286, "4-Bay NAS · Zone B", "D1, D4, P0 · 2.2ms", badge=("Zone B", "#15803d", "#dcfce7"))
    svg.cloud_witness(990, 456, "Cloud Witness · Offsite", "P2, P3 · SigV4 opaque", badge=("Zone Offsite", "#b45309", "#fef3c7"))

    # Bottom O(1) seek callout bar
    svg.add('<rect x="24" y="602" width="1192" height="58" rx="12" fill="#f0f7ff" stroke="#93c5fd" stroke-width="1.2"/>')
    svg.add('<text x="44" y="627" class="t-lbl" font-size="13" fill="#0071e3">O(1) Video Scrubbing Math:</text>')
    svg.add('<text x="234" y="627" class="t-mono" font-size="12" fill="#1e3a8a">GET /media/4k.mp4  Range: bytes=9437184-11534335  ⇒  first = ⌊start / 4 MiB⌋ = 2, last = 2  (reads ONLY Stripe #2!)</text>')
    svg.add('<text x="44" y="648" class="t-sub" font-size="11.5">Zero full-object buffering · 75% bandwidth saved on 16 MiB file (99.6% saved on a 1 GiB movie) · exact HTTP 206 Partial Content slice.</text>')

    svg.arrow("M 254 395 C 282 395, 290 218, 388 218", "#7d4cdb", "arrViolet", label="4 MiB", lx=294, ly=302)
    svg.arrow("M 440 412 L 440 432", "#b45309", "arrAmber")
    svg.arrow("M 558 498 C 588 498, 594 316, 636 316", "#b45309", "arrAmber", label="RS(6,4)", lx=596, ly=416)
    svg.arrow("M 848 228 C 908 228, 922 192, 986 192", "#15803d", "arrGreen")
    svg.arrow("M 848 308 C 908 308, 926 346, 996 346", "#15803d", "arrGreen")
    svg.arrow("M 822 496 C 892 496, 920 500, 986 500", "#b45309", "arrAmber", dashed=True, label="SigV4", lx=904, ly=486)
    svg.save(DIAG_DIR / "02-striped-reed-solomon.svg")


def build_03_three_privacy_lanes():
    title = "3. Three Strict Privacy Lanes: Common vs Private Vault vs Local Only"
    sub = "Per-file scope isolation enforced cryptographically (distinct keys) and at the ViewerContext API boundary"

    ex = ExcalidrawDoc("03-three-privacy-lanes", 1280, 720)
    ex.title_banner(title, sub)
    # Lane 1
    ex.rect(36, 118, 384, 570, stroke="#15803d", bg="#f0fdf4", sw=2)
    ex.text(56, 134, "LANE 1: COMMON (SHARED DRIVE)", size=14, color="#15803d", font=2)
    ex.macbook(64, 180, "Family MacBook", "Group Key Epoch #N", accent="#15803d")
    ex.iphone(296, 188, "Guest Pass", "?pass=pol-...")
    ex.arrow([(220, 232), (294, 232)], stroke="#15803d", start_head="arrow", label="Shared")
    ex.nas_tower(166, 370, "All Swarm Peers", "Replicate & Decrypt")
    ex.text(56, 540, "• Key: Group Epoch Key (rotates on revoke)\n• Visible to: Group Members + Guests\n• Durability: Full RS(k,m) + Cloud Witness", size=12, color="#166534", font=3)

    # Lane 2
    ex.rect(448, 118, 384, 570, stroke="#7d4cdb", bg="#faf5ff", sw=2)
    ex.text(468, 134, "LANE 2: PRIVATE VAULT (ONLY ME)", size=14, color="#7d4cdb", font=2)
    ex.vault_safe(586, 175, "Zero-Knowledge Vault", "16-word Argon2id key")
    for i in range(4):
        ex.hex_shard(506 + i * 86, 370, 24, f"ENC{i}", stroke="#6d28d9", bg="#ede9fe")
    ex.nas_tower(578, 435, "Peers Hold Blind Shards", "0 filenames · 0 plaintext")
    ex.text(468, 595, "• Key: Personal 128-bit Vault Phrase\n• Visible to: ONLY You (Peers & Guests = 0)\n• Durability: Full RS(k,m) across Hive", size=12, color="#4c1d95", font=3)

    # Lane 3
    ex.rect(860, 118, 384, 570, stroke="#0284c7", bg="#f0f9ff", sw=2)
    ex.text(880, 134, "LANE 3: LOCAL ONLY (THIS DEVICE)", size=14, color="#0284c7", font=2)
    ex.macbook(972, 200, "This MacBook Only", "Local Disk · Zero Network", accent="#0284c7", badge=("Air-Gapped", "#0284c7", "#e0f2fe"))
    ex.rect(900, 395, 304, 110, stroke="#dc2626", bg="#fef2f2", sw=1.5, ss="dashed")
    ex.text(920, 415, "NEVER REPLICATED TO PEERS", size=13, color="#dc2626", font=2)
    ex.text(920, 445, "0 shards sent over LAN / iroh / S3\nHidden from Pollinators & Peers", size=11, color="#991b1b", font=3)
    ex.text(880, 540, "• Key: Host-bound local key\n• Visible to: Local unlocked device only\n• Use case: Scratch files, drafts, secrets", size=12, color="#075985", font=3)
    ex.save(DIAG_DIR / "03-three-privacy-lanes.excalidraw")

    svg = RichSvg(1240, 690, title, sub)
    # Lane 1
    svg.zone_box(24, 98, 380, 570, "Lane 1 · Common (Shared Drive)", "#15803d", "#f3fdf6", dashed=False)
    svg.macbook(48, 152, "Colony Member", "Full Read / Write", accent="#15803d")
    svg.iphone(296, 156, "Pollinator Guest", "?pass=pol-xxxx", badge=("Revocable", "#0284c7", "#e0f2fe"))
    svg.arrow("M 206 206 L 288 206", "#15803d", "arrGreen", both=True, label="Common", lx=247, ly=192)
    svg.nas_tower(154, 344, "Swarm Peers + Witness", "Encrypted RS(6,4) shards")
    svg.arrow("M 124 294 C 124 330, 140 356, 150 368", "#15803d", "arrGreen")
    svg.card(42, 510, 344, 140, "Security & Access Rules", [
        "Key: Swarm Group Epoch Key (AES-256-GCM)",
        "Readers: Group Members + Active Guests",
        "Revoke: Rotates key_epoch forward",
        "Durability: 11+ Nines across all zones",
    ], accent="#15803d")

    # Lane 2
    svg.zone_box(430, 98, 380, 570, "Lane 2 · Private Vault (Zero-Knowledge)", "#7d4cdb", "#fbf7ff", dashed=False)
    svg.vault_safe(572, 148, "Personal 128-bit Vault", "16 words → Argon2id 16 MiB")
    for i in range(4):
        svg.hex_shard(492 + i * 85, 336, 22, f"ZK{i}", kind="violet")
    svg.arrow("M 620 272 L 540 312", "#7d4cdb", "arrViolet")
    svg.arrow("M 620 272 L 700 312", "#7d4cdb", "arrViolet")
    svg.nas_tower(560, 384, "Peers Host Blind Shards", "Cannot decrypt keys or names")
    svg.card(448, 536, 344, 114, "Zero-Knowledge Guarantee", [
        "Encrypted BEFORE RS sharding on device",
        "Peers store opaque ciphertext only",
        "Guests & Peers see ZERO Private files",
    ], accent="#7d4cdb")

    # Lane 3
    svg.zone_box(836, 98, 380, 570, "Lane 3 · Local Only (This Device)", "#0284c7", "#f2faff", dashed=False)
    svg.macbook(950, 160, "This Computer Only", "0 network egress · Local SSD", accent="#0284c7", badge=("Local Only", "#0284c7", "#e0f2fe"))
    svg.add('<rect x="868" y="346" width="316" height="128" rx="12" fill="#fef2f2" stroke="#fca5a5" stroke-width="1.5" stroke-dasharray="6,4"/>')
    svg.add('<text x="1026" y="382" text-anchor="middle" class="t-lbl" font-size="13.5" fill="#dc2626">STRICT NETWORK BOUNDARY</text>')
    svg.add('<text x="1026" y="408" text-anchor="middle" class="t-mono" font-size="11" fill="#7f1d1d">0 shards replicated to LAN or iroh</text>')
    svg.add('<text x="1026" y="428" text-anchor="middle" class="t-mono" font-size="11" fill="#7f1d1d">0 shards sent to Cloud Witness</text>')
    svg.add('<text x="1026" y="448" text-anchor="middle" class="t-mono" font-size="11" fill="#7f1d1d">Excluded from Guest &amp; Peer search</text>')
    svg.card(854, 510, 344, 140, "Ideal Use Cases", [
        "Key: Host-bound machine_key.bin (0600)",
        "Readers: Unlocked local user only",
        "Zero bandwidth or peer disk footprint",
        "Ideal for drafts, temp keys, caches",
    ], accent="#0284c7")
    svg.save(DIAG_DIR / "03-three-privacy-lanes.svg")


def build_04_crypto_key_hierarchy():
    title = "4. S3-Hive Cryptographic Key Hierarchy & Sealed Keystore (v2)"
    sub = "128-bit 16-word Mnemonics · Argon2id KDF · Forward-Secret Epoch Rotation · 0600 Sealed Disk Secrets · BLAKE3 Mesh MAC"

    ex = ExcalidrawDoc("04-crypto-key-hierarchy", 1280, 700)
    ex.title_banner(title, sub)
    ex.vault_safe(66, 150, "16-Word Recovery Phrase", "128 bits entropy (256^16)")
    ex.rect(280, 140, 260, 115, stroke="#7d4cdb", bg="#f5f3ff", sw=2)
    ex.text(296, 154, "Argon2id Hardened KDF", size=14, color="#7d4cdb", font=2)
    ex.text(296, 182, "m = 16 MiB · t = 2 · p = 1\nDomain salts:\n  s3-hive-vault-v2:\n  s3-hive-group-v2:", size=11, color="#4c1d95", font=3)
    ex.rect(620, 130, 270, 135, stroke="#0071e3", bg="#f0f7ff", sw=2)
    ex.text(636, 146, "Per-Stripe AES-256-GCM", size=14, color="#0071e3", font=2)
    ex.text(636, 174, "96-bit CSPRNG Nonce\n128-bit GCM Auth Tag\nAAD binds bucket + key +\n  stripe_idx + key_epoch", size=11, color="#1e3a8a", font=3)
    ex.hex_shard(1055, 196, 40, "SHARD", stroke="#b45309", bg="#fef3c7")

    ex.macbook(56, 410, "Host Machine Key", "machine_key.bin (0600)", accent="#15803d")
    ex.rect(300, 420, 280, 130, stroke="#15803d", bg="#f0fdf4", sw=2)
    ex.text(318, 434, "Sealed On-Disk Envelope", size=14, color="#15803d", font=2)
    ex.text(318, 462, "Prefix: S3HIVE-SEALED-V2:\nSeals vault.json & witnesses.json\nProtects B2/R2 secrets at rest", size=11, color="#166534", font=3)
    ex.rect(660, 420, 270, 130, stroke="#b45309", bg="#fffbeb", sw=2)
    ex.text(678, 434, "Mutual Peer & S3 Auth", size=14, color="#b45309", font=2)
    ex.text(678, 462, "• X-Hive-Auth: v1:ts:BLAKE3-MAC\n  (±120s replay window)\n• AWS4-HMAC-SHA256 SigV4\n  (Headers + Presigned URLs)", size=11, color="#92400e", font=3)
    ex.cloud_witness(1005, 425, "Verified Peers & S3", "Zero plaintext exposure")

    ex.arrow([(176, 198), (278, 198)], stroke="#7d4cdb", label="Entropy")
    ex.arrow([(542, 198), (618, 198)], stroke="#0071e3", label="256-bit Key")
    ex.arrow([(892, 198), (1012, 198)], stroke="#b45309", label="RS(k,m)")
    ex.arrow([(212, 470), (298, 470)], stroke="#15803d", label="AES-GCM")
    ex.arrow([(582, 480), (658, 480)], stroke="#b45309", label="Unseal")
    ex.arrow([(932, 480), (1000, 480)], stroke="#b45309", label="SigV4 / MAC")
    ex.save(DIAG_DIR / "04-crypto-key-hierarchy.excalidraw")

    svg = RichSvg(1240, 680, title, sub)
    svg.zone_box(24, 98, 1192, 266, "Data-Plane Encryption & Forward Key Rotation", "#7d4cdb", "#fbf7ff")
    svg.vault_safe(58, 152, "16-Word Mnemonic", "128-bit entropy")
    svg.card(218, 146, 250, 144, "Argon2id Hardened KDF", [
        "Memory: 16 MiB (GPU-hard)",
        "Iterations: t = 2, p = 1",
        "Salt: s3-hive-vault-v2:",
        "Salt: s3-hive-group-v2:",
        "Output: 256-bit AEAD key",
    ], accent="#7d4cdb")
    svg.card(528, 146, 280, 144, "Epoch Chain & AEAD Seal", [
        "Revoke ⇒ new 32B OsRng epoch key",
        "Nonce: 96-bit OS CSPRNG",
        "AAD: {bucket}/{key}/{ver}#s={i}",
        "Auth Tag: 128-bit GHASH",
        "Tampering rejected in O(1)",
    ], accent="#0071e3")
    svg.card(866, 146, 324, 144, "Opaque RS(6,4) Shard Output", [
        "Ciphertext split AFTER encryption",
        "Each shard addressed by BLAKE3-256",
        "Stored as shards/{hh}/{hash}.shard",
        "Even 3 compromised nodes learn 0 bits",
    ], accent="#b45309")
    svg.hex_shard(1148, 248, 22, "SHD", kind="amber")
    svg.arrow("M 158 206 L 214 206", "#7d4cdb", "arrViolet")
    svg.arrow("M 472 216 L 524 216", "#0071e3", "arrBlue")
    svg.arrow("M 812 216 L 862 216", "#b45309", "arrAmber")

    svg.zone_box(24, 386, 1192, 272, "Control-Plane Sealing, Host Identity & Wire Authentication", "#15803d", "#f4fdf7")
    svg.macbook(48, 444, "Host OS Keystore", "machine_key.bin (0600)", accent="#15803d")
    svg.card(244, 440, 278, 168, "S3HIVE-SEALED-V2 Envelope", [
        "Wraps vault.json & witnesses.json",
        "Random 96-bit nonce per save",
        "AES-256-GCM keyed by machine_key",
        "Prevents plaintext AWS/B2 secret",
        "leaks from backups or disk dumps",
    ], accent="#15803d")
    svg.card(566, 440, 294, 168, "Mutual Mesh & AWS SigV4", [
        "HTTP Mesh: X-Hive-Auth: v1:ts:mac",
        "  covers METHOD|PATH|TS|BLAKE3(body)",
        "  strict ±120s anti-replay window",
        "iroh QUIC: Mutual Ed25519 TLS + MAC",
        "S3 Clients: AWS4-HMAC-SHA256",
    ], accent="#b45309")
    svg.cloud_witness(932, 464, "Cloud Witness & Peers", "Verified · Zero-Knowledge", badge=("SigV4 Auth", "#b45309", "#fef3c7"))
    svg.arrow("M 206 502 L 240 502", "#15803d", "arrGreen")
    svg.arrow("M 526 516 L 562 516", "#b45309", "arrAmber")
    svg.arrow("M 864 516 L 928 516", "#b45309", "arrAmber")
    svg.save(DIAG_DIR / "04-crypto-key-hierarchy.svg")


def build_05_hedged_reads_and_cortex():
    title = "5. Pheromone Routing, Hedged Quorum Reads & UCB1 AI Cortex"
    sub = "Fan out to k+h fastest devices, reconstruct on the k-th verified shard, cancel stragglers, and evolve genome DNA online"

    ex = ExcalidrawDoc("05-hedged-reads-and-cortex", 1280, 720)
    ex.title_banner(title, sub)
    ex.macbook(48, 220, "Read Requestor", "GET /media/clip.mp4", accent="#0071e3")
    ex.rect(260, 170, 240, 220, stroke="#0071e3", bg="#f0f7ff", sw=2)
    ex.text(276, 186, "Hedged Quorum Engine", size=14, color="#0071e3", font=2)
    ex.text(276, 214, "Need k = 6 shards\nHedge fanout h = +2\nLaunch 8 parallel gets\nRanked by EWMA RTT\nCancel slow peers @ 6th!", size=11.5, color="#1e3a8a", font=3)
    ex.mac_studio(620, 125, "Mac Studio · 1.8 ms", "Pheromone 0.99 ✓", badge=("ARRIVED #1", "#15803d", "#dcfce7"))
    ex.nas_tower(624, 275, "Linux NAS · 2.3 ms", "Pheromone 0.97 ✓", badge=("ARRIVED #2", "#15803d", "#dcfce7"))
    ex.macbook(616, 445, "Sleeping Laptop · 420 ms", "Straggler CANCELED", weathered=True, badge=("CANCELED", "#dc2626", "#fee2e2"))
    ex.rect(890, 150, 340, 420, stroke="#7d4cdb", bg="#faf5ff", sw=2)
    ex.text(910, 168, "NEURO-ENDOCRINE AI CORTEX", size=14, color="#7d4cdb", font=2)
    ex.text(910, 200, "Online UCB1 Multi-Armed Bandit:\n  score(a) = mean(a) + c*sqrt(ln N / n_a)\n\nMutable OrganismGenome:\n  • RS(k, m) erasure profile\n  • hedged_read_fanout (+1..+4)\n  • hot_cache_mb (L1 sizing)\n  • mitosis_threshold (viral clone)\n  • scrub_interval_secs\n\nSLA Rollback Guard:\n  Reverts genome if p99 regresses!", size=11.5, color="#4c1d95", font=3)
    ex.arrow([(204, 270), (258, 270)], stroke="#0071e3")
    ex.arrow([(502, 220), (616, 185)], stroke="#15803d", label="Fast 1.8ms")
    ex.arrow([(502, 280), (618, 330)], stroke="#15803d", label="Fast 2.3ms")
    ex.arrow([(502, 340), (612, 480)], stroke="#dc2626", ss="dashed", label="Dropped @ 3.4ms")
    ex.arrow([(770, 260), (888, 280)], stroke="#7d4cdb", label="p99 + Hit Telemetry")
    ex.save(DIAG_DIR / "05-hedged-reads-and-cortex.excalidraw")

    svg = RichSvg(1240, 690, title, sub)
    svg.zone_box(24, 98, 766, 566, "Speculative Hedged Quorum Race (k = 6 needed, h = +2 hedge ⇒ 8 launched)", "#0071e3", "#f4f9ff")
    svg.macbook(48, 282, "Gateway Reader", "L1 Miss → Fan-out 8", accent="#0071e3")

    # Timeline race bars + real hardware nodes
    svg.mac_studio(320, 146, "Mac Studio · 1.8 ms", "Pheromone 0.99", badge=("SHARD #1 ✓", "#15803d", "#dcfce7"))
    svg.nas_tower(326, 304, "4-Bay NAS · 2.4 ms", "Pheromone 0.96", badge=("SHARD #2..6 ✓", "#15803d", "#dcfce7"))
    svg.macbook(316, 488, "Lid-Closed Laptop · 420 ms", "Canceled at 3.4 ms!", sleeping=True, badge=("CANCELED ✕", "#dc2626", "#fee2e2"))

    # Latency bar graphic
    svg.card(518, 152, 248, 452, "Live Arrival Timeline (ms)", [
        "Mac Studio  ████ 1.8 ms  ✓",
        "Home NAS    █████ 2.4 ms ✓",
        "MacBook M4  ██████ 2.9ms ✓",
        "Peer Node 4 ██████ 3.1ms ✓",
        "Peer Node 5 ███████ 3.3ms✓",
        "Peer Node 6 ███████ 3.4ms✓",
        "──────────────────────────",
        "▶ k=6 QUORUM MET @ 3.4 ms!",
        "▶ Reconstruct + Verify",
        "▶ Cancel remaining tasks",
        "──────────────────────────",
        "Witness B2  [aborted 48ms]",
        "Old Laptop  [aborted 420m]",
        "──────────────────────────",
        "Tail Latency Saved: 99.2%",
        "Viral Mitosis: hot keys",
        "auto-clone to edge peers!",
    ], accent="#15803d")

    svg.zone_box(816, 98, 400, 566, "Neuro-Endocrine AI Cortex (UCB1)", "#7d4cdb", "#fbf7ff", dashed=False)
    svg.card(836, 144, 360, 122, "UCB1 Contextual Bandit Formula", [
        "arm* = argmax [ μ_i + c · √(ln N / n_i) ]",
        "Balances exploration vs exploitation",
        "Rewards low p99 + high cache hit +",
        "11+ nines durability fitness score",
    ], accent="#7d4cdb")

    # Visual Bandit arm reward bars
    svg.add('<rect x="836" y="284" width="360" height="170" rx="12" fill="#ffffff" stroke="#e5e7eb" stroke-width="1.2"/>')
    svg.add('<text x="852" y="308" class="t-lbl" font-size="12.5" fill="#7d4cdb">Bandit Arm Mean Rewards (Live)</text>')
    arms = [
        ("HedgedBoost (+2 fanout)", 0.91, "#0071e3"),
        ("CacheExpand (L1 256 MiB)", 0.84, "#15803d"),
        ("ViralMitosis (edge clone)", 0.78, "#b45309"),
        ("TighterScrub (immune)", 0.69, "#7d4cdb"),
    ]
    for i, (aname, val, col) in enumerate(arms):
        ay = 326 + i * 31
        svg.add(f'<text x="852" y="{ay+11}" class="t-mono" font-size="10.5" fill="#374151">{aname}</text>')
        svg.add(f'<text x="1182" y="{ay+11}" text-anchor="end" class="t-mono" font-size="10.5" fill="{col}">{val:.2f}</text>')
        svg.add(f'<rect x="852" y="{ay+16}" width="330" height="7" rx="3.5" fill="#ededf0"/>')
        svg.add(f'<rect x="852" y="{ay+16}" width="{int(330*val)}" height="7" rx="3.5" fill="{col}"/>')

    svg.card(836, 472, 360, 168, "Evolutionary Genome & SLA Rollback", [
        "active_genome: RS(6,4) · hedge +2",
        "hot_cache_mb: 256 · scrub: 60s",
        "Mutation evaluated over sliding window",
        "If fitness drops > 5% vs best_fitness:",
        "  ⇒ AUTOMATIC ROLLBACK to safe DNA",
        "Zero manual tuning as swarm scales",
    ], accent="#dc2626")

    svg.arrow("M 206 320 C 254 320, 260 198, 314 198", "#15803d", "arrGreen", label="1.8ms", lx=262, ly=232)
    svg.arrow("M 206 340 L 320 356", "#15803d", "arrGreen", label="2.4ms", lx=266, ly=338)
    svg.arrow("M 206 365 C 254 432, 260 520, 310 530", "#dc2626", "arrRed", dashed=True, label="Cancel", lx=254, ly=478)
    svg.arrow("M 770 326 L 832 326", "#7d4cdb", "arrViolet", label="Feedback", lx=801, ly=312)
    svg.save(DIAG_DIR / "05-hedged-reads-and-cortex.svg")


def build_06_immune_and_healing():
    title = "6. Adaptive Immune Defense, Bit-Rot Neutralization & LEDBAT Healing"
    sub = "BLAKE3 detects silent disk rot → Byzantine peer quarantine → LEDBAT-paced Macrophages reconstruct shards + Ransomware Shield"

    ex = ExcalidrawDoc("06-immune-and-healing", 1280, 700)
    ex.title_banner(title, sub)
    ex.nas_tower(58, 175, "Corrupted NAS Bay #2", "Silent Bit-Rot Injected!", fault_bay=1, badge=("BLAKE3 FAIL", "#dc2626", "#fee2e2"))
    ex.hex_shard(275, 232, 30, "ROT!", stroke="#dc2626", bg="#fee2e2", cracked=True)
    ex.rect(360, 145, 290, 175, stroke="#7d4cdb", bg="#faf5ff", sw=2)
    ex.text(378, 160, "ADAPTIVE IMMUNE SYSTEM", size=14, color="#7d4cdb", font=2)
    ex.text(378, 190, "1. BLAKE3 hash mismatch caught\n2. Peer trust_score decays rapidly\n3. Node placed in Quarantine Cage\n4. T-Cell adaptive rate limiter\n5. Ransomware Shield → auto-version", size=11.5, color="#4c1d95", font=3)
    for i in range(6):
        ex.hex_shard(745 + (i % 3) * 68, 175 + (i // 3) * 70, 24, f"OK{i}", stroke="#15803d", bg="#dcfce7")
    ex.mac_studio(1040, 175, "Fresh Target Node", "Receives Healed Shard", badge=("HEALED ✓", "#15803d", "#dcfce7"))
    ex.rect(60, 430, 1160, 210, stroke="#b45309", bg="#fffbeb", sw=2)
    ex.text(84, 448, "TWO AUTONOMOUS SURVIVAL LOOPS", size=14, color="#b45309", font=2)
    ex.text(84, 482, "• Macrophage LEDBAT Repair Pacer (--repair-budget-mbps 16): Token bucket paces background RS reconstruction and yields\n  automatically whenever foreground S3 p99 latency spikes, so healing never starves user video streams or backups.", size=12, color="#78350f", font=3)
    ex.text(84, 550, "• Ransomware Mass-Delete Shield (s3-fly-immune): Detects anomalous delete bursts (> threshold/window), automatically\n  forces BucketVersioning = Enabled, and converts destructive DELETE calls into recoverable soft DeleteMarkers!", size=12, color="#991b1b", font=3)
    ex.arrow([(186, 232), (242, 232)], stroke="#dc2626")
    ex.arrow([(308, 232), (358, 232)], stroke="#7d4cdb", label="Alert")
    ex.arrow([(652, 218), (716, 218)], stroke="#15803d", label="Read k=6")
    ex.arrow([(914, 218), (1034, 218)], stroke="#0071e3", label="LEDBAT Put")
    ex.save(DIAG_DIR / "06-immune-and-healing.excalidraw")

    svg = RichSvg(1240, 680, title, sub)
    svg.zone_box(24, 98, 1192, 314, "Byzantine Bit-Rot Detection & Autonomous Macrophage Reconstruction", "#dc2626", "#fff8f8")
    svg.nas_tower(56, 152, "Faulty NAS · Bay #2", "1 flipped bit on disk", fault_bay=1, badge=("BIT-ROT", "#dc2626", "#fee2e2"))
    svg.hex_shard(258, 212, 27, "BAD", kind="red", cracked=True)
    svg.card(336, 144, 286, 186, "Immune Quarantine Engine", [
        "1. Read/Scrub verifies BLAKE3-256",
        "2. Hash ≠ manifest ⇒ REJECT shard",
        "3. Peer trust_score -= penalty",
        "4. Below threshold ⇒ QUARANTINE",
        "5. Exclude peer from placement",
        "6. Emit ImmuneAlert::BitRot",
    ], accent="#7d4cdb")

    svg.add('<text x="762" y="156" text-anchor="middle" class="t-pill" font-size="11" fill="#15803d">k = 6 HEALTHY PEER SHARDS</text>')
    for i in range(6):
        svg.hex_shard(696 + (i % 3) * 66, 198 + (i // 3) * 68, 23, f"S{i}", kind="green")
    svg.add('<text x="762" y="314" text-anchor="middle" class="t-mono" font-size="10.5" fill="#166534">RS Invert Matrix ⇒ Fresh Shard</text>')

    svg.mac_studio(1014, 174, "Healthy Mac Studio", "Atomic temp→fsync→rename", badge=("HEALED ✓", "#15803d", "#dcfce7"))
    svg.hex_shard(954, 224, 22, "NEW", kind="amber")

    svg.arrow("M 178 212 L 224 212", "#dc2626", "arrRed")
    svg.arrow("M 294 212 L 332 212", "#7d4cdb", "arrViolet")
    svg.arrow("M 626 226 L 664 226", "#15803d", "arrGreen")
    svg.arrow("M 862 226 L 926 226", "#b45309", "arrAmber", label="RS", lx=894, ly=212)
    svg.arrow("M 978 224 L 1010 224", "#0071e3", "arrBlue")

    # Bottom dual defense panels
    svg.card(24, 436, 582, 220, "LEDBAT Background Repair Pacer (Never Starves Users)", [
        "• Token bucket caps repair traffic (--repair-budget-mbps 16 MiB/s)",
        "• Continuously samples foreground S3 read/write p99 latency",
        "• If foreground p99 rises above target delay ⇒ yields immediately",
        "• Resumes full-speed Macrophage scrubbing & Youth Migration when idle",
        "• Atomic disk commit guarantees crash during heal never corrupts disk",
    ], accent="#0071e3", bg="#f8fbff")

    svg.card(634, 436, 582, 220, "Ransomware Mass-Delete Shield & T-Cell Rate Limiter", [
        "• Sliding-window detector tracks per-bucket DELETE velocity",
        "• Mass-delete spike triggers ImmuneAlert::RansomwareShield",
        "• Forces BucketVersioning = Enabled on targeted bucket immediately",
        "• Converts destructive DELETEs into recoverable soft DeleteMarkers",
        "• T-Cell limiter throttles abusive clients to adaptive rps ceiling",
    ], accent="#dc2626", bg="#fff8f8")
    svg.save(DIAG_DIR / "06-immune-and-healing.svg")


def build_07_cloud_witness_and_youth():
    title = "7. Live OS Hardware Telemetry, Youth Migration & Cloud Witness Quorum"
    sub = "Real OS probes steer shards off aging, full, or high-wear drives onto fresh Macs & NAS, plus 24/7 offsite S3 quorum"

    ex = ExcalidrawDoc("07-cloud-witness-and-youth", 1280, 700)
    ex.title_banner(title, sub)
    ex.macbook(54, 175, "Aging Laptop (6.5 yrs)", "SMART 82% · Disk 93%", weathered=True, badge=("MIGRATE OFF", "#dc2626", "#fee2e2"))
    ex.iphone(100, 415, "Family iPhone", "ClientOnly · 0 shards")
    ex.rect(325, 165, 290, 260, stroke="#b45309", bg="#fffbeb", sw=2)
    ex.text(342, 180, "LIVE OS TELEMETRY PROBE", size=14, color="#b45309", font=2)
    ex.text(342, 210, "Every 30s (macOS & Linux):\n• df -k → free/total capacity\n  (>= 90% full penalizes weight)\n• pmset / sysfs → AC vs Battery\n• boottime / /proc/uptime\n• NVMe SMART wear % (>= 75%)\n• Rolling heartbeat uptime score", size=11.5, color="#78350f", font=3)
    ex.macbook(720, 155, "Fresh MacBook Pro M4", "0.2 yrs · Weight 0.96", accent="#15803d", badge=("YOUTH TARGET", "#15803d", "#dcfce7"))
    ex.nas_tower(1020, 145, "Home 4-Bay NAS", "AC Power · Weight 0.98", badge=("PRIME", "#15803d", "#dcfce7"))
    ex.cloud_witness(845, 420, "Encrypted S3 Cloud Witness", "Offsite Zone · Breaks Home Outage", badge=("+1 Failure Zone", "#b45309", "#fef3c7"))
    ex.arrow([(212, 232), (322, 250)], stroke="#dc2626", label="Wear 82%")
    ex.arrow([(618, 225), (714, 215)], stroke="#15803d", label="Youth Migrate")
    ex.arrow([(618, 275), (1016, 225)], stroke="#15803d", label="Prime Weight")
    ex.arrow([(618, 355), (840, 465)], stroke="#b45309", ss="dashed", label="24/7 SigV4 Parity")
    ex.save(DIAG_DIR / "07-cloud-witness-and-youth-migration.excalidraw")

    svg = RichSvg(1240, 680, title, sub)
    svg.zone_box(24, 98, 262, 558, "Aging & ClientOnly Nodes", "#dc2626", "#fff9f9")
    svg.macbook(76, 152, "Old MacBook (6.5 yrs)", "SMART 82% · Disk 93%", weathered=True, badge=("FLAGGED", "#dc2626", "#fee2e2"))
    svg.iphone(126, 360, "Mom's iPhone 16", "ClientOnly · 0 shards", badge=("Battery Safe", "#0284c7", "#e0f2fe"))
    svg.card(42, 524, 226, 114, "Why Protect Phones?", [
        "StorageRole::ClientOnly",
        "Zero background shard churn",
        "Preserves mobile battery/SSD",
        "Full upload & browse access",
    ], accent="#0284c7")

    svg.zone_box(316, 98, 314, 558, "Telemetry & Weight Scorer", "#b45309", "#fffdf5", dashed=False)
    svg.card(336, 140, 274, 180, "Live OS Hardware Probes (30s)", [
        "Disk: df -k on data_dir",
        "  disk_used >= 90% ⇒ drain off",
        "Power: pmset -g batt (macOS)",
        "       /sys/class/power_supply",
        "Uptime: kern.boottime / /proc",
        "NVMe Wear: SMART >= 75% ⇒ flag",
        "Network: heartbeat_ok / total",
    ], accent="#b45309")
    svg.card(336, 340, 274, 152, "Honest Effective Durability", [
        "IID Markov: 15.9 nines (ideal)",
        "Effective Durability penalizes:",
        "• Single home power/Wi-Fi zone",
        "• Sleeping laptops (Poisson-Bin)",
        "• Emits quorum_warning until",
        "  offsite Cloud Witness attached",
    ], accent="#7d4cdb")
    svg.card(336, 512, 274, 126, "Autonomous Youth Migration", [
        "POST /_fly/nodes/migrate-youth",
        "Copies shards from aging/full",
        "drives → newer high-weight Macs",
        "Paced by LEDBAT repair budget",
    ], accent="#15803d")

    svg.zone_box(660, 98, 556, 558, "Prime Storage Targets + Offsite Quorum", "#15803d", "#f4fdf7")
    svg.macbook(704, 152, "New MacBook Pro M4", "0.2 yrs · Weight 0.94", accent="#15803d", badge=("YOUTH TARGET", "#15803d", "#dcfce7"))
    svg.nas_tower(996, 146, "Home 4-Bay NAS", "AC Power · Weight 0.98", badge=("PRIME HOST", "#15803d", "#dcfce7"))
    svg.cloud_witness(864, 386, "Encrypted S3 Cloud Witness", "Backblaze B2 / R2 / AWS S3 / MinIO", badge=("+1 Offsite Zone", "#b45309", "#fef3c7"))
    svg.card(696, 526, 486, 112, "Sleeping-Laptop Quorum Solved", [
        "When laptops close lids at night, NAS + Cloud Witness keep quorum alive.",
        "Witness stores ONLY opaque encrypted .shard files signed with AWS SigV4.",
        "Cloud provider NEVER sees filenames, bucket catalogs, or decryption keys.",
    ], accent="#b45309")

    svg.arrow("M 232 212 L 332 212", "#dc2626", "arrRed", label="Telemetry", lx=284, ly=198)
    svg.arrow("M 614 218 L 698 212", "#15803d", "arrGreen", label="Migrate", lx=656, ly=200)
    svg.arrow("M 614 252 C 760 278, 864 234, 990 212", "#15803d", "arrGreen", label="Prime Placement", lx=864, ly=270)
    svg.arrow("M 614 418 C 724 418, 766 436, 860 436", "#b45309", "arrAmber", dashed=True, label="SigV4 Offsite Parity", lx=744, ly=406)
    svg.save(DIAG_DIR / "07-cloud-witness-and-youth-migration.svg")


def build_08_folder_sync_and_p2p():
    title = "8. Bidirectional 3-Way BLAKE3 Folder Sync & iroh QUIC v2 Wire Protocol"
    sub = "Dropbox-style Finder/Linux folder sync with zero-data-loss .sync-conflict preservation over NAT-traversing QUIC frames"

    ex = ExcalidrawDoc("08-folder-sync-and-p2p", 1280, 700)
    ex.title_banner(title, sub)
    ex.finder_folder(56, 165, "Local Finder Folder", "~/Documents/FamilySync")
    ex.rect(250, 145, 310, 210, stroke="#0071e3", bg="#f0f7ff", sw=2)
    ex.text(268, 160, "3-Way BLAKE3 Reconciler (5s)", size=14, color="#0071e3", font=2)
    ex.text(268, 188, "Ledger: folder_sync.json\n  { local_b3, remote_b3, ver_id }\n\n• Local changed → PUT to Hive\n• Remote changed → atomic .tmp swap\n• Clean delete → propagate delete\n• Both changed → .sync-conflict copy!", size=11.5, color="#1e3a8a", font=3)
    ex.rect(645, 145, 290, 210, stroke="#b45309", bg="#fffbeb", sw=2)
    ex.text(662, 160, "iroh QUIC Binary Frame (v2)", size=14, color="#b45309", font=2)
    ex.text(662, 188, "ALPN: s3-hive/p2p/2\n+------+--------+-----------+\n|SH 2 0| len BE | postcard  |\n+------+--------+-----------+\nDelta Gossip: CatalogDigest\nNAT Hole-Punch + Relay + LPD", size=11.5, color="#78350f", font=3)
    ex.mac_studio(1030, 175, "Remote Peer Mac", "Mirrored Folder + Hive")
    ex.rect(56, 420, 1160, 225, stroke="#15803d", bg="#f0fdf4", sw=2)
    ex.text(80, 438, "ZERO-DATA-LOSS CONFLICT & ATOMIC WRITE GUARANTEES", size=14, color="#15803d", font=2)
    ex.text(80, 472, "1. Atomic Downloads: Writes bytes to .s3hive.tmp.<uuid> -> fsync -> atomic POSIX rename() over target.\n   A mid-download crash or power cut NEVER leaves a half-written corrupted document in Finder.", size=12, color="#166534", font=3)
    ex.text(80, 534, "2. Offline Concurrent Edits: If MacBook A & Mac Studio B both edit budget.xlsx offline, S3-Hive preserves\n   local edits as budget.sync-conflict-<node_id>.xlsx and writes remote canonical version cleanly with ZERO lost work!", size=12, color="#166534", font=3)
    ex.arrow([(174, 225), (248, 225)], stroke="#0071e3", start_head="arrow", label="3-Way")
    ex.arrow([(562, 245), (642, 245)], stroke="#b45309", start_head="arrow", label="S3 PUT/GET")
    ex.arrow([(938, 245), (1026, 232)], stroke="#15803d", start_head="arrow", label="QUIC v2")
    ex.save(DIAG_DIR / "08-bidirectional-folder-sync-and-p2p.excalidraw")

    svg = RichSvg(1240, 680, title, sub)
    svg.zone_box(24, 98, 1192, 316, "End-to-End 3-Way Local Sync & iroh QUIC NAT-Traversing Transport", "#0071e3", "#f4f9ff")
    svg.finder_folder(48, 178, "macOS / Linux Folder", "~/Documents/FamilySync")
    svg.card(218, 144, 304, 230, "FolderSyncManager (5s Loop)", [
        "Ledger: folder_sync.json",
        "  last_local_blake3",
        "  last_remote_blake3_root",
        "  last_remote_version_id",
        "───────────────────────────",
        "Local Δ only  ⇒ PUT object",
        "Remote Δ only ⇒ atomic .tmp",
        "Clean delete  ⇒ mirror del",
        "Both changed  ⇒ keep BOTH:",
        "  stem.sync-conflict-<node>",
    ], accent="#0071e3")

    svg.card(596, 144, 326, 230, "iroh QUIC v2 Binary Wire Frame", [
        "ALPN: s3-hive/p2p/2 (+ v1 JSON)",
        "┌─────────┬────────┬──────────┐",
        "│ SH 02 00│ u32 BE │ postcard │",
        "│  4 B    │  4 B   │ ≤ 64 MiB │",
        "└─────────┴────────┴──────────┘",
        "Mutual Ed25519 TLS + PeerAuthKey",
        "Hole-punching + DERP relay fallback",
        "LAN UDP multicast LPD auto-discovery",
        "Delta gossip via CatalogDigest",
    ], accent="#b45309")

    svg.mac_studio(1018, 186, "Remote Peer Mac", "Across Internet NAT", badge=("iroh P2P", "#15803d", "#dcfce7"))
    svg.arrow("M 164 236 L 214 236", "#0071e3", "arrBlue", both=True)
    svg.arrow("M 526 246 L 592 246", "#b45309", "arrAmber", both=True, label="Sync", lx=559, ly=232)
    svg.arrow("M 926 246 L 1012 246", "#15803d", "arrGreen", both=True, label="QUIC", lx=969, ly=232)

    # Bottom 3-Way Decision Matrix Table
    svg.add('<rect x="24" y="436" width="1192" height="222" rx="14" fill="#ffffff" stroke="#e5e7eb" stroke-width="1.2" filter="url(#cardShadow)"/>')
    svg.add('<rect x="24" y="436" width="1192" height="36" rx="12" fill="#fbfbfd" stroke="#e5e7eb" stroke-width="1"/>')
    svg.add('<text x="44" y="459" class="t-lbl" font-size="12.5" fill="#1d1d1f">3-Way BLAKE3 Reconciliation Decision Matrix (Zero-Data-Loss Invariant)</text>')
    rows = [
        ("Local State", "Remote State", "Action Taken by FolderSyncManager", "#6e6e73", True),
        ("Unchanged (= ledger)", "Unchanged (= ledger)", "No-op (0 bytes transferred, 0 disk writes)", "#6e6e73", False),
        ("Modified (b3 ≠ ledger)", "Unchanged (= ledger)", "Upload local file via PutObject (new HLC version)", "#0071e3", False),
        ("Unchanged (= ledger)", "Modified (b3 ≠ ledger)", "Download → .s3hive.tmp.* → fsync → atomic rename()", "#15803d", False),
        ("Deleted locally", "Unchanged (= ledger)", "Delete remote object (safe: remote wasn't edited)", "#b45309", False),
        ("Modified (offline edit)", "Modified (peer edited)", "CONFLICT: Save <stem>.sync-conflict-<node>.<ext> + pull remote!", "#dc2626", False),
    ]
    for i, (c1, c2, c3, col, is_hdr) in enumerate(rows):
        ry = 496 + i * 29
        if i > 0:
            svg.add(f'<line x1="40" y1="{ry-18}" x2="1200" y2="{ry-18}" stroke="#f1f5f9" stroke-width="1"/>')
        cls = "t-lbl" if is_hdr else "t-mono"
        svg.add(f'<text x="44" y="{ry}" class="{cls}" font-size="11.2" fill="{col}">{esc_xml(c1)}</text>')
        svg.add(f'<text x="320" y="{ry}" class="{cls}" font-size="11.2" fill="{col}">{esc_xml(c2)}</text>')
        svg.add(f'<text x="600" y="{ry}" class="{cls}" font-size="11.2" fill="{col}">{esc_xml(c3)}</text>')
    svg.save(DIAG_DIR / "08-bidirectional-folder-sync-and-p2p.svg")


# =============================================================================
# PART 3: SUPERSAMPLED ANIMATED GIF GENERATOR (REAL HARDWARE NODES IN MOTION)
# =============================================================================

def load_font(size, bold=False):
    candidates = [
        "/System/Library/Fonts/SFNS.ttf",
        "/System/Library/Fonts/HelveticaNeue.ttc",
        "/System/Library/Fonts/Supplemental/Arial Bold.ttf" if bold else "/System/Library/Fonts/Supplemental/Arial.ttf",
    ]
    for p in candidates:
        if os.path.exists(p):
            try:
                return ImageFont.truetype(p, size)
            except Exception:
                pass
    return ImageFont.load_default()


def draw_pil_macbook(d, x, y, s=1.0, label="", accent=(0, 113, 227), sleeping=False):
    # Screen outer aluminum
    d.rounded_rectangle([x + 12*s, y, x + 132*s, y + 78*s], radius=8*s, fill=(224, 228, 235), outline=(140, 148, 162), width=max(1, int(2*s)))
    # Screen display
    d.rounded_rectangle([x + 18*s, y + 6*s, x + 126*s, y + 72*s], radius=4*s, fill=(24, 30, 44))
    if sleeping:
        d.text((x + 58*s, y + 32*s), "zZz", fill=(148, 163, 184), font=load_font(int(14*s), True))
    else:
        d.rounded_rectangle([x + 24*s, y + 14*s, x + 50*s, y + 64*s], radius=3*s, fill=(44, 54, 74))
        d.rounded_rectangle([x + 56*s, y + 14*s, x + 118*s, y + 36*s], radius=3*s, fill=accent)
        d.rounded_rectangle([x + 56*s, y + 42*s, x + 118*s, y + 64*s], radius=3*s, fill=(38, 46, 66))
    # Angled keyboard base
    d.polygon([(x + 10*s, y + 79*s), (x + 134*s, y + 79*s), (x + 146*s, y + 98*s), (x - 2*s, y + 98*s)],
              fill=(216, 220, 228), outline=(140, 148, 162))
    d.polygon([(x + 20*s, y + 82*s), (x + 124*s, y + 82*s), (x + 130*s, y + 90*s), (x + 14*s, y + 90*s)], fill=(45, 52, 65))
    if label:
        d.text((x + 10*s, y + 104*s), label, fill=(29, 29, 31), font=load_font(int(13*s), True))


def draw_pil_studio(d, x, y, s=1.0, label=""):
    d.polygon([(x + 12*s, y), (x + 108*s, y), (x + 120*s, y + 16*s), (x, y + 16*s)],
              fill=(242, 244, 248), outline=(148, 156, 170))
    d.rounded_rectangle([x, y + 16*s, x + 120*s, y + 68*s], radius=8*s, fill=(216, 221, 230), outline=(138, 146, 160), width=max(1, int(2*s)))
    d.rounded_rectangle([x + 14*s, y + 68*s, x + 106*s, y + 75*s], radius=2*s, fill=(40, 46, 58))
    d.rectangle([x + 18*s, y + 40*s, x + 30*s, y + 44*s], fill=(30, 36, 48))
    d.rectangle([x + 36*s, y + 40*s, x + 48*s, y + 44*s], fill=(30, 36, 48))
    d.rectangle([x + 56*s, y + 39*s, x + 76*s, y + 44*s], fill=(30, 36, 48))
    d.ellipse([x + 98*s, y + 48*s, x + 106*s, y + 56*s], fill=(34, 197, 94))
    if label:
        d.text((x + 6*s, y + 82*s), label, fill=(29, 29, 31), font=load_font(int(13*s), True))


def draw_pil_nas(d, x, y, s=1.0, label="", fault_bay=None):
    d.rounded_rectangle([x, y, x + 106*s, y + 98*s], radius=7*s, fill=(68, 79, 96), outline=(42, 52, 68), width=max(1, int(2*s)))
    for i in range(4):
        by = y + (10 + i * 21) * s
        fault = (fault_bay == i)
        d.rounded_rectangle([x + 9*s, by, x + 80*s, by + 15*s], radius=3*s,
                            fill=(110, 20, 20) if fault else (24, 32, 46),
                            outline=(239, 68, 68) if fault else (100, 116, 139), width=max(1, int(1.5*s)))
        led = (239, 68, 68) if fault else (34, 197, 94)
        d.ellipse([x + 88*s, by + 3*s, x + 97*s, by + 12*s], fill=led)
    if label:
        d.text((x + 4*s, y + 104*s), label, fill=(29, 29, 31), font=load_font(int(13*s), True))


def draw_pil_cloud(d, x, y, s=1.0, label=""):
    d.ellipse([x + 6*s, y + 22*s, x + 62*s, y + 70*s], fill=(254, 243, 199), outline=(217, 119, 6), width=max(1, int(2*s)))
    d.ellipse([x + 32*s, y + 4*s, x + 100*s, y + 66*s], fill=(254, 243, 199), outline=(217, 119, 6), width=max(1, int(2*s)))
    d.ellipse([x + 76*s, y + 22*s, x + 128*s, y + 70*s], fill=(254, 243, 199), outline=(217, 119, 6), width=max(1, int(2*s)))
    d.rectangle([x + 26*s, y + 36*s, x + 104*s, y + 69*s], fill=(254, 243, 199))
    d.rounded_rectangle([x + 48*s, y + 30*s, x + 86*s, y + 62*s], radius=6*s, fill=(255, 255, 255), outline=(180, 83, 9), width=max(1, int(2*s)))
    d.rounded_rectangle([x + 58*s, y + 43*s, x + 76*s, y + 57*s], radius=3*s, fill=(245, 158, 11), outline=(146, 64, 14))
    if label:
        d.text((x + 4*s, y + 76*s), label, fill=(29, 29, 31), font=load_font(int(13*s), True))


def draw_pil_hex(d, cx, cy, r, fill, outline, txt="", txt_col=(255, 255, 255)):
    pts = [(cx + r * math.cos(math.radians(60 * i - 30)),
            cy + r * math.sin(math.radians(60 * i - 30))) for i in range(6)]
    d.polygon(pts, fill=fill, outline=outline)
    if txt:
        d.text((cx - len(txt) * 3.8, cy - 7), txt, fill=txt_col, font=load_font(12, True))


def lerp(a, b, t):
    return a + (b - a) * t


def build_anim_reed_solomon_healing():
    W, H = 960, 440
    frames = []
    n_frames = 36
    nodes = [
        ("Mac Studio", 370, 88),
        ("4-Bay NAS", 695, 76),
        ("MacBook M4", 362, 265),
        ("Cloud Witness", 690, 275),
    ]
    for f in range(n_frames):
        im = Image.new("RGB", (W, H), (255, 255, 255))
        d = ImageDraw.Draw(im)
        # Header banner
        d.rounded_rectangle([14, 12, W - 14, 58], radius=10, fill=(251, 251, 253), outline=(229, 231, 235))
        d.rectangle([14, 12, 20, 58], fill=(184, 59, 40))

        # Phase logic: 0..11 Scatter shards, 12..19 Bit-rot strikes NAS, 20..35 Macrophage heals!
        if f < 12:
            phase_txt = "PHASE 1: Striped AES-256-GCM + RS(6,4) Shard Distribution"
            phase_col = (0, 113, 227)
        elif f < 20:
            phase_txt = "PHASE 2: Silent Disk Bit-Rot Detected on NAS Bay #2 (BLAKE3 Mismatch!)"
            phase_col = (220, 38, 38)
        else:
            phase_txt = "PHASE 3: Macrophage Self-Healing (Reconstructing Shard via GF(2^8))"
            phase_col = (21, 128, 61)

        d.text((34, 24), phase_txt, fill=phase_col, font=load_font(17, True))

        # Source client on left
        draw_pil_macbook(d, 38, 170, 1.0, "Upload Client", accent=(0, 113, 227))
        # Target real hardware nodes
        draw_pil_studio(d, 370, 90, 0.95, "Mac Studio · Zone A")
        draw_pil_nas(d, 705, 82, 0.95, "Linux NAS · Zone B", fault_bay=1 if 12 <= f < 30 else None)
        draw_pil_macbook(d, 360, 265, 0.92, "MacBook M4 · Zone C", accent=(21, 128, 61))
        draw_pil_cloud(d, 695, 272, 0.95, "S3 Cloud Witness")

        # Connection lines
        src = (182, 215)
        targets = [(370, 130), (705, 130), (362, 305), (695, 315)]
        for tx, ty in targets:
            d.line([src, (tx, ty)], fill=(226, 232, 240), width=2)

        if f < 12:
            t = f / 11.0
            colors = [((245, 158, 11), (180, 83, 9), "D0"),
                      ((245, 158, 11), (180, 83, 9), "D1"),
                      ((59, 130, 246), (29, 78, 216), "P0"),
                      ((59, 130, 246), (29, 78, 216), "P2")]
            for (tx, ty), (fc, oc, lbl) in zip(targets, colors):
                cx, cy = lerp(src[0], tx, t), lerp(src[1], ty, t)
                draw_pil_hex(d, cx, cy, 17, fc, oc, lbl)
        elif f < 20:
            pulse = 1.0 + 0.25 * math.sin(f * 1.4)
            r = int(22 * pulse)
            d.ellipse([755 - r, 118 - r, 755 + r, 118 + r], outline=(220, 38, 38), width=3)
            draw_pil_hex(d, 665, 132, 18, (239, 68, 68), (153, 27, 27), "ROT")
            d.rounded_rectangle([540, 200, 890, 232], radius=14, fill=(254, 226, 226), outline=(220, 38, 38))
            d.text((560, 208), "BLAKE3 mismatch -> Peer Quarantined!", fill=(185, 28, 28), font=load_font(13, True))
        else:
            t = min(1.0, (f - 20) / 11.0)
            # Healthy shards fly from Mac Studio, MacBook M4, and Cloud Witness into central reconstructor -> NAS
            heal_hub = (565, 195)
            d.ellipse([heal_hub[0] - 28, heal_hub[1] - 28, heal_hub[0] + 28, heal_hub[1] + 28],
                      fill=(224, 242, 254), outline=(2, 132, 199), width=2)
            d.text((heal_hub[0] - 18, heal_hub[1] - 7), "GF2⁸", fill=(2, 132, 199), font=load_font(12, True))
            if t < 0.6:
                st = t / 0.6
                for ox, oy, lbl in [(480, 130, "D0"), (480, 305, "D3"), (710, 290, "P2")]:
                    d.line([(ox, oy), heal_hub], fill=(56, 189, 248), width=2)
                    draw_pil_hex(d, lerp(ox, heal_hub[0], st), lerp(oy, heal_hub[1], st), 15, (34, 197, 94), (21, 128, 61), lbl)
            else:
                st = (t - 0.6) / 0.4
                d.line([heal_hub, (705, 130)], fill=(34, 197, 94), width=3)
                draw_pil_hex(d, lerp(heal_hub[0], 705, st), lerp(heal_hub[1], 130, st), 18, (245, 158, 11), (180, 83, 9), "OK!")
                if f >= 30:
                    d.rounded_rectangle([545, 232, 875, 264], radius=14, fill=(220, 252, 231), outline=(21, 128, 61))
                    d.text((565, 240), "Shard Healed & Verified (11+ Nines Intact)", fill=(22, 101, 52), font=load_font(13, True))

        frames.append(im.quantize(colors=128))
    frames[0].save(ANIM_DIR / "anim-reed-solomon-healing.gif", save_all=True,
                   append_images=frames[1:], duration=130, loop=0, optimize=True)


def build_anim_hedged_quorum_read():
    W, H = 960, 420
    frames = []
    n_frames = 34
    for f in range(n_frames):
        im = Image.new("RGB", (W, H), (255, 255, 255))
        d = ImageDraw.Draw(im)
        d.rounded_rectangle([14, 12, W - 14, 58], radius=10, fill=(251, 251, 253), outline=(229, 231, 235))
        d.rectangle([14, 12, 20, 58], fill=(0, 113, 227))
        d.text((34, 24), "Hedged Speculative Quorum Read: Eliminating Tail Latency", fill=(29, 29, 31), font=load_font(17, True))

        draw_pil_macbook(d, 38, 162, 1.0, "S3 Gateway", accent=(0, 113, 227))
        draw_pil_studio(d, 695, 76, 0.88, "Mac Studio · 1.8 ms")
        draw_pil_nas(d, 704, 178, 0.85, "4-Bay NAS · 2.4 ms")
        draw_pil_macbook(d, 686, 292, 0.85, "Sleeping Laptop · 420 ms", sleeping=True)

        src = (182, 205)
        rows = [
            ((692, 112), 1.0, (21, 128, 61), "Fast Shard #1 (1.8ms)"),
            ((700, 218), 0.85, (21, 128, 61), "Fast Shard #2..6 (2.4ms)"),
            ((686, 332), 0.22, (220, 38, 38), "Slow Straggler (CANCELED)"),
        ]
        for (tx, ty), speed, col, lbl in rows:
            prog = min(1.0, (f / 14.0) * speed)
            canceled = (col == (220, 38, 38) and f >= 18)
            line_col = (248, 113, 113) if canceled else (203, 213, 225)
            d.line([src, (tx, ty)], fill=line_col, width=2)
            if not canceled:
                if f < 16:
                    # Outbound request
                    p = min(1.0, (f / 7.0) * speed)
                    bx, by = lerp(src[0], tx, p), lerp(src[1], ty, p)
                    d.ellipse([bx - 7, by - 7, bx + 7, by + 7], fill=(0, 113, 227))
                else:
                    # Inbound fast shards returning
                    p = min(1.0, ((f - 14) / 10.0) * speed)
                    bx, by = lerp(tx, src[0], p), lerp(ty, src[1], p)
                    draw_pil_hex(d, bx, by, 14, (34, 197, 94), (21, 128, 61), "OK")
            else:
                mx, my = (src[0] + tx) / 2, (src[1] + ty) / 2
                d.rounded_rectangle([mx - 74, my - 13, mx + 74, my + 13], radius=11, fill=(254, 226, 226), outline=(220, 38, 38))
                d.text((mx - 62, my - 7), "CANCELED @ 3.4ms", fill=(185, 28, 28), font=load_font(12, True))

        if f >= 24:
            d.rounded_rectangle([240, 358, 620, 396], radius=16, fill=(220, 252, 231), outline=(21, 128, 61), width=2)
            d.text((262, 369), "Quorum Met (6/10) in 3.4 ms (99.2% Tail Saved!)", fill=(22, 101, 52), font=load_font(14, True))

        frames.append(im.quantize(colors=128))
    frames[0].save(ANIM_DIR / "anim-hedged-quorum-read.gif", save_all=True,
                   append_images=frames[1:], duration=120, loop=0, optimize=True)


def build_anim_three_lanes_privacy():
    W, H = 960, 420
    frames = []
    n_frames = 32
    for f in range(n_frames):
        guest = (f >= 16)
        im = Image.new("RGB", (W, H), (255, 255, 255))
        d = ImageDraw.Draw(im)
        d.rounded_rectangle([14, 12, W - 14, 58], radius=10, fill=(251, 251, 253), outline=(229, 231, 235))
        d.rectangle([14, 12, 20, 58], fill=(125, 76, 219) if guest else (21, 128, 61))
        mode_lbl = "VIEWER: Pollinator Guest Pass (?pass=pol-8a3f)" if guest else "VIEWER: Colony Member (Unlocked Local Device)"
        d.text((34, 24), mode_lbl, fill=(109, 40, 217) if guest else (21, 128, 61), font=load_font(17, True))

        # 3 Lane cards
        lanes = [
            (28, "Common · Shared Drive", (240, 253, 244), (21, 128, 61), True, "Vacation.jpg · Visible & Shared"),
            (334, "Private Vault · Only Me", (250, 245, 255), (125, 76, 219), not guest,
             "HIDDEN · Opaque Shards Only" if guest else "TaxReturn.pdf · Decrypted"),
            (640, "Local Only · This Mac", (240, 249, 255), (2, 132, 199), not guest,
             "HIDDEN · Never Leaves Mac" if guest else "DraftKeys.txt · Local SSD"),
        ]
        for lx, title, bg, col, visible, status in lanes:
            d.rounded_rectangle([lx, 78, lx + 292, 396], radius=14, fill=bg if visible else (245, 245, 247),
                                outline=col if visible else (203, 213, 225), width=2)
            d.text((lx + 18, 94), title, fill=col if visible else (148, 163, 184), font=load_font(15, True))
            if lx == 28:
                draw_pil_macbook(d, lx + 72, 140, 0.92, "Shared Colony", accent=col)
            elif lx == 334:
                if visible:
                    draw_pil_studio(d, lx + 84, 146, 0.95, "16-Word Key OK")
                else:
                    # Sealed purple lockbox
                    d.rounded_rectangle([lx + 96, 148, lx + 196, 236], radius=14, fill=(76, 29, 149), outline=(167, 139, 250), width=2)
                    d.text((lx + 114, 184), "SEALED", fill=(233, 213, 255), font=load_font(16, True))
            else:
                draw_pil_macbook(d, lx + 72, 140, 0.92, "This Mac Only", accent=col, sleeping=not visible)

            # Animated pulse dot
            dy = int(4 * math.sin(f * 0.6))
            if visible:
                draw_pil_hex(d, lx + 146, 296 + dy, 18, col, col, "OK")
            else:
                draw_pil_hex(d, lx + 146, 296, 18, (203, 213, 225), (148, 163, 184), "0")

            d.rounded_rectangle([lx + 18, 342, lx + 274, 378], radius=10, fill=(255, 255, 255), outline=col if visible else (203, 213, 225))
            d.text((lx + 30, 353), status, fill=col if visible else (100, 116, 139), font=load_font(12, True))

        frames.append(im.quantize(colors=128))
    frames[0].save(ANIM_DIR / "anim-three-lanes-privacy.gif", save_all=True,
                   append_images=frames[1:], duration=150, loop=0, optimize=True)


def build_anim_folder_sync():
    W, H = 960, 410
    frames = []
    n_frames = 34
    for f in range(n_frames):
        im = Image.new("RGB", (W, H), (255, 255, 255))
        d = ImageDraw.Draw(im)
        d.rounded_rectangle([14, 12, W - 14, 58], radius=10, fill=(251, 251, 253), outline=(229, 231, 235))
        d.rectangle([14, 12, 20, 58], fill=(2, 132, 199))
        if f < 16:
            hdr = "3-Way BLAKE3 Folder Sync: Atomic Bidirectional Mirroring (5s Loop)"
            hcol = (0, 113, 227)
        else:
            hdr = "Concurrent Offline Edit Detected: Zero-Data-Loss .sync-conflict Saved!"
            hcol = (180, 83, 9)
        d.text((34, 24), hdr, fill=hcol, font=load_font(16, True))

        draw_pil_macbook(d, 56, 148, 1.0, "MacBook Finder", accent=(0, 113, 227))
        draw_pil_studio(d, 772, 160, 1.0, "Remote Mac Studio")

        # Center 3-way ledger shield
        d.rounded_rectangle([390, 136, 570, 260], radius=14, fill=(240, 249, 255), outline=(0, 113, 227), width=2)
        d.text((412, 152), "3-Way BLAKE3", fill=(0, 113, 227), font=load_font(15, True))
        d.text((406, 180), "folder_sync.json", fill=(71, 85, 105), font=load_font(12, False))
        d.text((406, 204), "iroh QUIC v2", fill=(180, 83, 9), font=load_font(12, True))
        d.text((406, 228), "atomic .tmp swap", fill=(21, 128, 61), font=load_font(12, True))

        d.line([(204, 196), (388, 196)], fill=(147, 197, 253), width=3)
        d.line([(572, 196), (768, 196)], fill=(147, 197, 253), width=3)

        if f < 16:
            t = (f % 16) / 15.0
            # Bidirectional flowing shards
            x1 = lerp(212, 756, t)
            x2 = lerp(756, 212, t)
            draw_pil_hex(d, x1, 178, 14, (0, 113, 227), (29, 78, 216), "PUT")
            draw_pil_hex(d, x2, 218, 14, (34, 197, 94), (21, 128, 61), "GET")
            d.rounded_rectangle([240, 326, 720, 366], radius=14, fill=(220, 252, 231), outline=(21, 128, 61))
            d.text((274, 338), "Clean Sync: notes.md uploaded · photo.jpg downloaded atomically", fill=(22, 101, 52), font=load_font(13, True))
        else:
            t = min(1.0, (f - 16) / 10.0)
            draw_pil_hex(d, lerp(212, 385, t), 196, 15, (245, 158, 11), (180, 83, 9), "vA")
            draw_pil_hex(d, lerp(756, 575, t), 196, 15, (125, 76, 219), (91, 33, 182), "vB")
            if f >= 24:
                d.rounded_rectangle([148, 314, 812, 376], radius=14, fill=(254, 243, 199), outline=(180, 83, 9), width=2)
                d.text((170, 324), "BOTH VERSIONS KEPT (Zero Data Loss):", fill=(146, 64, 14), font=load_font(13, True))
                d.text((170, 348), "budget.xlsx (canonical remote)  +  budget.sync-conflict-macbook.xlsx (local)", fill=(29, 29, 31), font=load_font(12.5, False))

        frames.append(im.quantize(colors=128))
    frames[0].save(ANIM_DIR / "anim-folder-sync.gif", save_all=True,
                   append_images=frames[1:], duration=135, loop=0, optimize=True)


def main():
    print("Building 8 Excalidraw (.excalidraw) + 8 Publication Vector SVGs (.svg)...")
    build_01_system_architecture()
    build_02_striped_reed_solomon()
    build_03_three_privacy_lanes()
    build_04_crypto_key_hierarchy()
    build_05_hedged_reads_and_cortex()
    build_06_immune_and_healing()
    build_07_cloud_witness_and_youth()
    build_08_folder_sync_and_p2p()
    print("Building 4 supersampled animated GIFs...")
    build_anim_reed_solomon_healing()
    build_anim_hedged_quorum_read()
    build_anim_three_lanes_privacy()
    build_anim_folder_sync()

    for p in sorted(DIAG_DIR.glob("*")):
        if p.is_file():
            print(f"  {p.name:48s} {p.stat().st_size // 1024:4d} KB")
    for p in sorted(ANIM_DIR.glob("*")):
        if p.is_file():
            print(f"  animated/{p.name:39s} {p.stat().st_size // 1024:4d} KB")


if __name__ == "__main__":
    main()
