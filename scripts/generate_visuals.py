#!/usr/bin/env python3
"""
S3-Hive Motorsport-Telemetry Visual Architecture Engine
Generates in one unified editorial dark-olive (#141811) + electric volt (#D2FF00)
+ alabaster (#F4F4EE) + brushed gunmetal design language:
  1. 8 editable Excalidraw v2 (.excalidraw) diagrams with real hardware objects.
  2. 8 infinitely crisp vector SVGs (docs/diagrams/*.svg) with faint topographic
     contour backdrops, dark-titanium hardware, glowing #D2FF00 telemetry links,
     and monospace callouts for both GitHub README and the showcase site.
  3. 4 supersampled GIFs with matching PNG stills (docs/diagrams/animated/).
"""

import json
import math
import random
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[1]
DIAG_DIR = ROOT / "docs" / "diagrams"
ANIM_DIR = DIAG_DIR / "animated"
DIAG_DIR.mkdir(parents=True, exist_ok=True)
ANIM_DIR.mkdir(parents=True, exist_ok=True)

# =============================================================================
# UNIFIED MOTORSPORT-TELEMETRY PALETTE
# =============================================================================
C_DEEP       = "#141811"  # Primary dark olive canvas
C_OLIVE      = "#1E231A"  # Elevated olive card/zone
C_OBSIDIAN   = "#0D0F0B"  # Deep recess / screen
C_BORDER     = "#2F3829"  # Crisp hairline
C_PAPER      = "#F4F4EE"  # Primary alabaster ink
C_MUTED      = "#A6AE9D"  # Sage stone muted ink
C_DIM        = "#6E7766"  # Dimmer grid / annotation
C_VOLT       = "#D2FF00"  # Electric acid-lime primary accent
C_VOLT_DARK  = "#182000"  # Dark text on volt fill
C_OLIVE_LIME = "#B2C73A"  # Secondary olive-lime accent
C_SAGE_GLOW  = "#8AA64E"  # Tertiary calm telemetry
C_CORAL      = "#FF4D3D"  # Fault / bit-rot / canceled alert
C_CORAL_BG   = "#2B1412"  # Dark fault fill

RGB_DEEP       = (20, 24, 17)
RGB_OLIVE      = (30, 35, 26)
RGB_OBSIDIAN   = (13, 15, 11)
RGB_BORDER     = (49, 58, 42)
RGB_TOPO       = (35, 42, 30)
RGB_PAPER      = (244, 244, 238)
RGB_MUTED      = (166, 174, 157)
RGB_DIM        = (110, 119, 102)
RGB_VOLT       = (210, 255, 0)
RGB_OLIVE_LIME = (178, 199, 58)
RGB_GUNMETAL   = (72, 78, 69)
RGB_GUN_LIGHT  = (118, 124, 114)
RGB_GUN_DARK   = (38, 43, 35)
RGB_CORAL      = (255, 77, 61)
RGB_CORAL_BG   = (46, 20, 18)


def ease_io(t: float) -> float:
    t = max(0.0, min(1.0, t))
    return 4 * t * t * t if t < 0.5 else 1 - ((-2 * t + 2) ** 3) / 2


def lerp(a: float, b: float, t: float) -> float:
    return a + (b - a) * t


def esc_xml(s: str) -> str:
    return (s.replace("&", "&amp;").replace("<", "&lt;")
             .replace(">", "&gt;").replace('"', "&quot;"))


# =============================================================================
# PART 1: EXCALIDRAW v2 REALISTIC-OBJECT BUILDER (UNIFIED DARK OLIVE THEME)
# =============================================================================

class ExcalidrawDoc:
    def __init__(self, name: str, width: int = 1280, height: int = 740):
        self.name = name
        self.width = width
        self.height = height
        self.elements = []
        self._rng = random.Random(name)
        self._id_counter = 0

    def _next_id(self, prefix="el"):
        self._id_counter += 1
        return f"{prefix}_{self._id_counter:04d}"

    def _base(self, typ, x, y, w, h, stroke=C_PAPER, bg="transparent",
              fill_style="solid", sw=2, ss="solid", rough=0, opacity=100,
              roundness=None, groups=None):
        return {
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

    def rect(self, x, y, w, h, stroke=C_BORDER, bg="transparent", fill_style="solid",
             sw=1.5, ss="solid", rough=0, rounded=True, opacity=100, groups=None):
        el = self._base("rectangle", x, y, w, h, stroke, bg, fill_style, sw, ss, rough,
                        opacity, {"type": 3} if rounded else None, groups)
        self.elements.append(el)
        return el

    def ellipse(self, x, y, w, h, stroke=C_PAPER, bg="transparent", fill_style="solid",
                sw=1.5, ss="solid", rough=0, opacity=100, groups=None):
        el = self._base("ellipse", x, y, w, h, stroke, bg, fill_style, sw, ss, rough,
                        opacity, {"type": 2}, groups)
        self.elements.append(el)
        return el

    def polygon(self, pts, stroke=C_PAPER, bg="transparent", fill_style="solid",
                sw=1.5, ss="solid", rough=0, opacity=100, groups=None, closed=True):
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

    def arrow(self, pts, stroke=C_VOLT, sw=2.2, ss="solid", start_head=None,
              end_head="arrow", label=None, label_color=None, rough=0):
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
            self.text(mx - len(label) * 3.4, my, label, size=12,
                      color=label_color or stroke, align="center", font=3)
        return el

    def text(self, x, y, content, size=15, color=C_PAPER, align="left", font=2, groups=None):
        lines = content.split("\n")
        max_len = max(len(l) for l in lines) if lines else 1
        w = max(max_len * size * 0.58, 20)
        h = len(lines) * size * 1.3
        el = self._base("text", x, y, w, h, color, "transparent", "solid", 1, "solid",
                        0, 100, None, groups)
        el["text"] = content
        el["fontSize"] = size
        el["fontFamily"] = font
        el["textAlign"] = align
        el["verticalAlign"] = "top"
        el["containerId"] = None
        el["originalText"] = content
        el["lineHeight"] = 1.25
        self.elements.append(el)
        return el

    def title_banner(self, title, subtitle):
        self.rect(24, 18, self.width - 48, 72, stroke=C_BORDER, bg=C_OLIVE, sw=1.5)
        self.rect(24, 18, 6, 72, stroke=C_VOLT, bg=C_VOLT, sw=1, rounded=False)
        self.text(46, 28, title, size=20, color=C_PAPER, font=2)
        self.text(46, 58, subtitle, size=12, color=C_MUTED, font=3)

    def macbook(self, x, y, label, sub="", accent=C_VOLT, badge=None, weathered=False):
        g = [self._next_id("grp_mb")]
        chassis = "#3D2B24" if weathered else "#444B40"
        chassis_st = C_CORAL if weathered else "#7C8575"
        self.rect(x + 14, y, 128, 82, stroke=chassis_st, bg=chassis, sw=1.8, groups=g)
        self.rect(x + 20, y + 6, 116, 68, stroke=C_BORDER, bg=C_OBSIDIAN, sw=1.2, groups=g)
        self.rect(x + 28, y + 18, 34, 48, stroke=accent, bg=accent, fill_style="hachure", sw=1, opacity=65, groups=g)
        self.rect(x + 68, y + 18, 58, 18, stroke=C_BORDER, bg=C_OLIVE, sw=1, groups=g)
        self.rect(x + 68, y + 42, 58, 24, stroke=C_BORDER, bg=C_DEEP, sw=1, groups=g)
        self.polygon([(x + 12, y + 83), (x + 144, y + 83), (x + 158, y + 105), (x - 2, y + 105)],
                     stroke=chassis_st, bg=chassis, sw=1.8, groups=g)
        self.polygon([(x + 22, y + 86), (x + 134, y + 86), (x + 140, y + 95), (x + 16, y + 95)],
                     stroke=C_OBSIDIAN, bg=C_OBSIDIAN, sw=1, groups=g)
        self.text(x + 6, y + 112, label, size=13, color=C_PAPER, font=2, groups=g)
        if sub:
            self.text(x + 6, y + 131, sub, size=10.5, color=C_MUTED, font=3, groups=g)
        if badge:
            btxt, bcol, bbg = badge
            self.rect(x + 86, y - 14, max(len(btxt) * 7 + 16, 62), 22, stroke=bcol, bg=bbg, sw=1.2, groups=g)
            self.text(x + 94, y - 10, btxt, size=10.5, color=bcol, font=3, groups=g)

    def mac_studio(self, x, y, label, sub="", badge=None):
        g = [self._next_id("grp_ms")]
        self.polygon([(x + 16, y), (x + 116, y), (x + 132, y + 20), (x, y + 20)],
                     stroke="#7C8575", bg="#586053", sw=1.6, groups=g)
        self.rect(x, y + 20, 132, 58, stroke="#7C8575", bg="#3B4237", sw=1.8, groups=g)
        self.rect(x + 12, y + 78, 108, 9, stroke=C_OBSIDIAN, bg=C_OBSIDIAN, sw=1.2, groups=g)
        self.rect(x + 18, y + 44, 14, 5, stroke=C_OBSIDIAN, bg=C_OBSIDIAN, sw=1, groups=g)
        self.rect(x + 38, y + 44, 14, 5, stroke=C_OBSIDIAN, bg=C_OBSIDIAN, sw=1, groups=g)
        self.rect(x + 60, y + 43, 24, 6, stroke=C_OBSIDIAN, bg=C_OBSIDIAN, sw=1, groups=g)
        self.ellipse(x + 112, y + 60, 7, 7, stroke=C_VOLT, bg=C_VOLT, sw=1, groups=g)
        self.text(x + 4, y + 95, label, size=13, color=C_PAPER, font=2, groups=g)
        if sub:
            self.text(x + 4, y + 114, sub, size=10.5, color=C_MUTED, font=3, groups=g)
        if badge:
            btxt, bcol, bbg = badge
            self.rect(x + 56, y - 16, max(len(btxt) * 7 + 16, 62), 22, stroke=bcol, bg=bbg, sw=1.2, groups=g)
            self.text(x + 64, y - 12, btxt, size=10.5, color=bcol, font=3, groups=g)

    def nas_tower(self, x, y, label, sub="", fault_bay=None, badge=None):
        g = [self._next_id("grp_nas")]
        self.rect(x, y, 124, 108, stroke="#6E7766", bg="#2B3127", sw=1.8, groups=g)
        self.polygon([(x + 8, y - 10), (x + 132, y - 10), (x + 124, y), (x, y)],
                     stroke="#6E7766", bg="#3E4639", sw=1.4, groups=g)
        for i in range(4):
            by = y + 10 + i * 22
            is_fault = (fault_bay == i)
            bay_bg = C_CORAL_BG if is_fault else C_OBSIDIAN
            bay_st = C_CORAL if is_fault else "#525C4C"
            led_col = C_CORAL if is_fault else C_VOLT
            self.rect(x + 10, by, 84, 16, stroke=bay_st, bg=bay_bg, sw=1.3, groups=g)
            self.rect(x + 16, by + 5, 22, 6, stroke="#525C4C", bg="#242A20", sw=1, groups=g)
            self.ellipse(x + 102, by + 4, 8, 8, stroke=led_col, bg=led_col, sw=1, groups=g)
        self.text(x + 2, y + 115, label, size=13, color=C_PAPER, font=2, groups=g)
        if sub:
            self.text(x + 2, y + 134, sub, size=10.5, color=C_MUTED, font=3, groups=g)
        if badge:
            btxt, bcol, bbg = badge
            self.rect(x + 50, y - 24, max(len(btxt) * 7 + 16, 62), 22, stroke=bcol, bg=bbg, sw=1.2, groups=g)
            self.text(x + 58, y - 20, btxt, size=10.5, color=bcol, font=3, groups=g)

    def iphone(self, x, y, label, sub=""):
        g = [self._next_id("grp_ip")]
        self.rect(x, y, 56, 102, stroke="#7C8575", bg="#262C22", sw=2.2, groups=g)
        self.rect(x + 5, y + 6, 46, 90, stroke=C_BORDER, bg=C_OBSIDIAN, sw=1, groups=g)
        self.rect(x + 9, y + 22, 38, 16, stroke=C_VOLT, bg="#252E10", sw=1, groups=g)
        self.rect(x + 9, y + 44, 38, 14, stroke=C_BORDER, bg=C_OLIVE, sw=1, groups=g)
        self.rect(x + 9, y + 63, 38, 14, stroke=C_BORDER, bg=C_OLIVE, sw=1, groups=g)
        self.text(x - 16, y + 109, label, size=12.5, color=C_PAPER, font=2, groups=g)
        if sub:
            self.text(x - 22, y + 127, sub, size=10.5, color=C_MUTED, font=3, groups=g)

    def cloud_witness(self, x, y, label, sub="", badge=None):
        g = [self._next_id("grp_cw")]
        self.rect(x + 14, y + 12, 114, 68, stroke=C_OLIVE_LIME, bg="#1C2315", sw=1.8, groups=g)
        self.rect(x + 36, y + 24, 70, 44, stroke=C_VOLT, bg=C_OBSIDIAN, sw=1.6, groups=g)
        self.ellipse(x + 61, y + 36, 20, 20, stroke=C_VOLT, bg="#26300A", sw=1.8, groups=g)
        self.text(x + 4, y + 88, label, size=13, color=C_PAPER, font=2, groups=g)
        if sub:
            self.text(x + 4, y + 106, sub, size=10.5, color=C_OLIVE_LIME, font=3, groups=g)
        if badge:
            btxt, bcol, bbg = badge
            self.rect(x + 54, y - 12, max(len(btxt) * 7 + 16, 62), 22, stroke=bcol, bg=bbg, sw=1.2, groups=g)
            self.text(x + 62, y - 8, btxt, size=10.5, color=bcol, font=3, groups=g)

    def hex_shard(self, cx, cy, r, label, stroke=C_VOLT, bg="#252E10", cracked=False):
        g = [self._next_id("grp_hex")]
        pts = [(cx + r * math.cos(math.radians(60 * i - 30)),
                cy + r * math.sin(math.radians(60 * i - 30))) for i in range(6)]
        self.polygon(pts, stroke=stroke, bg=bg, sw=1.8, groups=g)
        if cracked:
            self.polygon([(cx - r * 0.4, cy - r * 0.5), (cx + r * 0.1, cy), (cx - r * 0.2, cy + r * 0.55)],
                         stroke=C_CORAL, bg="transparent", sw=2.4, closed=False, groups=g)
        self.text(cx - len(label) * 3.8, cy - 8, label, size=11.5, color=stroke, font=3, groups=g)

    def vault_safe(self, x, y, label, sub="", accent=C_VOLT):
        g = [self._next_id("grp_vf")]
        self.rect(x, y, 104, 92, stroke=accent, bg=C_OBSIDIAN, sw=2.2, groups=g)
        self.rect(x + 10, y + 10, 84, 72, stroke=C_BORDER, bg=C_OLIVE, sw=1.2, groups=g)
        self.ellipse(x + 32, y + 26, 40, 40, stroke=accent, bg="#232B12", sw=2, groups=g)
        self.ellipse(x + 46, y + 40, 12, 12, stroke=C_PAPER, bg=accent, sw=1.5, groups=g)
        self.text(x, y + 100, label, size=13, color=C_PAPER, font=2, groups=g)
        if sub:
            self.text(x, y + 119, sub, size=10.5, color=C_MUTED, font=3, groups=g)

    def finder_folder(self, x, y, label, sub=""):
        g = [self._next_id("grp_fd")]
        self.polygon([
            (x, y + 10), (x + 38, y + 10), (x + 48, y + 22),
            (x + 112, y + 22), (x + 112, y + 84), (x, y + 84)
        ], stroke=C_VOLT, bg="#242C14", sw=1.8, groups=g)
        self.rect(x + 6, y + 32, 100, 46, stroke=C_BORDER, bg=C_OLIVE, sw=1.2, groups=g)
        self.text(x + 4, y + 92, label, size=13, color=C_PAPER, font=2, groups=g)
        if sub:
            self.text(x + 4, y + 111, sub, size=10.5, color=C_MUTED, font=3, groups=g)

    def save(self, path: Path):
        payload = {
            "type": "excalidraw",
            "version": 2,
            "source": "https://github.com/samarthmahendraneu/s3-hive",
            "elements": self.elements,
            "appState": {
                "gridSize": None,
                "viewBackgroundColor": C_DEEP,
            },
            "files": {},
        }
        path.write_text(json.dumps(payload, indent=2), encoding="utf-8")


# =============================================================================
# PART 2: MOTORSPORT-TELEMETRY VECTOR SVG RENDERER
# =============================================================================

SVG_DEFS = f"""
  <defs>
    <style>
      .t-title {{ font-family: "Space Grotesk", -apple-system, BlinkMacSystemFont, "Helvetica Neue", Arial, sans-serif; font-weight: 700; fill: {C_PAPER}; letter-spacing: -0.02em; }}
      .t-sub   {{ font-family: "JetBrains Mono", "SF Mono", Menlo, Consolas, monospace; font-weight: 400; fill: {C_MUTED}; }}
      .t-lbl   {{ font-family: "Space Grotesk", -apple-system, BlinkMacSystemFont, "Helvetica Neue", Arial, sans-serif; font-weight: 600; fill: {C_PAPER}; }}
      .t-mono  {{ font-family: "JetBrains Mono", "SF Mono", Menlo, Consolas, monospace; font-weight: 500; }}
      .t-pill  {{ font-family: "JetBrains Mono", "SF Mono", Menlo, Consolas, monospace; font-weight: 700; letter-spacing: 0.06em; }}
    </style>
    <filter id="cardShadow" x="-12%" y="-12%" width="128%" height="132%">
      <feDropShadow dx="0" dy="8" stdDeviation="10" flood-color="#000000" flood-opacity="0.45"/>
    </filter>
    <filter id="voltGlow" x="-30%" y="-30%" width="160%" height="160%">
      <feDropShadow dx="0" dy="0" stdDeviation="5" flood-color="{C_VOLT}" flood-opacity="0.32"/>
    </filter>
    <filter id="coralGlow" x="-30%" y="-30%" width="160%" height="160%">
      <feDropShadow dx="0" dy="0" stdDeviation="6" flood-color="{C_CORAL}" flood-opacity="0.42"/>
    </filter>
    <linearGradient id="gunmetalGrad" x1="0%" y1="0%" x2="0%" y2="100%">
      <stop offset="0%" stop-color="#5A6355"/>
      <stop offset="50%" stop-color="#3F463B"/>
      <stop offset="100%" stop-color="#282E25"/>
    </linearGradient>
    <linearGradient id="weatheredGrad" x1="0%" y1="0%" x2="100%" y2="100%">
      <stop offset="0%" stop-color="#5B3930"/>
      <stop offset="100%" stop-color="#2F1A16"/>
    </linearGradient>
    <linearGradient id="nasGrad" x1="0%" y1="0%" x2="100%" y2="100%">
      <stop offset="0%" stop-color="#3E4539"/>
      <stop offset="100%" stop-color="#1E231A"/>
    </linearGradient>
    <linearGradient id="screenGrad" x1="0%" y1="0%" x2="100%" y2="100%">
      <stop offset="0%" stop-color="#161B13"/>
      <stop offset="100%" stop-color="#0B0D09"/>
    </linearGradient>
    <linearGradient id="voltShard" x1="0%" y1="0%" x2="0%" y2="100%">
      <stop offset="0%" stop-color="#E6FF66"/>
      <stop offset="60%" stop-color="{C_VOLT}"/>
      <stop offset="100%" stop-color="#A8CE00"/>
    </linearGradient>
    <linearGradient id="oliveShard" x1="0%" y1="0%" x2="0%" y2="100%">
      <stop offset="0%" stop-color="#384222"/>
      <stop offset="100%" stop-color="#222818"/>
    </linearGradient>
    <linearGradient id="vaultShard" x1="0%" y1="0%" x2="0%" y2="100%">
      <stop offset="0%" stop-color="#293122"/>
      <stop offset="100%" stop-color="#12160F"/>
    </linearGradient>
    <linearGradient id="coralShard" x1="0%" y1="0%" x2="0%" y2="100%">
      <stop offset="0%" stop-color="#FF786B"/>
      <stop offset="60%" stop-color="{C_CORAL}"/>
      <stop offset="100%" stop-color="#B82217"/>
    </linearGradient>
    <marker id="arrVolt" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="6.5" markerHeight="6.5" orient="auto-start-reverse">
      <path d="M 0 1.2 L 9 5 L 0 8.8 z" fill="{C_VOLT}"/>
    </marker>
    <marker id="arrOlive" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="6.5" markerHeight="6.5" orient="auto-start-reverse">
      <path d="M 0 1.2 L 9 5 L 0 8.8 z" fill="{C_OLIVE_LIME}"/>
    </marker>
    <marker id="arrPaper" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="6.5" markerHeight="6.5" orient="auto-start-reverse">
      <path d="M 0 1.2 L 9 5 L 0 8.8 z" fill="{C_PAPER}"/>
    </marker>
    <marker id="arrCoral" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="6.5" markerHeight="6.5" orient="auto-start-reverse">
      <path d="M 0 1.2 L 9 5 L 0 8.8 z" fill="{C_CORAL}"/>
    </marker>
    <marker id="arrMuted" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="6.5" markerHeight="6.5" orient="auto-start-reverse">
      <path d="M 0 1.2 L 9 5 L 0 8.8 z" fill="{C_MUTED}"/>
    </marker>
  </defs>
"""


class RichSvg:
    def __init__(self, width=1240, height=700, title="", subtitle=""):
        self.w = width
        self.h = height
        self.title = title
        self.subtitle = subtitle
        self.parts = []
        # Deep tactical dark-olive canvas
        self.parts.append(f'<rect x="0" y="0" width="{width}" height="{height}" rx="18" fill="{C_DEEP}" stroke="{C_BORDER}" stroke-width="1.5"/>')
        # Subtle organic topographic contour curves
        self.parts.append(f'<g opacity="0.55" fill="none" stroke="#262E20" stroke-width="1.2">')
        self.parts.append(f'<path d="M -60 140 C 180 40, 420 220, 680 120 C 920 30, 1080 190, {width+80} 110"/>')
        self.parts.append(f'<path d="M -60 280 C 210 180, 460 360, 740 250 C 980 160, 1110 310, {width+80} 230"/>')
        self.parts.append(f'<path d="M -60 440 C 240 330, 500 510, 790 400 C 1020 310, 1130 460, {width+80} 390"/>')
        self.parts.append(f'<path d="M -60 590 C 260 500, 540 650, 840 550 C 1060 470, 1150 610, {width+80} 540"/>')
        self.parts.append('</g>')

        if title:
            self.parts.append(f'<rect x="20" y="16" width="{width - 40}" height="64" rx="12" fill="{C_OLIVE}" stroke="{C_BORDER}" stroke-width="1.2"/>')
            self.parts.append(f'<rect x="20" y="16" width="5" height="64" rx="2.5" fill="{C_VOLT}"/>')
            self.parts.append(f'<text x="40" y="43" class="t-title" font-size="22">{esc_xml(title)}</text>')
            self.parts.append(f'<text x="40" y="64" class="t-sub" font-size="11.5">{esc_xml(subtitle)}</text>')

    def add(self, raw: str):
        self.parts.append(raw)

    def zone_box(self, x, y, w, h, title, color=C_VOLT, bg=C_OLIVE, dashed=True):
        dash = ' stroke-dasharray="6,5"' if dashed else ''
        self.add(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="14" fill="{bg}" fill-opacity="0.72" stroke="{color}" stroke-opacity="0.32" stroke-width="1.3"{dash}/>')
        self.add(f'<text x="{x+14}" y="{y+22}" class="t-pill" font-size="10.2" fill="{color}">{esc_xml(title.upper())}</text>')

    def pill(self, x, y, text, color=C_VOLT, bg="#252E10", w=None):
        pw = w if w else max(len(text) * 6.8 + 18, 56)
        self.add(f'<rect x="{x}" y="{y}" width="{pw}" height="21" rx="6" fill="{bg}" stroke="{color}" stroke-opacity="0.55" stroke-width="1"/>')
        self.add(f'<text x="{x + pw/2}" y="{y + 14.5}" text-anchor="middle" class="t-pill" font-size="9.8" fill="{color}">{esc_xml(text)}</text>')

    def macbook(self, x, y, label, sub="", accent=C_VOLT, badge=None, weathered=False, sleeping=False):
        body_grad = "url(#weatheredGrad)" if weathered else "url(#gunmetalGrad)"
        stroke_c = C_CORAL if weathered else "#7C8575"
        screen_fill = "#241614" if weathered else "url(#screenGrad)"
        s = [f'<g transform="translate({x},{y})" filter="url(#cardShadow)">']
        s.append(f'<rect x="12" y="0" width="126" height="82" rx="8" fill="{body_grad}" stroke="{stroke_c}" stroke-width="1.4"/>')
        s.append(f'<rect x="18" y="6" width="114" height="69" rx="4" fill="{screen_fill}"/>')
        s.append('<rect x="65" y="6" width="20" height="4" rx="2" fill="#070806"/>')
        if sleeping:
            s.append(f'<text x="75" y="45" text-anchor="middle" class="t-mono" font-size="13" fill="{C_MUTED}">z Z z</text>')
        else:
            s.append(f'<rect x="24" y="15" width="26" height="53" rx="3" fill="{C_OLIVE}" stroke="{C_BORDER}" stroke-width="0.8"/>')
            s.append(f'<rect x="55" y="15" width="71" height="20" rx="3" fill="{accent}" fill-opacity="0.22" stroke="{accent}" stroke-opacity="0.55" stroke-width="0.8"/>')
            s.append(f'<rect x="55" y="39" width="33" height="29" rx="3" fill="{C_OLIVE}"/>')
            s.append(f'<rect x="93" y="39" width="33" height="29" rx="3" fill="{C_OLIVE}"/>')
            s.append(f'<circle cx="31" cy="24" r="2.3" fill="{C_VOLT}"/>')
            s.append(f'<circle cx="31" cy="34" r="2.3" fill="{C_OLIVE_LIME}"/>')
            s.append(f'<circle cx="31" cy="44" r="2.3" fill="{C_PAPER}"/>')
        s.append(f'<polygon points="10,83 140,83 154,104 -4,104" fill="{body_grad}" stroke="{stroke_c}" stroke-width="1.4" stroke-linejoin="round"/>')
        s.append(f'<polygon points="20,86 130,86 136,95 14,95" fill="{C_OBSIDIAN}"/>')
        s.append('<rect x="60" y="97" width="30" height="5" rx="1.5" fill="#5A6355"/>')
        s.append(f'<rect x="-4" y="104" width="158" height="3.5" rx="1.8" fill="{stroke_c}"/>')
        s.append('</g>')
        self.add("\n".join(s))
        self.add(f'<text x="{x+75}" y="{y+124}" text-anchor="middle" class="t-lbl" font-size="12.5">{esc_xml(label)}</text>')
        if sub:
            self.add(f'<text x="{x+75}" y="{y+140}" text-anchor="middle" class="t-mono" font-size="10.2" fill="{C_MUTED}">{esc_xml(sub)}</text>')
        if badge:
            self.pill(x + 74, y - 13, badge[0], badge[1], badge[2])

    def mac_studio(self, x, y, label, sub="", badge=None):
        s = [f'<g transform="translate({x},{y})" filter="url(#cardShadow)">']
        s.append('<polygon points="14,0 116,0 130,18 0,18" fill="#5E6759" stroke="#899382" stroke-width="1.3" stroke-linejoin="round"/>')
        s.append('<rect x="0" y="18" width="130" height="56" rx="9" fill="url(#gunmetalGrad)" stroke="#7C8575" stroke-width="1.4"/>')
        s.append(f'<line x1="8" y1="20" x2="122" y2="20" stroke="{C_PAPER}" stroke-opacity="0.35" stroke-width="1.1"/>')
        s.append(f'<rect x="18" y="45" width="12" height="4.5" rx="2" fill="{C_OBSIDIAN}"/>')
        s.append(f'<rect x="36" y="45" width="12" height="4.5" rx="2" fill="{C_OBSIDIAN}"/>')
        s.append(f'<rect x="56" y="44.5" width="22" height="5.5" rx="1.5" fill="{C_OBSIDIAN}"/>')
        s.append(f'<circle cx="110" cy="56" r="3.5" fill="{C_VOLT}" filter="url(#voltGlow)"/>')
        s.append(f'<circle cx="110" cy="56" r="6.5" fill="{C_VOLT}" fill-opacity="0.22"/>')
        s.append(f'<rect x="14" y="74" width="102" height="8" rx="3" fill="{C_OBSIDIAN}"/>')
        s.append('</g>')
        self.add("\n".join(s))
        self.add(f'<text x="{x+65}" y="{y+99}" text-anchor="middle" class="t-lbl" font-size="12.5">{esc_xml(label)}</text>')
        if sub:
            self.add(f'<text x="{x+65}" y="{y+115}" text-anchor="middle" class="t-mono" font-size="10.2" fill="{C_MUTED}">{esc_xml(sub)}</text>')
        if badge:
            self.pill(x + 54, y - 14, badge[0], badge[1], badge[2])

    def nas_tower(self, x, y, label, sub="", fault_bay=None, badge=None):
        s = [f'<g transform="translate({x},{y})" filter="url(#cardShadow)">']
        s.append('<polygon points="10,-10 124,-10 116,0 0,0" fill="#4A5244" stroke="#6E7766" stroke-width="1.1" stroke-linejoin="round"/>')
        s.append(f'<polygon points="116,0 124,-10 124,96 116,106" fill="{C_OBSIDIAN}" stroke="#6E7766" stroke-width="1.1" stroke-linejoin="round"/>')
        s.append('<rect x="0" y="0" width="116" height="106" rx="7" fill="url(#nasGrad)" stroke="#747E6D" stroke-width="1.4"/>')
        for i in range(4):
            by = 10 + i * 22
            fault = (fault_bay == i)
            bfill = C_CORAL_BG if fault else C_OBSIDIAN
            bstr = C_CORAL if fault else "#4A5244"
            led = C_CORAL if fault else C_VOLT
            flt = "url(#coralGlow)" if fault else "url(#voltGlow)"
            s.append(f'<rect x="10" y="{by}" width="78" height="16" rx="3" fill="{bfill}" stroke="{bstr}" stroke-width="1.2"/>')
            s.append(f'<rect x="16" y="{by+5}" width="24" height="6" rx="1.5" fill="#2A3125"/>')
            for d in range(4):
                s.append(f'<circle cx="{52 + d*7}" cy="{by+8}" r="1.2" fill="#4E5847"/>')
            s.append(f'<circle cx="100" cy="{by+8}" r="3.4" fill="{led}" filter="{flt}"/>')
            s.append(f'<circle cx="100" cy="{by+8}" r="6.5" fill="{led}" fill-opacity="0.22"/>')
        s.append('</g>')
        self.add("\n".join(s))
        self.add(f'<text x="{x+60}" y="{y+123}" text-anchor="middle" class="t-lbl" font-size="12.5">{esc_xml(label)}</text>')
        if sub:
            self.add(f'<text x="{x+60}" y="{y+139}" text-anchor="middle" class="t-mono" font-size="10.2" fill="{C_MUTED}">{esc_xml(sub)}</text>')
        if badge:
            self.pill(x + 38, y - 24, badge[0], badge[1], badge[2])

    def iphone(self, x, y, label, sub="", badge=None):
        s = [f'<g transform="translate({x},{y})" filter="url(#cardShadow)">']
        s.append('<rect x="0" y="0" width="54" height="100" rx="12" fill="#2A3026" stroke="#7C8575" stroke-width="1.6"/>')
        s.append(f'<rect x="4" y="4" width="46" height="92" rx="9" fill="{C_OBSIDIAN}"/>')
        s.append('<rect x="18" y="8" width="18" height="4.5" rx="2.2" fill="#23291F"/>')
        s.append(f'<rect x="8" y="18" width="38" height="16" rx="4" fill="{C_VOLT}" fill-opacity="0.18" stroke="{C_VOLT}" stroke-opacity="0.55" stroke-width="0.8"/>')
        s.append(f'<rect x="12" y="24" width="22" height="4" rx="2" fill="{C_VOLT}"/>')
        s.append(f'<rect x="8" y="38" width="38" height="14" rx="4" fill="{C_OLIVE}" stroke="{C_BORDER}" stroke-width="0.9"/>')
        s.append(f'<rect x="8" y="56" width="38" height="14" rx="4" fill="{C_OLIVE}" stroke="{C_BORDER}" stroke-width="0.9"/>')
        s.append(f'<rect x="8" y="74" width="38" height="12" rx="4" fill="#252E10"/>')
        s.append(f'<rect x="17" y="90" width="20" height="2.5" rx="1.2" fill="{C_DIM}"/>')
        s.append('</g>')
        self.add("\n".join(s))
        self.add(f'<text x="{x+27}" y="{y+117}" text-anchor="middle" class="t-lbl" font-size="12">{esc_xml(label)}</text>')
        if sub:
            self.add(f'<text x="{x+27}" y="{y+133}" text-anchor="middle" class="t-mono" font-size="9.8" fill="{C_MUTED}">{esc_xml(sub)}</text>')
        if badge:
            self.pill(x - 16, y - 16, badge[0], badge[1], badge[2])

    def cloud_witness(self, x, y, label, sub="", badge=None):
        s = [f'<g transform="translate({x},{y})" filter="url(#cardShadow)">']
        # Architectural dark smoked-glass monolith cloud vault (replaces yellow cartoon cloud)
        s.append(f'<path d="M 30 74 C 12 74 4 63 4 50 C 4 38 14 28 26 27 C 31 12 47 4 66 4 C 87 4 104 15 108 32 C 122 33 134 43 134 55 C 134 67 123 74 108 74 Z" fill="{C_OLIVE}" stroke="{C_OLIVE_LIME}" stroke-width="1.6"/>')
        s.append(f'<rect x="42" y="25" width="54" height="40" rx="7" fill="{C_OBSIDIAN}" stroke="{C_VOLT}" stroke-width="1.4"/>')
        s.append(f'<path d="M 61 42 V 36 A 8 8 0 0 1 77 36 V 42" fill="none" stroke="{C_VOLT}" stroke-width="2.2" stroke-linecap="round"/>')
        s.append(f'<rect x="57" y="42" width="24" height="17" rx="4" fill="url(#voltShard)" stroke="{C_VOLT_DARK}" stroke-width="1.1"/>')
        s.append(f'<circle cx="69" cy="50" r="2.2" fill="{C_OBSIDIAN}"/>')
        s.append('</g>')
        self.add("\n".join(s))
        self.add(f'<text x="{x+69}" y="{y+93}" text-anchor="middle" class="t-lbl" font-size="12.5">{esc_xml(label)}</text>')
        if sub:
            self.add(f'<text x="{x+69}" y="{y+109}" text-anchor="middle" class="t-mono" font-size="10.2" fill="{C_OLIVE_LIME}">{esc_xml(sub)}</text>')
        if badge:
            self.pill(x + 22, y - 16, badge[0], badge[1], badge[2])

    def hex_shard(self, cx, cy, r, label, kind="volt", cracked=False):
        fills = {
            "volt":   ("url(#voltShard)", C_VOLT, C_VOLT_DARK, "url(#voltGlow)"),
            "amber":  ("url(#voltShard)", C_VOLT, C_VOLT_DARK, "url(#voltGlow)"),
            "olive":  ("url(#oliveShard)", C_OLIVE_LIME, C_PAPER, ""),
            "blue":   ("url(#oliveShard)", C_OLIVE_LIME, C_PAPER, ""),
            "violet": ("url(#vaultShard)", C_VOLT, C_VOLT, "url(#voltGlow)"),
            "green":  ("url(#voltShard)", C_VOLT, C_VOLT_DARK, "url(#voltGlow)"),
            "red":    ("url(#coralShard)", C_CORAL, C_PAPER, "url(#coralGlow)"),
        }
        fill, st, txt, flt = fills.get(kind, fills["volt"])
        pts = " ".join(f"{cx + r*math.cos(math.radians(60*i-30)):.1f},{cy + r*math.sin(math.radians(60*i-30)):.1f}" for i in range(6))
        inner = " ".join(f"{cx + r*0.74*math.cos(math.radians(60*i-30)):.1f},{cy + r*0.74*math.sin(math.radians(60*i-30)):.1f}" for i in range(6))
        flt_attr = f' filter="{flt}"' if flt else ''
        self.add(f'<g{flt_attr}><polygon points="{pts}" fill="{fill}" stroke="{st}" stroke-width="1.6"/>'
                 f'<polygon points="{inner}" fill="none" stroke="{C_PAPER}" stroke-opacity="0.28" stroke-width="0.9"/></g>')
        if cracked:
            self.add(f'<polyline points="{cx-r*0.35:.1f},{cy-r*0.55:.1f} {cx+r*0.1:.1f},{cy-r*0.05:.1f} {cx-r*0.15:.1f},{cy+r*0.55:.1f}" fill="none" stroke="{C_PAPER}" stroke-width="2.2" stroke-linecap="round"/>')
            self.add(f'<circle cx="{cx}" cy="{cy}" r="{r+7}" fill="none" stroke="{C_CORAL}" stroke-width="1.8" stroke-dasharray="4,3"/>')
        self.add(f'<text x="{cx}" y="{cy+4}" text-anchor="middle" class="t-mono" font-size="10.2" font-weight="700" fill="{txt}">{esc_xml(label)}</text>')

    def vault_safe(self, x, y, label, sub="", accent=C_VOLT):
        s = [f'<g transform="translate({x},{y})" filter="url(#cardShadow)">']
        s.append(f'<rect x="0" y="0" width="96" height="88" rx="14" fill="{C_OBSIDIAN}" stroke="{accent}" stroke-width="1.8"/>')
        s.append(f'<rect x="9" y="9" width="78" height="70" rx="9" fill="{C_OLIVE}" stroke="{C_BORDER}" stroke-width="1.2"/>')
        s.append('<rect x="-3" y="18" width="6" height="14" rx="2" fill="#6E7766"/>')
        s.append('<rect x="-3" y="56" width="6" height="14" rx="2" fill="#6E7766"/>')
        s.append(f'<circle cx="48" cy="44" r="22" fill="{C_DEEP}" stroke="{accent}" stroke-width="2" filter="url(#voltGlow)"/>')
        for a in range(0, 360, 45):
            rx = 48 + 15 * math.cos(math.radians(a))
            ry = 44 + 15 * math.sin(math.radians(a))
            s.append(f'<line x1="48" y1="44" x2="{rx:.1f}" y2="{ry:.1f}" stroke="{C_OLIVE_LIME}" stroke-width="1.3"/>')
        s.append(f'<circle cx="48" cy="44" r="7.5" fill="{accent}"/>')
        s.append('</g>')
        self.add("\n".join(s))
        self.add(f'<text x="{x+48}" y="{y+106}" text-anchor="middle" class="t-lbl" font-size="12.5">{esc_xml(label)}</text>')
        if sub:
            self.add(f'<text x="{x+48}" y="{y+122}" text-anchor="middle" class="t-mono" font-size="9.8" fill="{C_MUTED}">{esc_xml(sub)}</text>')

    def finder_folder(self, x, y, label, sub="", accent=C_VOLT):
        s = [f'<g transform="translate({x},{y})" filter="url(#cardShadow)">']
        s.append(f'<path d="M 4 14 Q 4 4 14 4 H 42 L 54 16 H 102 Q 112 16 112 26 V 76 Q 112 86 102 86 H 14 Q 4 86 4 76 Z" fill="#252E14" stroke="{accent}" stroke-width="1.6"/>')
        s.append(f'<rect x="6" y="26" width="104" height="58" rx="8" fill="{C_OLIVE}" stroke="{C_BORDER}" stroke-width="1.1"/>')
        s.append(f'<rect x="18" y="38" width="44" height="6" rx="3" fill="{accent}"/>')
        s.append(f'<rect x="18" y="50" width="76" height="5" rx="2.5" fill="#46503F"/>')
        s.append(f'<rect x="18" y="61" width="60" height="5" rx="2.5" fill="#46503F"/>')
        s.append('</g>')
        self.add("\n".join(s))
        self.add(f'<text x="{x+58}" y="{y+104}" text-anchor="middle" class="t-lbl" font-size="12.5">{esc_xml(label)}</text>')
        if sub:
            self.add(f'<text x="{x+58}" y="{y+120}" text-anchor="middle" class="t-mono" font-size="10.2" fill="{C_MUTED}">{esc_xml(sub)}</text>')

    def card(self, x, y, w, h, title, lines, accent=C_VOLT, bg=C_OBSIDIAN):
        self.add(f'<g filter="url(#cardShadow)">'
                 f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="12" fill="{bg}" stroke="{C_BORDER}" stroke-width="1.2"/>'
                 f'<rect x="{x}" y="{y}" width="{w}" height="3.5" rx="1.8" fill="{accent}"/></g>')
        self.add(f'<text x="{x+14}" y="{y+25}" class="t-lbl" font-size="12.2" fill="{accent}">{esc_xml(title)}</text>')
        for i, ln in enumerate(lines):
            self.add(f'<text x="{x+14}" y="{y+45 + i*17}" class="t-mono" font-size="9.9" fill="{C_PAPER}" fill-opacity="0.88">{esc_xml(ln)}</text>')

    def arrow(self, d_path, color=C_VOLT, marker="arrVolt", sw=2.1, dashed=False,
              both=False, label=None, lx=0, ly=0):
        dash = ' stroke-dasharray="6,4"' if dashed else ''
        mstart = f' marker-start="url(#{marker})"' if both else ''
        self.add(f'<path d="{d_path}" fill="none" stroke="{color}" stroke-width="{sw}"{dash}{mstart} marker-end="url(#{marker})" stroke-linecap="round"/>')
        if label:
            pw = max(len(label) * 6.3 + 16, 52)
            self.add(f'<rect x="{lx - pw/2:.1f}" y="{ly - 13:.1f}" width="{pw:.1f}" height="20" rx="6" fill="{C_OBSIDIAN}" stroke="{color}" stroke-opacity="0.55" stroke-width="1"/>')
            self.add(f'<text x="{lx:.1f}" y="{ly+1:.1f}" text-anchor="middle" class="t-mono" font-size="9.8" fill="{color}">{esc_xml(label)}</text>')

    def save(self, path: Path):
        out = (
            f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {self.w} {self.h}" '
            f'width="{self.w}" height="{self.h}" role="img" aria-labelledby="title description">\n'
            f'<title id="title">{esc_xml(self.title)}</title>\n'
            f'<desc id="description">{esc_xml(self.subtitle)}</desc>\n'
            f'{SVG_DEFS}\n' + "\n".join(self.parts) + "\n</svg>\n"
        )
        path.write_text(out, encoding="utf-8")


# =============================================================================
# BUILD ALL 8 EXCALIDRAW + VECTOR SVG DIAGRAMS
# =============================================================================

def build_01_system_architecture():
    title = "01 // S3-HIVE BIO-DISTRIBUTED HARDWARE MESH"
    sub = "Stateless S3 REST + iroh QUIC v2 P2P + Device-Aware RS(k,m) across Real Personal Hardware & Offsite Cloud Witness"

    ex = ExcalidrawDoc("01-system-architecture", 1280, 740)
    ex.title_banner(title, sub)
    ex.rect(36, 118, 250, 580, stroke=C_OLIVE_LIME, bg=C_OLIVE, sw=1.5, ss="dashed")
    ex.text(52, 130, "CLIENTS & INTERFACES", size=12, color=C_VOLT, font=3)
    ex.macbook(72, 170, "Rust GPUI Desktop", "Metal / Vulkan / DX11", accent=C_VOLT, badge=("60FPS GPU", C_VOLT, "#252E10"))
    ex.iphone(128, 355, "iOS & Android Apps", "Embedded Rust Core")
    ex.rect(58, 535, 206, 130, stroke=C_BORDER, bg=C_OBSIDIAN, sw=1.5)
    ex.text(72, 548, "Drop-In S3 Clients", size=13, color=C_VOLT, font=2)
    ex.text(72, 574, "• aws s3 (SigV4 Auth)\n• restic encrypted backup\n• rclone mount / sync\n• HTTP Range 206 seek", size=11, color=C_MUTED, font=3)

    ex.rect(340, 155, 236, 510, stroke=C_VOLT, bg=C_OLIVE, sw=1.6)
    ex.text(358, 170, "S3-HIVE LOCAL ENGINE", size=12, color=C_VOLT, font=3)
    for i, (nm, desc, col) in enumerate([
        ("S3 REST XML + SigV4", "Put/Get/Range/Multipart", C_VOLT),
        ("AEAD + 3 Privacy Lanes", "AES-256-GCM · Argon2id", C_VOLT),
        ("Striped RS(6,4) Engine", "4 MiB stripes · GF(2^8)", C_OLIVE_LIME),
        ("ACID redb + HLC CRDT", "catalog.redb · L1 Cache", C_OLIVE_LIME),
        ("AI Cortex + Immune", "UCB1 Bandit · Quarantine", C_CORAL),
        ("iroh QUIC v2 + LPD", "SH\\x02\\x00 postcard MAC", C_PAPER),
    ]):
        ry = 204 + i * 74
        ex.rect(356, ry, 204, 60, stroke=C_BORDER, bg=C_OBSIDIAN, sw=1.3)
        ex.text(368, ry + 10, nm, size=12.5, color=col, font=2)
        ex.text(368, ry + 32, desc, size=10.5, color=C_MUTED, font=3)

    ex.rect(632, 118, 614, 580, stroke=C_OLIVE_LIME, bg=C_OLIVE, sw=1.5, ss="dashed")
    ex.text(650, 130, "HETEROGENEOUS STORAGE COLONY (MULTI-ZONE)", size=12, color=C_VOLT, font=3)
    ex.mac_studio(680, 175, "Mac Studio (Zone A)", "100% weight · AC Power", badge=("PRIME", C_VOLT, "#252E10"))
    ex.nas_tower(980, 165, "Linux NAS (Zone B)", "96% weight · 4x NVMe", badge=("24/7 LAN", C_VOLT, "#252E10"))
    ex.macbook(672, 370, "MacBook Pro (Zone C)", "92% weight · 0.2 yrs", accent=C_OLIVE_LIME, badge=("YOUTH TARGET", C_OLIVE_LIME, "#242C14"))
    ex.cloud_witness(975, 395, "Cloud Witness (Offsite)", "B2 / R2 / S3 · .shard only", badge=("ZERO-KNOWLEDGE", C_OLIVE_LIME, "#242C14"))
    for i, lbl in enumerate(["D0", "D1", "D2", "D3", "D4", "D5", "P0", "P1", "P2", "P3"]):
        is_p = lbl.startswith("P")
        ex.hex_shard(690 + i * 54, 625, 21, lbl, stroke=C_OLIVE_LIME if is_p else C_VOLT, bg="#222818" if is_p else "#2C380C")
    ex.text(668, 660, "Content-addressed BLAKE3 shards · Any 6 of 10 reconstruct 100% of bytes", size=11.5, color=C_MUTED, font=3)
    ex.arrow([(232, 230), (340, 235)], stroke=C_VOLT, label="HTTP / GPUI")
    ex.arrow([(196, 405), (340, 350)], stroke=C_OLIVE_LIME, label="QUIC / LAN")
    ex.arrow([(264, 595), (340, 560)], stroke=C_PAPER, label="SigV4 XML")
    ex.arrow([(576, 260), (676, 225)], stroke=C_VOLT, label="LAN /_peer")
    ex.arrow([(576, 360), (976, 230)], stroke=C_VOLT, label="iroh QUIC")
    ex.arrow([(576, 440), (670, 440)], stroke=C_OLIVE_LIME, label="QUIC v2")
    ex.arrow([(576, 520), (972, 455)], stroke=C_OLIVE_LIME, ss="dashed", label="SigV4 Parity")
    ex.save(DIAG_DIR / "01-system-architecture.excalidraw")

    svg = RichSvg(1240, 700, title, sub)
    svg.zone_box(24, 98, 250, 578, "Clients & Native Apps", C_VOLT, C_OLIVE)
    svg.macbook(74, 148, "Rust GPUI Desktop", "macOS · Linux · Windows", accent=C_VOLT, badge=("60FPS GPU", C_VOLT, "#252E10"))
    svg.iphone(122, 330, "iOS & Android", "Embedded Rust Core", badge=("QR LINK", C_OLIVE_LIME, "#242C14"))
    svg.card(42, 496, 214, 158, "Drop-In S3 Clients", [
        "• AWS CLI v2 (SigV4)",
        "• Restic snapshots",
        "• Rclone mount/sync",
        "• HTTP Range 206 seek",
        "• Presigned URLs",
    ], accent=C_PAPER)

    svg.zone_box(316, 98, 256, 578, "Local S3-Hive Engine", C_VOLT, C_OLIVE, dashed=False)
    layers = [
        ("S3 REST XML & SigV4 Auth", "Buckets, Multipart, Range 206", C_VOLT),
        ("AEAD + 3 Privacy Lanes", "AES-256-GCM · Argon2id · Sealed", C_VOLT),
        ("4 MiB Striped RS(6,4)", "GF(2⁸) Reed-Solomon · BLAKE3", C_OLIVE_LIME),
        ("ACID redb + L1 Hot Cache", "catalog.redb · HLC CRDT merge", C_OLIVE_LIME),
        ("AI Cortex + Immune", "UCB1 Bandit · Byzantine Cage", C_CORAL),
        ("iroh QUIC v2 & Folder Sync", "SH\\x02\\x00 postcard · 3-way sync", C_PAPER),
    ]
    for i, (lt, ls, col) in enumerate(layers):
        svg.card(334, 138 + i * 87, 220, 74, lt, [ls], accent=col)

    svg.zone_box(616, 98, 600, 578, "Decentralized Storage Colony (Real Multi-Zone Hardware)", C_OLIVE_LIME, C_OLIVE)
    svg.mac_studio(676, 154, "Mac Studio · Zone A", "weight 1.00 · AC · 1.8ms", badge=("PRIME", C_VOLT, "#252E10"))
    svg.nas_tower(978, 146, "4-Bay Linux NAS · Zone B", "weight 0.96 · 4×NVMe", badge=("24/7 LAN", C_VOLT, "#252E10"))
    svg.macbook(666, 344, "MacBook Pro M4 · Zone C", "weight 0.92 · 0.2 yrs", accent=C_OLIVE_LIME, badge=("YOUTH TARGET", C_OLIVE_LIME, "#242C14"))
    svg.cloud_witness(968, 368, "S3 Cloud Witness · Offsite", "B2 / R2 / S3 · .shard only", badge=("ZERO-KNOWLEDGE", C_OLIVE_LIME, "#242C14"))

    for i, lbl in enumerate(["D0", "D1", "D2", "D3", "D4", "D5", "P0", "P1", "P2", "P3"]):
        svg.hex_shard(668 + i * 55, 594, 21, lbl, kind="olive" if lbl.startswith("P") else "volt")
    svg.add(f'<text x="916" y="644" text-anchor="middle" class="t-mono" font-size="10.2" fill="{C_MUTED}">RS(6,4) over GF(2⁸): 6 Data (Volt) + 4 Parity (Olive) · survives ANY 4 simultaneous losses</text>')

    svg.arrow("M 232 204 C 276 204, 280 182, 330 182", C_VOLT, "arrVolt", label="GPUI / Web", lx=284, ly=172)
    svg.arrow("M 182 378 C 254 378, 276 266, 330 266", C_OLIVE_LIME, "arrOlive", label="Mobile P2P", lx=272, ly=326)
    svg.arrow("M 258 574 C 292 574, 294 210, 330 210", C_PAPER, "arrPaper", label="SigV4", lx=294, ly=478)
    svg.arrow("M 556 186 C 612 186, 622 194, 670 194", C_VOLT, "arrVolt", label="LAN /_peer", lx=612, ly=174)
    svg.arrow("M 556 352 C 745 344, 855 248, 972 214", C_VOLT, "arrVolt", label="iroh QUIC v2", lx=876, ly=294)
    svg.arrow("M 556 440 C 606 440, 616 408, 660 408", C_OLIVE_LIME, "arrOlive", label="X-Hive-Auth", lx=610, ly=450)
    svg.arrow("M 556 534 C 720 554, 882 512, 964 426", C_OLIVE_LIME, "arrOlive", dashed=True, label="AWS SigV4 Parity", lx=808, ly=532)
    svg.save(DIAG_DIR / "01-system-architecture.svg")


def build_02_striped_reed_solomon():
    title = "02 // 4 MIB STRIPED REED-SOLOMON RS(6,4) & O(1) RANGE SEEKING"
    sub = "Independent AEAD-encrypted stripes enable instant HTTP 206 video seeking without buffering multi-GB objects"

    ex = ExcalidrawDoc("02-striped-reed-solomon", 1280, 720)
    ex.title_banner(title, sub)
    ex.rect(40, 140, 210, 440, stroke=C_BORDER, bg=C_OLIVE, sw=1.5)
    ex.text(58, 154, "4K Video Object (16 MiB)", size=13, color=C_VOLT, font=2)
    for i in range(4):
        sy = 192 + i * 90
        act = (i == 2)
        ex.rect(56, sy, 178, 74, stroke=C_VOLT if act else C_BORDER, bg="#252E10" if act else C_OBSIDIAN, sw=2 if act else 1.2)
        ex.text(68, sy + 12, f"Stripe #{i} (4 MiB)", size=12.5, color=C_VOLT if act else C_PAPER, font=2)
        ex.text(68, sy + 36, f"bytes {i*4}..{(i+1)*4} MiB", size=10.5, color=C_MUTED, font=3)
    ex.rect(310, 240, 240, 170, stroke=C_VOLT, bg=C_OLIVE, sw=1.6)
    ex.text(326, 258, "AES-256-GCM AEAD", size=13, color=C_VOLT, font=2)
    ex.text(326, 286, "Random 96-bit Nonce\nAAD = {bucket}/{key}/\n  {version_id}#s=2", size=10.5, color=C_PAPER, font=3)
    ex.rect(310, 450, 240, 120, stroke=C_OLIVE_LIME, bg=C_OLIVE, sw=1.6)
    ex.text(326, 466, "GF(2^8) Vandermonde", size=13, color=C_OLIVE_LIME, font=2)
    ex.text(326, 494, "6 Data + 4 Parity Shards\nBLAKE3-256 Content Hash\nSurvives any 4 losses", size=10.5, color=C_MUTED, font=3)
    for i in range(6):
        ex.hex_shard(660 + (i % 3) * 76, 210 + (i // 3) * 86, 26, f"D{i}", stroke=C_VOLT, bg="#252E10")
    for i in range(4):
        ex.hex_shard(685 + (i % 2) * 90, 430 + (i // 2) * 86, 26, f"P{i}", stroke=C_OLIVE_LIME, bg="#222818")
    ex.mac_studio(980, 145, "Zone A · Mac Studio", "holds D0, D3")
    ex.nas_tower(985, 315, "Zone B · Home NAS", "holds D1, D4, P0")
    ex.cloud_witness(975, 515, "Offsite Cloud Witness", "holds P2, P3 only")
    ex.arrow([(234, 405), (310, 325)], stroke=C_VOLT, label="Stripe #2 only")
    ex.arrow([(430, 410), (430, 450)], stroke=C_OLIVE_LIME, label="Ciphertext")
    ex.arrow([(550, 490), (620, 310)], stroke=C_VOLT, label="RS(6,4)")
    ex.arrow([(845, 245), (975, 200)], stroke=C_VOLT, label="HRW Zone A")
    ex.arrow([(845, 340), (980, 365)], stroke=C_VOLT, label="HRW Zone B")
    ex.arrow([(810, 515), (970, 550)], stroke=C_OLIVE_LIME, ss="dashed", label="SigV4 Offsite")
    ex.save(DIAG_DIR / "02-striped-reed-solomon.excalidraw")

    svg = RichSvg(1240, 680, title, sub)
    svg.zone_box(24, 96, 244, 488, "1. Input Object (16 MiB)", C_OLIVE_LIME, C_OLIVE)
    for i in range(4):
        sy = 138 + i * 106
        act = (i == 2)
        bg = "#202A0F" if act else C_OBSIDIAN
        ac = C_VOLT if act else C_DIM
        svg.card(40, sy, 212, 90, f"Stripe #{i} · 4 MiB" + (" ◀ SEEK" if act else ""), [
            f"Offset: {i*4} MiB → {(i+1)*4} MiB",
            "Independent nonce + RS(6,4)",
            "Skipped on seek" if not act else "Fetched on Range 9..11 MiB",
        ], accent=ac, bg=bg)

    svg.zone_box(306, 96, 268, 488, "2. Encrypt Before Sharding", C_VOLT, C_OLIVE)
    svg.vault_safe(392, 148, "AES-256-GCM AEAD", "Per-stripe 96-bit CSPRNG nonce")
    svg.card(324, 292, 232, 118, "Authenticated AAD Binding", [
        "{bucket}/{key}/{version_id}",
        "  #s={stripe_index}",
        "Prevents stripe swapping,",
        "replay & cross-key splicing",
    ], accent=C_VOLT)
    svg.card(324, 434, 232, 130, "Vandermonde Matrix GF(2⁸)", [
        "Irreducible poly: x⁸+x⁴+x³+x²+1",
        "k = 6 data · m = 4 parity",
        "Pad to k-multiple, compute",
        "BLAKE3-256 hash per shard",
    ], accent=C_OLIVE_LIME)

    svg.zone_box(612, 96, 260, 488, "3. 10 Content-Addressed Shards", C_OLIVE_LIME, C_OLIVE)
    svg.add(f'<text x="742" y="146" text-anchor="middle" class="t-pill" font-size="10.2" fill="{C_VOLT}">6 DATA SHARDS (D0..D5)</text>')
    for i in range(6):
        svg.hex_shard(668 + (i % 3) * 74, 198 + (i // 3) * 76, 25, f"D{i}", kind="volt")
    svg.add(f'<text x="742" y="366" text-anchor="middle" class="t-pill" font-size="10.2" fill="{C_OLIVE_LIME}">4 PARITY SHARDS (P0..P3)</text>')
    for i in range(4):
        svg.hex_shard(696 + (i % 2) * 92, 418 + (i // 2) * 76, 25, f"P{i}", kind="olive")
    svg.add(f'<text x="742" y="556" text-anchor="middle" class="t-mono" font-size="10.2" fill="{C_MUTED}">Any 6 shards → exact 4 MiB stripe</text>')

    svg.zone_box(910, 96, 306, 488, "4. Zone-Diverse Placement", C_VOLT, C_OLIVE)
    svg.mac_studio(992, 136, "Mac Studio · Zone A", "D0, D3 · 1.8ms RTT", badge=("ZONE A", C_VOLT, "#252E10"))
    svg.nas_tower(1002, 286, "4-Bay NAS · Zone B", "D1, D4, P0 · 2.2ms", badge=("ZONE B", C_VOLT, "#252E10"))
    svg.cloud_witness(990, 456, "Cloud Witness · Offsite", "P2, P3 · SigV4 opaque", badge=("OFFSITE", C_OLIVE_LIME, "#242C14"))

    svg.add(f'<rect x="24" y="602" width="1192" height="58" rx="12" fill="{C_OBSIDIAN}" stroke="{C_VOLT}" stroke-opacity="0.4" stroke-width="1.2"/>')
    svg.add(f'<text x="44" y="627" class="t-pill" font-size="11.5" fill="{C_VOLT}">O(1) VIDEO SCRUBBING:</text>')
    svg.add(f'<text x="228" y="627" class="t-mono" font-size="11.5" fill="{C_PAPER}">GET /media/4k.mp4  Range: bytes=9437184-11534335  ⇒  reads ONLY Stripe #2!</text>')
    svg.add(f'<text x="44" y="648" class="t-sub" font-size="11">Zero full-object buffering · 75% bandwidth saved on 16 MiB file (99.6% saved on a 1 GiB movie) · exact HTTP 206 slice.</text>')

    svg.arrow("M 254 395 C 282 395, 290 218, 388 218", C_VOLT, "arrVolt", label="4 MiB", lx=294, ly=302)
    svg.arrow("M 440 412 L 440 432", C_OLIVE_LIME, "arrOlive")
    svg.arrow("M 558 498 C 588 498, 594 316, 636 316", C_VOLT, "arrVolt", label="RS(6,4)", lx=596, ly=416)
    svg.arrow("M 848 228 C 908 228, 922 192, 986 192", C_VOLT, "arrVolt")
    svg.arrow("M 848 308 C 908 308, 926 346, 996 346", C_VOLT, "arrVolt")
    svg.arrow("M 822 496 C 892 496, 920 500, 986 500", C_OLIVE_LIME, "arrOlive", dashed=True, label="SigV4", lx=904, ly=486)
    svg.save(DIAG_DIR / "02-striped-reed-solomon.svg")


def build_03_three_privacy_lanes():
    title = "03 // THREE STRICT PRIVACY LANES: COMMON · PRIVATE VAULT · LOCAL ONLY"
    sub = "Per-file scope isolation enforced cryptographically (distinct keys) and at the ViewerContext API boundary"

    ex = ExcalidrawDoc("03-three-privacy-lanes", 1280, 720)
    ex.title_banner(title, sub)
    ex.rect(36, 118, 384, 570, stroke=C_OLIVE_LIME, bg=C_OLIVE, sw=1.6)
    ex.text(56, 134, "LANE 1: COMMON (SHARED DRIVE)", size=13, color=C_OLIVE_LIME, font=3)
    ex.macbook(64, 180, "Family MacBook", "Group Key Epoch #N", accent=C_OLIVE_LIME)
    ex.iphone(296, 188, "Guest Pass", "?pass=pol-...")
    ex.arrow([(220, 232), (294, 232)], stroke=C_OLIVE_LIME, start_head="arrow", label="Shared")
    ex.nas_tower(166, 370, "All Swarm Peers", "Replicate & Decrypt")
    ex.text(56, 540, "• Key: Group Epoch Key (rotates on revoke)\n• Visible to: Group Members + Guests\n• Durability: Full RS(k,m) + Cloud Witness", size=11.5, color=C_PAPER, font=3)

    ex.rect(448, 118, 384, 570, stroke=C_VOLT, bg=C_OLIVE, sw=2)
    ex.text(468, 134, "LANE 2: PRIVATE VAULT (ONLY ME)", size=13, color=C_VOLT, font=3)
    ex.vault_safe(586, 175, "Zero-Knowledge Vault", "16-word Argon2id key")
    for i in range(4):
        ex.hex_shard(506 + i * 86, 370, 24, f"ZK{i}", stroke=C_VOLT, bg="#252E10")
    ex.nas_tower(578, 435, "Peers Hold Blind Shards", "0 filenames · 0 plaintext")
    ex.text(468, 595, "• Key: Personal 128-bit Vault Phrase\n• Visible to: ONLY You (Peers & Guests = 0)\n• Durability: Full RS(k,m) across Hive", size=11.5, color=C_PAPER, font=3)

    ex.rect(860, 118, 384, 570, stroke=C_PAPER, bg=C_OLIVE, sw=1.5)
    ex.text(880, 134, "LANE 3: LOCAL ONLY (THIS DEVICE)", size=13, color=C_PAPER, font=3)
    ex.macbook(972, 200, "This Computer Only", "Local Disk · Zero Network", accent=C_PAPER, badge=("AIR-GAPPED", C_PAPER, C_OBSIDIAN))
    ex.rect(900, 395, 304, 110, stroke=C_CORAL, bg=C_CORAL_BG, sw=1.5, ss="dashed")
    ex.text(920, 415, "NEVER REPLICATED TO PEERS", size=12.5, color=C_CORAL, font=3)
    ex.text(920, 445, "0 shards sent over LAN / iroh / S3\nHidden from Pollinators & Peers", size=11, color=C_PAPER, font=3)
    ex.text(880, 540, "• Key: Host-bound local key\n• Visible to: Local unlocked device only\n• Use case: Scratch files, drafts, secrets", size=11.5, color=C_MUTED, font=3)
    ex.save(DIAG_DIR / "03-three-privacy-lanes.excalidraw")

    svg = RichSvg(1240, 690, title, sub)
    svg.zone_box(24, 98, 380, 570, "Lane 1 · Common (Shared Drive)", C_OLIVE_LIME, C_OLIVE, dashed=False)
    svg.macbook(48, 152, "Colony Member", "Full Read / Write", accent=C_OLIVE_LIME)
    svg.iphone(296, 156, "Pollinator Guest", "?pass=pol-xxxx", badge=("REVOCABLE", C_OLIVE_LIME, "#242C14"))
    svg.arrow("M 206 206 L 288 206", C_OLIVE_LIME, "arrOlive", both=True, label="Common", lx=247, ly=192)
    svg.nas_tower(154, 344, "Swarm Peers + Witness", "Encrypted RS(6,4) shards")
    svg.arrow("M 124 294 C 124 330, 140 356, 150 368", C_OLIVE_LIME, "arrOlive")
    svg.card(42, 510, 344, 140, "Security & Access Rules", [
        "Key: Swarm Group Epoch Key (AES-256-GCM)",
        "Readers: Group Members + Active Guests",
        "Revoke: Rotates key_epoch forward",
        "Durability: 11+ Nines across all zones",
    ], accent=C_OLIVE_LIME)

    svg.zone_box(430, 98, 380, 570, "Lane 2 · Private Vault (Zero-Knowledge)", C_VOLT, C_OLIVE, dashed=False)
    svg.vault_safe(572, 148, "Personal 128-bit Vault", "16 words → Argon2id 16 MiB")
    for i in range(4):
        svg.hex_shard(492 + i * 85, 336, 22, f"ZK{i}", kind="volt")
    svg.arrow("M 620 272 L 540 312", C_VOLT, "arrVolt")
    svg.arrow("M 620 272 L 700 312", C_VOLT, "arrVolt")
    svg.nas_tower(560, 384, "Peers Host Blind Shards", "Cannot decrypt keys or names")
    svg.card(448, 536, 344, 114, "Zero-Knowledge Guarantee", [
        "Encrypted BEFORE RS sharding on device",
        "Peers store opaque ciphertext only",
        "Guests & Peers see ZERO Private files",
    ], accent=C_VOLT)

    svg.zone_box(836, 98, 380, 570, "Lane 3 · Local Only (This Device)", C_PAPER, C_OLIVE, dashed=False)
    svg.macbook(950, 160, "This Computer Only", "0 network egress · Local SSD", accent=C_PAPER, badge=("LOCAL ONLY", C_PAPER, C_OBSIDIAN))
    svg.add(f'<rect x="868" y="346" width="316" height="128" rx="12" fill="{C_CORAL_BG}" stroke="{C_CORAL}" stroke-width="1.4" stroke-dasharray="6,4"/>')
    svg.add(f'<text x="1026" y="382" text-anchor="middle" class="t-pill" font-size="12" fill="{C_CORAL}">STRICT NETWORK BOUNDARY</text>')
    svg.add(f'<text x="1026" y="408" text-anchor="middle" class="t-mono" font-size="10.5" fill="{C_PAPER}">0 shards replicated to LAN or iroh</text>')
    svg.add(f'<text x="1026" y="428" text-anchor="middle" class="t-mono" font-size="10.5" fill="{C_PAPER}">0 shards sent to Cloud Witness</text>')
    svg.add(f'<text x="1026" y="448" text-anchor="middle" class="t-mono" font-size="10.5" fill="{C_PAPER}">Excluded from Guest &amp; Peer search</text>')
    svg.card(854, 510, 344, 140, "Ideal Use Cases", [
        "Key: Host-bound machine_key.bin (0600)",
        "Readers: Unlocked local user only",
        "Zero bandwidth or peer disk footprint",
        "Ideal for drafts, temp keys, caches",
    ], accent=C_PAPER)
    svg.save(DIAG_DIR / "03-three-privacy-lanes.svg")


def build_04_crypto_key_hierarchy():
    title = "04 // CRYPTOGRAPHIC KEY HIERARCHY & SEALED KEYSTORE (V2)"
    sub = "128-bit 16-word Mnemonics · Argon2id KDF · Forward-Secret Epoch Rotation · 0600 Sealed Disk Secrets · BLAKE3 MAC"

    ex = ExcalidrawDoc("04-crypto-key-hierarchy", 1280, 700)
    ex.title_banner(title, sub)
    ex.vault_safe(66, 150, "16-Word Recovery Phrase", "128 bits entropy (256^16)")
    ex.rect(280, 140, 260, 115, stroke=C_VOLT, bg=C_OLIVE, sw=1.6)
    ex.text(296, 154, "Argon2id Hardened KDF", size=13, color=C_VOLT, font=2)
    ex.text(296, 182, "m = 16 MiB · t = 2 · p = 1\nDomain salts:\n  s3-hive-vault-v2:\n  s3-hive-group-v2:", size=10.5, color=C_PAPER, font=3)
    ex.rect(620, 130, 270, 135, stroke=C_OLIVE_LIME, bg=C_OLIVE, sw=1.6)
    ex.text(636, 146, "Per-Stripe AES-256-GCM", size=13, color=C_OLIVE_LIME, font=2)
    ex.text(636, 174, "96-bit CSPRNG Nonce\n128-bit GCM Auth Tag\nAAD binds bucket + key +\n  stripe_idx + key_epoch", size=10.5, color=C_PAPER, font=3)
    ex.hex_shard(1055, 196, 38, "SHARD", stroke=C_VOLT, bg="#252E10")

    ex.macbook(56, 410, "Host Machine Key", "machine_key.bin (0600)", accent=C_OLIVE_LIME)
    ex.rect(300, 420, 280, 130, stroke=C_OLIVE_LIME, bg=C_OLIVE, sw=1.6)
    ex.text(318, 434, "Sealed On-Disk Envelope", size=13, color=C_OLIVE_LIME, font=2)
    ex.text(318, 462, "Prefix: S3HIVE-SEALED-V2:\nSeals vault.json & witnesses.json\nProtects B2/R2 secrets at rest", size=10.5, color=C_PAPER, font=3)
    ex.rect(660, 420, 270, 130, stroke=C_VOLT, bg=C_OLIVE, sw=1.6)
    ex.text(678, 434, "Mutual Peer & S3 Auth", size=13, color=C_VOLT, font=2)
    ex.text(678, 462, "• X-Hive-Auth: v1:ts:BLAKE3-MAC\n  (±120s replay window)\n• AWS4-HMAC-SHA256 SigV4\n  (Headers + Presigned URLs)", size=10.5, color=C_PAPER, font=3)
    ex.cloud_witness(1005, 425, "Verified Peers & S3", "Zero plaintext exposure")
    ex.arrow([(176, 198), (278, 198)], stroke=C_VOLT, label="Entropy")
    ex.arrow([(542, 198), (618, 198)], stroke=C_OLIVE_LIME, label="256-bit Key")
    ex.arrow([(892, 198), (1012, 198)], stroke=C_VOLT, label="RS(k,m)")
    ex.arrow([(212, 470), (298, 470)], stroke=C_OLIVE_LIME, label="AES-GCM")
    ex.arrow([(582, 480), (658, 480)], stroke=C_VOLT, label="Unseal")
    ex.arrow([(932, 480), (1000, 480)], stroke=C_VOLT, label="SigV4 / MAC")
    ex.save(DIAG_DIR / "04-crypto-key-hierarchy.excalidraw")

    svg = RichSvg(1240, 680, title, sub)
    svg.zone_box(24, 98, 1192, 266, "Data-Plane Encryption & Forward Key Rotation", C_VOLT, C_OLIVE)
    svg.vault_safe(58, 152, "16-Word Mnemonic", "128-bit entropy")
    svg.card(218, 146, 250, 144, "Argon2id Hardened KDF", [
        "Memory: 16 MiB (GPU-hard)",
        "Iterations: t = 2, p = 1",
        "Salt: s3-hive-vault-v2:",
        "Salt: s3-hive-group-v2:",
        "Output: 256-bit AEAD key",
    ], accent=C_VOLT)
    svg.card(528, 146, 280, 144, "Epoch Chain & AEAD Seal", [
        "Revoke ⇒ new 32B OsRng epoch key",
        "Nonce: 96-bit OS CSPRNG",
        "AAD: {bucket}/{key}/{ver}#s={i}",
        "Auth Tag: 128-bit GHASH",
        "Tampering rejected in O(1)",
    ], accent=C_OLIVE_LIME)
    svg.card(866, 146, 324, 144, "Opaque RS(6,4) Shard Output", [
        "Ciphertext split AFTER encryption",
        "Each shard addressed by BLAKE3-256",
        "Stored as shards/{hh}/{hash}.shard",
        "Even 3 compromised nodes learn 0 bits",
    ], accent=C_VOLT)
    svg.hex_shard(1148, 248, 22, "SHD", kind="volt")
    svg.arrow("M 158 206 L 214 206", C_VOLT, "arrVolt")
    svg.arrow("M 472 216 L 524 216", C_OLIVE_LIME, "arrOlive")
    svg.arrow("M 812 216 L 862 216", C_VOLT, "arrVolt")

    svg.zone_box(24, 386, 1192, 272, "Control-Plane Sealing, Host Identity & Wire Authentication", C_OLIVE_LIME, C_OLIVE)
    svg.macbook(48, 444, "Host OS Keystore", "machine_key.bin (0600)", accent=C_OLIVE_LIME)
    svg.card(244, 440, 278, 168, "S3HIVE-SEALED-V2 Envelope", [
        "Wraps vault.json & witnesses.json",
        "Random 96-bit nonce per save",
        "AES-256-GCM keyed by machine_key",
        "Prevents plaintext AWS/B2 secret",
        "leaks from backups or disk dumps",
    ], accent=C_OLIVE_LIME)
    svg.card(566, 440, 294, 168, "Mutual Mesh & AWS SigV4", [
        "HTTP Mesh: X-Hive-Auth: v1:ts:mac",
        "  covers METHOD|PATH|TS|BLAKE3(body)",
        "  strict ±120s anti-replay window",
        "iroh QUIC: Mutual Ed25519 TLS + MAC",
        "S3 Clients: AWS4-HMAC-SHA256",
    ], accent=C_VOLT)
    svg.cloud_witness(932, 464, "Cloud Witness & Peers", "Verified · Zero-Knowledge", badge=("SIGV4 AUTH", C_VOLT, "#252E10"))
    svg.arrow("M 206 502 L 240 502", C_OLIVE_LIME, "arrOlive")
    svg.arrow("M 526 516 L 562 516", C_VOLT, "arrVolt")
    svg.arrow("M 864 516 L 928 516", C_VOLT, "arrVolt")
    svg.save(DIAG_DIR / "04-crypto-key-hierarchy.svg")


def build_05_hedged_reads_and_cortex():
    title = "05 // PHEROMONE ROUTING, HEDGED QUORUM READS & UCB1 AI CORTEX"
    sub = "Fan out to k+h fastest devices, reconstruct on the k-th verified shard, cancel stragglers, and evolve genome DNA online"

    ex = ExcalidrawDoc("05-hedged-reads-and-cortex", 1280, 720)
    ex.title_banner(title, sub)
    ex.macbook(48, 220, "Read Requestor", "GET /media/clip.mp4", accent=C_VOLT)
    ex.rect(260, 170, 240, 220, stroke=C_VOLT, bg=C_OLIVE, sw=1.6)
    ex.text(276, 186, "Hedged Quorum Engine", size=13, color=C_VOLT, font=2)
    ex.text(276, 214, "Need k = 6 shards\nHedge fanout h = +2\nLaunch 8 parallel gets\nRanked by EWMA RTT\nCancel slow peers @ 6th!", size=11, color=C_PAPER, font=3)
    ex.mac_studio(620, 125, "Mac Studio · 1.8 ms", "Pheromone 0.99", badge=("ARRIVED #1", C_VOLT, "#252E10"))
    ex.nas_tower(624, 275, "Linux NAS · 2.3 ms", "Pheromone 0.97", badge=("ARRIVED #2", C_VOLT, "#252E10"))
    ex.macbook(616, 445, "Sleeping Laptop · 420 ms", "Straggler CANCELED", weathered=True, badge=("CANCELED", C_CORAL, C_CORAL_BG))
    ex.rect(890, 150, 340, 420, stroke=C_OLIVE_LIME, bg=C_OLIVE, sw=1.6)
    ex.text(910, 168, "NEURO-ENDOCRINE AI CORTEX", size=13, color=C_VOLT, font=3)
    ex.text(910, 200, "Online UCB1 Multi-Armed Bandit:\n  score(a) = mean(a) + c*sqrt(ln N / n_a)\n\nMutable OrganismGenome:\n  • RS(k, m) erasure profile\n  • hedged_read_fanout (+1..+4)\n  • hot_cache_mb (L1 sizing)\n  • mitosis_threshold (viral clone)\n  • scrub_interval_secs\n\nSLA Rollback Guard:\n  Reverts genome if p99 regresses!", size=11, color=C_PAPER, font=3)
    ex.arrow([(204, 270), (258, 270)], stroke=C_VOLT)
    ex.arrow([(502, 220), (616, 185)], stroke=C_VOLT, label="Fast 1.8ms")
    ex.arrow([(502, 280), (618, 330)], stroke=C_OLIVE_LIME, label="Fast 2.3ms")
    ex.arrow([(502, 340), (612, 480)], stroke=C_CORAL, ss="dashed", label="Dropped @ 3.4ms")
    ex.arrow([(770, 260), (888, 280)], stroke=C_OLIVE_LIME, label="Telemetry")
    ex.save(DIAG_DIR / "05-hedged-reads-and-cortex.excalidraw")

    svg = RichSvg(1240, 690, title, sub)
    svg.zone_box(24, 98, 766, 566, "Speculative Hedged Quorum Race (k = 6 needed, h = +2 hedge ⇒ 8 launched)", C_VOLT, C_OLIVE)
    svg.macbook(48, 282, "Gateway Reader", "L1 Miss → Fan-out 8", accent=C_VOLT)
    svg.mac_studio(320, 146, "Mac Studio · 1.8 ms", "Pheromone 0.99", badge=("SHARD #1 ✓", C_VOLT, "#252E10"))
    svg.nas_tower(326, 304, "4-Bay NAS · 2.4 ms", "Pheromone 0.96", badge=("SHARD #2..6 ✓", C_VOLT, "#252E10"))
    svg.macbook(316, 488, "Lid-Closed Laptop · 420 ms", "Canceled at 3.4 ms!", sleeping=True, badge=("CANCELED ✕", C_CORAL, C_CORAL_BG))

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
    ], accent=C_VOLT)

    svg.zone_box(816, 98, 400, 566, "Neuro-Endocrine AI Cortex (UCB1)", C_OLIVE_LIME, C_OLIVE, dashed=False)
    svg.card(836, 144, 360, 122, "UCB1 Contextual Bandit Formula", [
        "arm* = argmax [ μ_i + c · √(ln N / n_i) ]",
        "Balances exploration vs exploitation",
        "Rewards low p99 + high cache hit +",
        "11+ nines durability fitness score",
    ], accent=C_OLIVE_LIME)

    svg.add(f'<rect x="836" y="284" width="360" height="170" rx="12" fill="{C_OBSIDIAN}" stroke="{C_BORDER}" stroke-width="1.2"/>')
    svg.add(f'<text x="852" y="308" class="t-lbl" font-size="12.2" fill="{C_VOLT}">Bandit Arm Mean Rewards (Live)</text>')
    arms = [
        ("HedgedBoost (+2 fanout)", 0.91, C_VOLT),
        ("CacheExpand (L1 256 MiB)", 0.84, C_OLIVE_LIME),
        ("ViralMitosis (edge clone)", 0.78, "#8AA64E"),
        ("TighterScrub (immune)", 0.69, C_MUTED),
    ]
    for i, (aname, val, col) in enumerate(arms):
        ay = 326 + i * 31
        svg.add(f'<text x="852" y="{ay+11}" class="t-mono" font-size="10.2" fill="{C_PAPER}">{aname}</text>')
        svg.add(f'<text x="1182" y="{ay+11}" text-anchor="end" class="t-mono" font-size="10.2" fill="{col}">{val:.2f}</text>')
        svg.add(f'<rect x="852" y="{ay+16}" width="330" height="7" rx="3.5" fill="#262D21"/>')
        svg.add(f'<rect x="852" y="{ay+16}" width="{int(330*val)}" height="7" rx="3.5" fill="{col}"/>')

    svg.card(836, 472, 360, 168, "Evolutionary Genome & SLA Rollback", [
        "active_genome: RS(6,4) · hedge +2",
        "hot_cache_mb: 256 · scrub: 60s",
        "Mutation evaluated over sliding window",
        "If fitness drops > 5% vs best_fitness:",
        "  ⇒ AUTOMATIC ROLLBACK to safe DNA",
        "Zero manual tuning as swarm scales",
    ], accent=C_CORAL)

    svg.arrow("M 206 320 C 254 320, 260 198, 314 198", C_VOLT, "arrVolt", label="1.8ms", lx=262, ly=232)
    svg.arrow("M 206 340 L 320 356", C_VOLT, "arrVolt", label="2.4ms", lx=266, ly=338)
    svg.arrow("M 206 365 C 254 432, 260 520, 310 530", C_CORAL, "arrCoral", dashed=True, label="Cancel", lx=254, ly=478)
    svg.arrow("M 770 326 L 832 326", C_OLIVE_LIME, "arrOlive", label="Feedback", lx=801, ly=312)
    svg.save(DIAG_DIR / "05-hedged-reads-and-cortex.svg")


def build_06_immune_and_healing():
    title = "06 // ADAPTIVE IMMUNE DEFENSE, BIT-ROT NEUTRALIZATION & LEDBAT HEALING"
    sub = "BLAKE3 detects silent disk rot → Byzantine peer quarantine → LEDBAT Macrophages reconstruct shards + Ransomware Shield"

    ex = ExcalidrawDoc("06-immune-and-healing", 1280, 700)
    ex.title_banner(title, sub)
    ex.nas_tower(58, 175, "Corrupted NAS Bay #2", "Silent Bit-Rot Injected!", fault_bay=1, badge=("BLAKE3 FAIL", C_CORAL, C_CORAL_BG))
    ex.hex_shard(275, 232, 30, "ROT!", stroke=C_CORAL, bg=C_CORAL_BG, cracked=True)
    ex.rect(360, 145, 290, 175, stroke=C_VOLT, bg=C_OLIVE, sw=1.6)
    ex.text(378, 160, "ADAPTIVE IMMUNE SYSTEM", size=13, color=C_VOLT, font=3)
    ex.text(378, 190, "1. BLAKE3 hash mismatch caught\n2. Peer trust_score decays rapidly\n3. Node placed in Quarantine Cage\n4. T-Cell adaptive rate limiter\n5. Ransomware Shield → auto-version", size=11, color=C_PAPER, font=3)
    for i in range(6):
        ex.hex_shard(745 + (i % 3) * 68, 175 + (i // 3) * 70, 23, f"OK{i}", stroke=C_VOLT, bg="#252E10")
    ex.mac_studio(1040, 175, "Fresh Target Node", "Receives Healed Shard", badge=("HEALED ✓", C_VOLT, "#252E10"))
    ex.rect(60, 430, 1160, 210, stroke=C_OLIVE_LIME, bg=C_OLIVE, sw=1.6)
    ex.text(84, 448, "TWO AUTONOMOUS SURVIVAL LOOPS", size=13, color=C_VOLT, font=3)
    ex.text(84, 482, "• Macrophage LEDBAT Repair Pacer (--repair-budget-mbps 16): Token bucket paces background RS reconstruction and yields\n  automatically whenever foreground S3 p99 latency spikes, so healing never starves user video streams or backups.", size=11.5, color=C_PAPER, font=3)
    ex.text(84, 550, "• Ransomware Mass-Delete Shield (s3-fly-immune): Detects anomalous delete bursts (> threshold/window), automatically\n  forces BucketVersioning = Enabled, and converts destructive DELETE calls into recoverable soft DeleteMarkers!", size=11.5, color=C_CORAL, font=3)
    ex.arrow([(186, 232), (242, 232)], stroke=C_CORAL)
    ex.arrow([(308, 232), (358, 232)], stroke=C_CORAL, label="Alert")
    ex.arrow([(652, 218), (716, 218)], stroke=C_VOLT, label="Read k=6")
    ex.arrow([(914, 218), (1034, 218)], stroke=C_VOLT, label="LEDBAT Put")
    ex.save(DIAG_DIR / "06-immune-and-healing.excalidraw")

    svg = RichSvg(1240, 680, title, sub)
    svg.zone_box(24, 98, 1192, 314, "Byzantine Bit-Rot Detection & Autonomous Macrophage Reconstruction", C_CORAL, C_OLIVE)
    svg.nas_tower(56, 152, "Faulty NAS · Bay #2", "1 flipped bit on disk", fault_bay=1, badge=("BIT-ROT", C_CORAL, C_CORAL_BG))
    svg.hex_shard(258, 212, 27, "BAD", kind="red", cracked=True)
    svg.card(336, 144, 286, 186, "Immune Quarantine Engine", [
        "1. Read/Scrub verifies BLAKE3-256",
        "2. Hash ≠ manifest ⇒ REJECT shard",
        "3. Peer trust_score -= penalty",
        "4. Below threshold ⇒ QUARANTINE",
        "5. Exclude peer from placement",
        "6. Emit ImmuneAlert::BitRot",
    ], accent=C_CORAL)

    svg.add(f'<text x="762" y="156" text-anchor="middle" class="t-pill" font-size="10.2" fill="{C_VOLT}">k = 6 HEALTHY PEER SHARDS</text>')
    for i in range(6):
        svg.hex_shard(696 + (i % 3) * 66, 198 + (i // 3) * 68, 23, f"S{i}", kind="volt")
    svg.add(f'<text x="762" y="314" text-anchor="middle" class="t-mono" font-size="10.2" fill="{C_OLIVE_LIME}">RS Invert Matrix ⇒ Fresh Shard</text>')

    svg.mac_studio(1014, 174, "Healthy Mac Studio", "Atomic temp→fsync→rename", badge=("HEALED ✓", C_VOLT, "#252E10"))
    svg.hex_shard(954, 224, 22, "NEW", kind="volt")

    svg.arrow("M 178 212 L 224 212", C_CORAL, "arrCoral")
    svg.arrow("M 294 212 L 332 212", C_CORAL, "arrCoral")
    svg.arrow("M 626 226 L 664 226", C_VOLT, "arrVolt")
    svg.arrow("M 862 226 L 926 226", C_VOLT, "arrVolt", label="RS", lx=894, ly=212)
    svg.arrow("M 978 224 L 1010 224", C_VOLT, "arrVolt")

    svg.card(24, 436, 582, 220, "LEDBAT Background Repair Pacer (Never Starves Users)", [
        "• Token bucket caps repair traffic (--repair-budget-mbps 16 MiB/s)",
        "• Continuously samples foreground S3 read/write p99 latency",
        "• If foreground p99 rises above target delay ⇒ yields immediately",
        "• Resumes full-speed Macrophage scrubbing & Youth Migration when idle",
        "• Atomic disk commit guarantees crash during heal never corrupts disk",
    ], accent=C_VOLT, bg=C_OBSIDIAN)

    svg.card(634, 436, 582, 220, "Ransomware Mass-Delete Shield & T-Cell Rate Limiter", [
        "• Sliding-window detector tracks per-bucket DELETE velocity",
        "• Mass-delete spike triggers ImmuneAlert::RansomwareShield",
        "• Forces BucketVersioning = Enabled on targeted bucket immediately",
        "• Converts destructive DELETEs into recoverable soft DeleteMarkers",
        "• T-Cell limiter throttles abusive clients to adaptive rps ceiling",
    ], accent=C_CORAL, bg=C_OBSIDIAN)
    svg.save(DIAG_DIR / "06-immune-and-healing.svg")


def build_07_cloud_witness_and_youth():
    title = "07 // LIVE OS TELEMETRY, YOUTH MIGRATION & CLOUD WITNESS QUORUM"
    sub = "Real OS probes steer shards off aging, full, or high-wear drives onto fresh Macs & NAS, plus 24/7 offsite S3 quorum"

    ex = ExcalidrawDoc("07-cloud-witness-and-youth", 1280, 700)
    ex.title_banner(title, sub)
    ex.macbook(54, 175, "Aging Laptop (6.5 yrs)", "SMART 82% · Disk 93%", weathered=True, badge=("MIGRATE OFF", C_CORAL, C_CORAL_BG))
    ex.iphone(100, 415, "Family iPhone", "ClientOnly · 0 shards")
    ex.rect(325, 165, 290, 260, stroke=C_VOLT, bg=C_OLIVE, sw=1.6)
    ex.text(342, 180, "LIVE OS TELEMETRY PROBE", size=13, color=C_VOLT, font=3)
    ex.text(342, 210, "Every 30s (macOS & Linux):\n• df -k → free/total capacity\n  (>= 90% full penalizes weight)\n• pmset / sysfs → AC vs Battery\n• boottime / /proc/uptime\n• NVMe SMART wear % (>= 75%)\n• Rolling heartbeat uptime score", size=11, color=C_PAPER, font=3)
    ex.macbook(720, 155, "Fresh MacBook Pro M4", "0.2 yrs · Weight 0.96", accent=C_VOLT, badge=("YOUTH TARGET", C_VOLT, "#252E10"))
    ex.nas_tower(1020, 145, "Home 4-Bay NAS", "AC Power · Weight 0.98", badge=("PRIME", C_VOLT, "#252E10"))
    ex.cloud_witness(845, 420, "Encrypted S3 Cloud Witness", "Offsite Zone · Breaks Home Outage", badge=("+1 ZONE", C_OLIVE_LIME, "#242C14"))
    ex.arrow([(212, 232), (322, 250)], stroke=C_CORAL, label="Wear 82%")
    ex.arrow([(618, 225), (714, 215)], stroke=C_VOLT, label="Youth Migrate")
    ex.arrow([(618, 275), (665, 340), (970, 340), (1016, 225)], stroke=C_VOLT, label="Prime Weight")
    ex.arrow([(618, 355), (840, 465)], stroke=C_OLIVE_LIME, ss="dashed", label="24/7 SigV4 Parity")
    ex.save(DIAG_DIR / "07-cloud-witness-and-youth-migration.excalidraw")

    svg = RichSvg(1240, 680, title, sub)
    svg.zone_box(24, 98, 262, 558, "Aging & ClientOnly Nodes", C_CORAL, C_OLIVE)
    svg.macbook(76, 152, "Old MacBook (6.5 yrs)", "SMART 82% · Disk 93%", weathered=True, badge=("FLAGGED", C_CORAL, C_CORAL_BG))
    svg.iphone(126, 360, "Mobile Peer", "ClientOnly · 0 shards", badge=("BATTERY SAFE", C_OLIVE_LIME, "#242C14"))
    svg.card(42, 524, 226, 114, "Why Protect Phones?", [
        "StorageRole::ClientOnly",
        "Zero background shard churn",
        "Preserves mobile battery/SSD",
        "Full upload & browse access",
    ], accent=C_OLIVE_LIME)

    svg.zone_box(316, 98, 314, 558, "Telemetry & Weight Scorer", C_VOLT, C_OLIVE, dashed=False)
    svg.card(336, 140, 274, 180, "Live OS Hardware Probes (30s)", [
        "Disk: df -k on data_dir",
        "  disk_used >= 90% ⇒ drain off",
        "Power: pmset -g batt (macOS)",
        "       /sys/class/power_supply",
        "Uptime: kern.boottime / /proc",
        "NVMe Wear: SMART >= 75% ⇒ flag",
        "Network: heartbeat_ok / total",
    ], accent=C_VOLT)
    svg.card(336, 340, 274, 152, "Honest Effective Durability", [
        "IID Markov: 15.9 nines (ideal)",
        "Effective Durability penalizes:",
        "• Single home power/Wi-Fi zone",
        "• Sleeping laptops (Poisson-Bin)",
        "• Emits quorum_warning until",
        "  offsite Cloud Witness attached",
    ], accent=C_OLIVE_LIME)
    svg.card(336, 512, 274, 126, "Autonomous Youth Migration", [
        "POST /_fly/nodes/migrate-youth",
        "Copies shards from aging/full",
        "drives → newer high-weight Macs",
        "Paced by LEDBAT repair budget",
    ], accent=C_VOLT)

    svg.zone_box(660, 98, 556, 558, "Prime Storage Targets + Offsite Quorum", C_VOLT, C_OLIVE)
    svg.macbook(704, 152, "New MacBook Pro M4", "0.2 yrs · Weight 0.94", accent=C_VOLT, badge=("YOUTH TARGET", C_VOLT, "#252E10"))
    svg.nas_tower(996, 146, "Home 4-Bay NAS", "AC Power · Weight 0.98", badge=("PRIME HOST", C_VOLT, "#252E10"))
    svg.cloud_witness(864, 386, "Encrypted S3 Cloud Witness", "Backblaze B2 / R2 / AWS S3 / MinIO", badge=("+1 OFFSITE ZONE", C_OLIVE_LIME, "#242C14"))
    svg.card(696, 526, 486, 112, "Sleeping-Laptop Quorum Solved", [
        "When laptops close lids at night, NAS + Cloud Witness keep quorum alive.",
        "Witness stores ONLY opaque encrypted .shard files signed with AWS SigV4.",
        "Cloud provider NEVER sees filenames, bucket catalogs, or decryption keys.",
    ], accent=C_OLIVE_LIME)

    svg.arrow("M 232 212 L 332 212", C_CORAL, "arrCoral", label="Telemetry", lx=284, ly=198)
    svg.arrow("M 614 218 L 698 212", C_VOLT, "arrVolt", label="Migrate", lx=656, ly=200)
    svg.arrow("M 614 252 C 654 252, 659 319, 711 319 H 933 C 969 319, 961 212, 990 212", C_VOLT, "arrVolt", label="Prime Placement", lx=882, ly=331)
    svg.arrow("M 614 418 C 724 418, 766 436, 860 436", C_OLIVE_LIME, "arrOlive", dashed=True, label="SigV4 Offsite Parity", lx=744, ly=406)
    svg.save(DIAG_DIR / "07-cloud-witness-and-youth-migration.svg")


def build_08_folder_sync_and_p2p():
    title = "08 // BIDIRECTIONAL 3-WAY BLAKE3 FOLDER SYNC & IROH QUIC V2 PROTOCOL"
    sub = "Dropbox-style Finder/Linux/Windows folder sync with zero-data-loss .sync-conflict preservation over NAT-traversing QUIC"

    ex = ExcalidrawDoc("08-folder-sync-and-p2p", 1280, 700)
    ex.title_banner(title, sub)
    ex.finder_folder(56, 165, "Local Sync Folder", "~/Documents/FamilySync")
    ex.rect(250, 145, 310, 210, stroke=C_VOLT, bg=C_OLIVE, sw=1.6)
    ex.text(268, 160, "3-Way BLAKE3 Reconciler (5s)", size=13, color=C_VOLT, font=2)
    ex.text(268, 188, "Ledger: folder_sync.json\n  { local_b3, remote_b3, ver_id }\n\n• Local changed → PUT to Hive\n• Remote changed → atomic .tmp swap\n• Paginated listing before delete\n• Both changed → .sync-conflict copy!", size=11, color=C_PAPER, font=3)
    ex.rect(645, 145, 290, 210, stroke=C_OLIVE_LIME, bg=C_OLIVE, sw=1.6)
    ex.text(662, 160, "iroh QUIC Binary Frame (v2)", size=13, color=C_OLIVE_LIME, font=2)
    ex.text(662, 188, "ALPN: s3-hive/p2p/2\n+------+--------+-----------+\n|SH 2 0| len BE | postcard  |\n+------+--------+-----------+\nDelta Gossip: CatalogDigest\nNAT Hole-Punch + Relay + LPD", size=11, color=C_PAPER, font=3)
    ex.mac_studio(1030, 175, "Remote Peer Mac", "Mirrored Folder + Hive")
    ex.rect(56, 420, 1160, 225, stroke=C_VOLT, bg=C_OLIVE, sw=1.5)
    ex.text(80, 438, "ZERO-DATA-LOSS CONFLICT & ATOMIC WRITE GUARANTEES", size=13, color=C_VOLT, font=3)
    ex.text(80, 472, "1. Atomic Downloads: Writes bytes to .s3hive.tmp.<uuid> -> fsync -> atomic POSIX rename() over target.\n   A mid-download crash or power cut NEVER leaves a half-written corrupted document on disk.", size=11.5, color=C_PAPER, font=3)
    ex.text(80, 534, "2. Offline Concurrent Edits: If MacBook A & Mac Studio B both edit budget.xlsx offline, S3-Hive preserves\n   local edits as budget.sync-conflict-<node_id>.xlsx and writes remote canonical version cleanly with ZERO lost work!", size=11.5, color=C_PAPER, font=3)
    ex.arrow([(174, 225), (248, 225)], stroke=C_VOLT, start_head="arrow", label="3-Way")
    ex.arrow([(562, 245), (642, 245)], stroke=C_OLIVE_LIME, start_head="arrow", label="S3 PUT/GET")
    ex.arrow([(938, 245), (1026, 232)], stroke=C_VOLT, start_head="arrow", label="QUIC v2")
    ex.save(DIAG_DIR / "08-bidirectional-folder-sync-and-p2p.excalidraw")

    svg = RichSvg(1240, 680, title, sub)
    svg.zone_box(24, 98, 1192, 316, "End-to-End 3-Way Local Sync & iroh QUIC NAT-Traversing Transport", C_VOLT, C_OLIVE)
    svg.finder_folder(48, 178, "Local Sync Folder", "~/Documents/FamilySync")
    svg.card(218, 144, 304, 230, "FolderSyncManager (5s Loop)", [
        "Ledger: folder_sync.json",
        "  last_local_blake3",
        "  last_remote_blake3_root",
        "  last_remote_version_id",
        "───────────────────────────",
        "Local Δ only  ⇒ PUT object",
        "Remote Δ only ⇒ atomic .tmp",
        "Full page list ⇒ safe delete",
        "Both changed  ⇒ keep BOTH:",
        "  stem.sync-conflict-<node>",
    ], accent=C_VOLT)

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
    ], accent=C_OLIVE_LIME)

    svg.mac_studio(1018, 186, "Remote Peer Mac", "Across Internet NAT", badge=("IROH P2P", C_VOLT, "#252E10"))
    svg.arrow("M 164 236 L 214 236", C_VOLT, "arrVolt", both=True)
    svg.arrow("M 526 246 L 592 246", C_OLIVE_LIME, "arrOlive", both=True, label="Sync", lx=559, ly=232)
    svg.arrow("M 926 246 L 1012 246", C_VOLT, "arrVolt", both=True, label="QUIC", lx=969, ly=232)

    svg.add(f'<rect x="24" y="436" width="1192" height="222" rx="14" fill="{C_OBSIDIAN}" stroke="{C_BORDER}" stroke-width="1.2" filter="url(#cardShadow)"/>')
    svg.add(f'<rect x="24" y="436" width="1192" height="36" rx="12" fill="{C_OLIVE}" stroke="{C_BORDER}" stroke-width="1"/>')
    svg.add(f'<text x="44" y="459" class="t-pill" font-size="11.2" fill="{C_VOLT}">3-WAY BLAKE3 RECONCILIATION DECISION MATRIX (ZERO-DATA-LOSS INVARIANT)</text>')
    rows = [
        ("Local State", "Remote State", "Action Taken by FolderSyncManager", C_MUTED, True),
        ("Unchanged (= ledger)", "Unchanged (= ledger)", "No-op (0 bytes transferred, 0 disk writes)", C_MUTED, False),
        ("Modified (b3 ≠ ledger)", "Unchanged (= ledger)", "Upload local file via PutObject (new internal revision)", C_VOLT, False),
        ("Unchanged (= ledger)", "Modified (b3 ≠ ledger)", "Download → .s3hive.tmp.* → fsync → atomic rename()", C_OLIVE_LIME, False),
        ("Deleted locally", "Unchanged (= ledger)", "Delete remote only after complete paginated listing", C_PAPER, False),
        ("Modified (offline edit)", "Modified (peer edited)", "CONFLICT: Save <stem>.sync-conflict-<node>.<ext> + pull remote!", C_CORAL, False),
    ]
    for i, (c1, c2, c3, col, is_hdr) in enumerate(rows):
        ry = 496 + i * 29
        if i > 0:
            svg.add(f'<line x1="40" y1="{ry-18}" x2="1200" y2="{ry-18}" stroke="#23291F" stroke-width="1"/>')
        cls = "t-lbl" if is_hdr else "t-mono"
        svg.add(f'<text x="44" y="{ry}" class="{cls}" font-size="11" fill="{col}">{esc_xml(c1)}</text>')
        svg.add(f'<text x="320" y="{ry}" class="{cls}" font-size="11" fill="{col}">{esc_xml(c2)}</text>')
        svg.add(f'<text x="600" y="{ry}" class="{cls}" font-size="11" fill="{col}">{esc_xml(c3)}</text>')
    svg.save(DIAG_DIR / "08-bidirectional-folder-sync-and-p2p.svg")


# =============================================================================
# PART 3: 2X SUPERSAMPLED MOTORSPORT-TELEMETRY ANIMATED GIF GENERATOR
# =============================================================================

_FONT_CACHE = {}


def load_font(size, bold=False, mono=False):
    size = round(size)
    key = (size, bold, mono)
    if key in _FONT_CACHE:
        return _FONT_CACHE[key]
    if mono:
        candidates = [
            "/System/Library/Fonts/Menlo.ttc",
            "DejaVuSansMono-Bold.ttf" if bold else "DejaVuSansMono.ttf",
            "consolab.ttf" if bold else "consola.ttf",
        ]
    else:
        candidates = [
            "/System/Library/Fonts/Supplemental/Arial Bold.ttf" if bold else "/System/Library/Fonts/Supplemental/Arial.ttf",
            "DejaVuSans-Bold.ttf" if bold else "DejaVuSans.ttf",
            "arialbd.ttf" if bold else "arial.ttf",
        ]
    for path in candidates:
        try:
            font = ImageFont.truetype(path, size)
        except OSError:
            continue
        _FONT_CACHE[key] = font
        return font
    _FONT_CACHE[key] = ImageFont.load_default(size=size)
    return _FONT_CACHE[key]


def make_topo_canvas(W: int, H: int, S: int = 2) -> Image.Image:
    """Create a 2x-supersampled deep tactical dark-olive canvas with organic topographic contours."""
    im = Image.new("RGB", (W * S, H * S), RGB_DEEP)
    d = ImageDraw.Draw(im)
    # Subtle topographic contour waves
    for band in range(6):
        pts = []
        y_base = int((70 + band * 68) * S)
        amp = int((18 + (band % 3) * 10) * S)
        phase = band * 1.15
        for px in range(0, W * S + 24, 24):
            y = y_base + int(amp * math.sin(px / (210.0 * S) + phase) + (amp * 0.45) * math.cos(px / (95.0 * S) - phase))
            pts.append((px, y))
        d.line(pts, fill=RGB_TOPO, width=max(1, S))
    # Subtle outer frame border
    d.rounded_rectangle([2 * S, 2 * S, (W - 2) * S, (H - 2) * S], radius=14 * S, outline=RGB_BORDER, width=2 * S)
    return im


def draw_telemetry_header(d, W, S, badge_txt, title_txt, accent=RGB_VOLT, progress=0.0):
    d.rectangle([20 * S, 17 * S, (W - 20) * S, 68 * S], fill=RGB_OLIVE)
    d.polygon([(20 * S, 17 * S), (184 * S, 17 * S), (172 * S, 68 * S), (20 * S, 68 * S)], fill=accent)
    d.text((35 * S, 42 * S), badge_txt, fill=RGB_OBSIDIAN,
           font=load_font(17 * S, bold=True, mono=True), anchor="lm")
    d.text((202 * S, 42 * S), title_txt, fill=RGB_PAPER,
           font=load_font(23 * S, bold=True), anchor="lm")
    bar_y = 68 * S
    bar_x0, bar_x1 = 20 * S, (W - 20) * S
    d.line([(bar_x0, bar_y), (bar_x1, bar_y)], fill=RGB_BORDER, width=2 * S)
    d.line([(bar_x0, bar_y), (lerp(bar_x0, bar_x1, progress), bar_y)], fill=accent, width=2 * S)


def draw_pil_macbook(d, x, y, s, label="", accent=RGB_VOLT, sleeping=False, weathered=False):
    chassis = (88, 56, 48) if weathered else RGB_GUNMETAL
    outline = RGB_CORAL if weathered else RGB_GUN_LIGHT
    # Lid
    d.rounded_rectangle([x + 12*s, y, x + 132*s, y + 78*s], radius=8*s, fill=chassis, outline=outline, width=max(1, int(1.6*s)))
    d.rounded_rectangle([x + 18*s, y + 6*s, x + 126*s, y + 72*s], radius=4*s, fill=RGB_OBSIDIAN)
    if sleeping:
        d.text((x + 56*s, y + 32*s), "z Z z", fill=RGB_MUTED, font=load_font(int(13*s), True, mono=True))
    else:
        d.rounded_rectangle([x + 24*s, y + 14*s, x + 48*s, y + 64*s], radius=3*s, fill=RGB_OLIVE, outline=RGB_BORDER, width=max(1, int(s)))
        d.rounded_rectangle([x + 54*s, y + 14*s, x + 118*s, y + 34*s], radius=3*s, fill=accent)
        d.rounded_rectangle([x + 54*s, y + 40*s, x + 118*s, y + 64*s], radius=3*s, fill=RGB_OLIVE)
        # Mini telemetry line inside display
        d.line([(x + 60*s, y + 56*s), (x + 82*s, y + 47*s), (x + 100*s, y + 54*s), (x + 113*s, y + 44*s)], fill=accent, width=max(1, int(1.5*s)))
    # Keyboard base
    d.polygon([(x + 10*s, y + 79*s), (x + 134*s, y + 79*s), (x + 146*s, y + 98*s), (x - 2*s, y + 98*s)],
              fill=chassis, outline=outline)
    d.polygon([(x + 20*s, y + 82*s), (x + 124*s, y + 82*s), (x + 130*s, y + 90*s), (x + 14*s, y + 90*s)], fill=RGB_OBSIDIAN)
    if label:
        d.text((x + 72*s, y + 111*s), label, fill=RGB_PAPER, font=load_font(17*s, True, mono=True), anchor="mt")


def draw_pil_studio(d, x, y, s, label=""):
    d.polygon([(x + 12*s, y), (x + 108*s, y), (x + 120*s, y + 16*s), (x, y + 16*s)],
              fill=(94, 102, 89), outline=RGB_GUN_LIGHT)
    d.rounded_rectangle([x, y + 16*s, x + 120*s, y + 68*s], radius=8*s, fill=RGB_GUNMETAL, outline=RGB_GUN_LIGHT, width=max(1, int(1.6*s)))
    d.rounded_rectangle([x + 14*s, y + 68*s, x + 106*s, y + 75*s], radius=2*s, fill=RGB_OBSIDIAN)
    d.rectangle([x + 18*s, y + 40*s, x + 30*s, y + 44*s], fill=RGB_OBSIDIAN)
    d.rectangle([x + 36*s, y + 40*s, x + 48*s, y + 44*s], fill=RGB_OBSIDIAN)
    d.rectangle([x + 56*s, y + 39*s, x + 76*s, y + 44*s], fill=RGB_OBSIDIAN)
    d.ellipse([x + 96*s, y + 46*s, x + 106*s, y + 56*s], fill=RGB_VOLT)
    if label:
        d.text((x + 60*s, y + 89*s), label, fill=RGB_PAPER, font=load_font(17*s, True, mono=True), anchor="mt")


def draw_pil_nas(d, x, y, s, label="", fault_bay=None):
    d.rounded_rectangle([x, y, x + 106*s, y + 98*s], radius=7*s, fill=RGB_GUN_DARK, outline=RGB_GUN_LIGHT, width=max(1, int(1.6*s)))
    for i in range(4):
        by = y + (10 + i * 21) * s
        fault = (fault_bay == i)
        d.rounded_rectangle([x + 9*s, by, x + 80*s, by + 15*s], radius=3*s,
                            fill=RGB_CORAL_BG if fault else RGB_OBSIDIAN,
                            outline=RGB_CORAL if fault else RGB_BORDER, width=max(1, int(1.4*s)))
        led = RGB_CORAL if fault else RGB_VOLT
        d.ellipse([x + 88*s, by + 3*s, x + 97*s, by + 12*s], fill=led)
    if label:
        d.text((x + 53*s, y + 110*s), label, fill=RGB_PAPER, font=load_font(17*s, True, mono=True), anchor="mt")


def draw_pil_cloud(d, x, y, s, label=""):
    # Architectural dark smoked-glass monolith cloud vault
    d.rounded_rectangle([x + 8*s, y + 10*s, x + 120*s, y + 72*s], radius=14*s, fill=RGB_OLIVE, outline=RGB_OLIVE_LIME, width=max(1, int(1.6*s)))
    d.rounded_rectangle([x + 32*s, y + 22*s, x + 96*s, y + 60*s], radius=8*s, fill=RGB_OBSIDIAN, outline=RGB_VOLT, width=max(1, int(1.5*s)))
    # Minimal concentric vault ring
    d.ellipse([x + 52*s, y + 29*s, x + 76*s, y + 53*s], outline=RGB_VOLT, width=max(1, int(2*s)))
    d.ellipse([x + 60*s, y + 37*s, x + 68*s, y + 45*s], fill=RGB_VOLT)
    if label:
        d.text((x + 64*s, y + 86*s), label, fill=RGB_OLIVE_LIME, font=load_font(17*s, True, mono=True), anchor="mt")


def draw_pil_hex(d, cx, cy, r, fill, outline, txt="", txt_col=RGB_OBSIDIAN, s=2):
    pts = [(cx + r * math.cos(math.radians(60 * i - 30)),
            cy + r * math.sin(math.radians(60 * i - 30))) for i in range(6)]
    d.polygon(pts, fill=fill, outline=outline)
    # Crisp double outline for high-DPI sharpness
    d.line(pts + [pts[0]], fill=outline, width=max(1, int(1.5 * s)))
    if txt:
        d.text((cx, cy), txt, fill=txt_col, font=load_font(12 * s, True, mono=True), anchor="mm")


def finalize_frame(im_hi: Image.Image, W: int, H: int) -> Image.Image:
    return im_hi.resize((W, H), Image.Resampling.LANCZOS)


def save_animation(stem, frames, frame_ms):
    destination = ANIM_DIR / stem
    width, height = frames[0].size
    sample = Image.new("RGB", (width, height * 7))
    for i in range(7):
        sample.paste(frames[i * (len(frames) - 1) // 6], (0, i * height))
    # A stable palette keeps static artwork unchanged between GIF frames.
    palette = sample.quantize(colors=255)
    indexed = [frame.quantize(palette=palette, dither=Image.Dither.NONE) for frame in frames]
    indexed[-1].save(destination.with_suffix(".png"), optimize=True)
    durations = [frame_ms] * len(frames)
    durations[0] += 350
    durations[-1] += 1100
    indexed[0].save(destination.with_suffix(".gif"), save_all=True,
                    append_images=indexed[1:], duration=durations, loop=0, optimize=True)


def draw_status(d, W, H, S, text, accent=RGB_VOLT):
    top = H - 60
    d.rectangle([20*S, top*S, (W - 20)*S, (H - 18)*S], fill=RGB_OLIVE)
    d.rectangle([20*S, top*S, 24*S, (H - 18)*S], fill=accent)
    d.text((36*S, (top + 21)*S), text, fill=RGB_PAPER, font=load_font(17*S, mono=True), anchor="lm")


def build_anim_reed_solomon_healing():
    W, H, S = 960, 440, 2
    frames = []
    n_frames = 64
    for f in range(n_frames):
        im = make_topo_canvas(W, H, S)
        d = ImageDraw.Draw(im)
        prog = f / float(n_frames - 1)

        if f < 19:
            draw_telemetry_header(d, W, S, "SCATTER", "Encrypt and distribute a 4 MiB stripe", RGB_VOLT, prog)
        elif f < 32:
            draw_telemetry_header(d, W, S, "QUARANTINE", "BLAKE3 detects a corrupted shard", RGB_CORAL, prog)
        else:
            draw_telemetry_header(d, W, S, "REBUILD", "Reconstruct from six verified shards", RGB_VOLT, prog)

        if f >= 32:
            draw_pil_studio(d, 47*S, 168*S, S, "HEALTHY TARGET")
        else:
            draw_pil_macbook(d, 38*S, 168*S, S, "UPLOAD CLIENT")
        draw_pil_studio(d, 376*S, 88*S, 0.94*S, "MAC STUDIO · Z-A")
        draw_pil_nas(d, 715*S, 80*S, 0.94*S, "LINUX NAS · Z-B", fault_bay=1 if f >= 19 else None)
        draw_pil_macbook(d, 366*S, 247*S, 0.90*S, "MACBOOK M4 · Z-C", accent=RGB_OLIVE_LIME)
        draw_pil_cloud(d, 706*S, 251*S, 0.94*S, "CLOUD WITNESS")

        src = (182*S, 214*S)
        targets = [(376*S, 128*S), (715*S, 128*S), (366*S, 285*S), (714*S, 284*S)]
        if f < 19:
            t = ease_io(f / 18.0)
            specs = [(RGB_VOLT, RGB_VOLT, "D0", RGB_OBSIDIAN),
                     (RGB_VOLT, RGB_VOLT, "D1", RGB_OBSIDIAN),
                     (RGB_OLIVE, RGB_OLIVE_LIME, "P0", RGB_PAPER),
                     (RGB_OLIVE, RGB_OLIVE_LIME, "P2", RGB_PAPER)]
            for (tx, ty), (fc, oc, lbl, tc) in zip(targets, specs):
                d.line([src, (tx, ty)], fill=RGB_BORDER, width=2*S)
                d.line([src, (lerp(src[0], tx, t), lerp(src[1], ty, t))], fill=oc, width=2*S)
                draw_pil_hex(d, lerp(src[0], tx, t), lerp(src[1], ty, t), 17*S, fc, oc, lbl, tc, S)
            draw_status(d, W, H, S, "RS(6,4) encodes each stripe into 6 data shards + 4 parity shards")
        elif f < 32:
            d.line([(715*S, 115*S), (667*S, 115*S)], fill=RGB_CORAL, width=2*S)
            draw_pil_hex(d, 651*S, 115*S, 22*S, RGB_CORAL, RGB_PAPER, "D1", RGB_OBSIDIAN, S)
            draw_status(d, W, H, S, "D1 hash mismatch · Reject the shard and quarantine the peer", RGB_CORAL)
        else:
            hub = (603*S, 204*S)
            if f < 48:
                donors = [
                    (497, 115, "D0"), (497, 139, "D3"), (497, 269, "D2"),
                    (497, 295, "D5"), (714, 275, "P2"), (714, 303, "P3"),
                ]
                for index, (ox, oy, lbl) in enumerate(donors):
                    gather = ease_io((f - 32 - index % 2 * 4) / 12)
                    ox, oy = ox*S, oy*S
                    d.line([(ox, oy), hub], fill=RGB_OLIVE_LIME, width=2*S)
                    draw_pil_hex(d, lerp(ox, hub[0], gather), lerp(oy, hub[1], gather), 13*S,
                                 RGB_VOLT, RGB_VOLT, lbl, RGB_OBSIDIAN, S)
                draw_status(d, W, H, S, "Collect six intact data or parity shards from healthy peers")
            else:
                repair = ease_io((f - 48) / 13)
                target = (193*S, 204*S)
                d.line([hub, target], fill=RGB_VOLT, width=3*S)
                draw_pil_hex(d, lerp(hub[0], target[0], repair), target[1], 21*S,
                             RGB_VOLT, RGB_PAPER, "D1", RGB_OBSIDIAN, S)
                draw_status(d, W, H, S, "Rebuilt D1 · Verify and write the shard to a healthy peer")
            draw_pil_hex(d, hub[0], hub[1], 32*S, RGB_OBSIDIAN, RGB_VOLT, "GF(2⁸)", RGB_VOLT, S)

        frames.append(finalize_frame(im, W, H))
    save_animation("anim-reed-solomon-healing", frames, 70)


def build_anim_hedged_quorum_read():
    W, H, S = 960, 420, 2
    frames = []
    n_frames = 43
    times = (1.8, 2.4, 2.9, 3.1, 3.3, 3.4)
    names = ("Mac Studio", "Home NAS", "MacBook M4", "Peer 04", "Peer 05", "Peer 06", "Cloud witness", "Sleeping laptop")
    for f in range(n_frames):
        im = make_topo_canvas(W, H, S)
        d = ImageDraw.Draw(im)
        prog = f / float(n_frames - 1)
        elapsed = lerp(0, 3.4, ease_io(f / 35))
        quorum = f >= 35
        count = sum(elapsed >= time for time in times)
        draw_telemetry_header(d, W, S, "QUORUM" if quorum else "HEDGED READ",
                              "Cancel the remaining reads" if quorum else "Send 8 requests and accept the first 6 verified shards",
                              RGB_VOLT, prog)
        draw_pil_macbook(d, 55*S, 165*S, 1.12*S, "S3 GATEWAY")
        d.text((136*S, 321*S), f"{count}/6 VERIFIED", fill=RGB_VOLT,
               font=load_font(18*S, True, mono=True), anchor="mm")
        base_x = 460
        ms_width = 102
        body_font = load_font(16*S, mono=True)
        for i, name in enumerate(names):
            row = 103 + i * 33
            d.text((273*S, row*S), name, fill=RGB_PAPER, font=body_font, anchor="lm")
            d.line([(base_x*S, row*S), (841*S, row*S)], fill=RGB_BORDER, width=2*S)
            if i < len(times):
                time = min(elapsed, times[i])
                end = (base_x + time * ms_width)*S
                d.line([(base_x*S, row*S), (end, row*S)], fill=RGB_VOLT, width=2*S)
                d.ellipse([end - 4*S, (row - 4)*S, end + 4*S, (row + 4)*S], fill=RGB_VOLT)
                if elapsed >= times[i]:
                    d.text((920*S, row*S), f"{times[i]:.1f} ms", fill=RGB_VOLT, font=body_font, anchor="rm")
            elif quorum:
                d.text((920*S, row*S), "CANCELED", fill=RGB_CORAL, font=body_font, anchor="rm")
                for x in range(base_x, base_x + 355, 14):
                    d.line([(x*S, row*S), ((x + 6)*S, row*S)], fill=RGB_CORAL, width=2*S)
            else:
                d.line([(base_x*S, row*S), ((base_x + elapsed * ms_width)*S, row*S)], fill=RGB_DIM, width=2*S)

        draw_status(d, W, H, S, ("Example · 6 verified at 3.4 ms · 2 slower reads canceled"
                                 if quorum else "Example · Verify each shard as its peer returns a response"))
        frames.append(finalize_frame(im, W, H))
    save_animation("anim-hedged-quorum-read", frames, 90)


def draw_privacy_lanes(d, W, H, S, guest):
    lanes = [
        ("COMMON", "Shared with guests", RGB_OLIVE_LIME, "vacation.jpg"),
        ("PRIVATE VAULT", "Encrypted before sharding", RGB_VOLT, "tax-return.pdf"),
        ("LOCAL ONLY", "Stays on this device", RGB_PAPER, "draft-keys.txt"),
    ]
    for i, (title, detail, accent, filename) in enumerate(lanes):
        x = 20 + i * 312
        cx = x + 148
        visible = i == 0 or not guest
        color = accent if visible else RGB_MUTED
        d.rectangle([x*S, 87*S, (x + 296)*S, 343*S], fill=RGB_OLIVE if visible else RGB_OBSIDIAN,
                    outline=accent if visible else RGB_BORDER, width=S)
        d.text(((x + 15)*S, 113*S), title, fill=color, font=load_font(20*S, True), anchor="lm")
        d.text(((x + 15)*S, 143*S), detail, fill=RGB_MUTED, font=load_font(16*S), anchor="lm")

        if i == 1:
            d.arc([(cx - 18)*S, 172*S, (cx + 18)*S, 212*S], 180, 360, fill=color, width=3*S)
            d.rounded_rectangle([(cx - 30)*S, 192*S, (cx + 30)*S, 244*S], radius=7*S,
                                fill=RGB_DEEP, outline=color, width=2*S)
            d.ellipse([(cx - 4)*S, 207*S, (cx + 4)*S, 215*S], fill=color)
            d.line([(cx*S, 212*S), (cx*S, 226*S)], fill=color, width=4*S)
        else:
            draw_pil_macbook(d, (cx - 57)*S, 173*S, 0.8*S, accent=color, sleeping=not visible)

        d.line([((x + 15)*S, 276*S), ((x + 281)*S, 276*S)], fill=RGB_BORDER, width=S)
        d.text(((x + 15)*S, 303*S), filename if visible else "Hidden from guests",
               fill=color, font=load_font(17*S, mono=True), anchor="lm")

    draw_status(d, W, H, S, "Guest access is limited to Common files" if guest
                else "The owner can open Private Vault files on a device with the 16-word key")


def build_anim_three_lanes_privacy():
    W, H, S = 960, 420, 2
    frames = []
    stages = []
    for guest in (False, True):
        im = make_topo_canvas(W, H, S)
        draw_privacy_lanes(ImageDraw.Draw(im), W, H, S, guest)
        stages.append(im)

    n_frames = 39
    illustration_bounds = (332*S, 165*S, 940*S, 257*S)
    owner_art, guest_art = (stage.crop(illustration_bounds) for stage in stages)
    for f in range(n_frames):
        guest = f >= 19
        blend = ease_io((f - 16) / 6)
        im = stages[int(guest)].copy()
        if 0 < blend < 1:
            im.paste(Image.blend(owner_art, guest_art, blend), illustration_bounds)
        draw_telemetry_header(ImageDraw.Draw(im), W, S, "GUEST" if guest else "OWNER",
                              "Viewing with a pollinator guest pass" if guest else "Viewing on an unlocked member device",
                              RGB_OLIVE_LIME if guest else RGB_VOLT, f / (n_frames - 1))
        frames.append(finalize_frame(im, W, H))
    save_animation("anim-three-lanes-privacy", frames, 90)


def build_anim_folder_sync():
    W, H, S = 960, 420, 2
    frames = []
    n_frames = 52
    for f in range(n_frames):
        im = make_topo_canvas(W, H, S)
        d = ImageDraw.Draw(im)
        prog = f / float(n_frames - 1)
        conflict = f >= 25
        if conflict:
            draw_telemetry_header(d, W, S, "CONFLICT", "Preserve both edits after reconnecting", RGB_OLIVE_LIME, prog)
        else:
            draw_telemetry_header(d, W, S, "SYNC", "Reconcile local and remote folder changes", RGB_VOLT, prog)

        draw_pil_macbook(d, 49*S, 138*S, 1.02*S, "LOCAL MACBOOK", accent=RGB_VOLT)
        draw_pil_studio(d, 782*S, 152*S, 1.05*S, "REMOTE STUDIO")

        d.rectangle([361*S, 130*S, 599*S, 245*S], fill=RGB_OLIVE, outline=RGB_VOLT, width=S)
        d.text((480*S, 158*S), "3-WAY BLAKE3", fill=RGB_VOLT, font=load_font(19*S, True, mono=True), anchor="mm")
        d.text((480*S, 191*S), "Local · Ledger · Remote",
               fill=RGB_PAPER, font=load_font(15*S), anchor="mm")
        d.text((480*S, 216*S), "folder_sync.json", fill=RGB_MUTED, font=load_font(15*S, mono=True), anchor="mm")

        if conflict:
            t = ease_io((f - 25) / 17)
            signals = [(212, 338, 187, "vA", RGB_VOLT), (763, 622, 187, "vB", RGB_OLIVE_LIME)]
            d.text((480*S, 300*S), "budget.xlsx  +  budget.sync-conflict-macbook.xlsx",
                   fill=RGB_PAPER, font=load_font(19*S, mono=True), anchor="mm")
            draw_status(d, W, H, S, "Keep the remote file and save the local edit as a conflict copy")
        else:
            t = ease_io((f % 13) / 12)
            if f < 13:
                signals = [(212, 339, 171, "PUT", RGB_VOLT), (763, 621, 205, "GET", RGB_OLIVE_LIME)]
            else:
                signals = [(621, 763, 171, "PUT", RGB_VOLT), (339, 212, 205, "GET", RGB_OLIVE_LIME)]
            d.text((480*S, 300*S), "Upload notes.md  ·  Fetch photo.jpg",
                   fill=RGB_PAPER, font=load_font(19*S, mono=True), anchor="mm")
            draw_status(d, W, H, S, "Downloads use a temp file, fsync, and an atomic rename")

        for start, end, y, label, color in signals:
            d.line([(start*S, y*S), (end*S, y*S)], fill=RGB_BORDER, width=2*S)
            x = lerp(start, end, t)*S
            d.line([(start*S, y*S), (x, y*S)], fill=color, width=2*S)
            draw_pil_hex(d, x, y*S, 19*S, color, RGB_PAPER, label, RGB_OBSIDIAN, S)

        frames.append(finalize_frame(im, W, H))
    save_animation("anim-folder-sync", frames, 80)


def main():
    print("Building 8 Motorsport-Telemetry Excalidraw + Vector SVGs...")
    build_01_system_architecture()
    build_02_striped_reed_solomon()
    build_03_three_privacy_lanes()
    build_04_crypto_key_hierarchy()
    build_05_hedged_reads_and_cortex()
    build_06_immune_and_healing()
    build_07_cloud_witness_and_youth()
    build_08_folder_sync_and_p2p()
    print("Building four supersampled GIFs and matching PNG stills...")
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
