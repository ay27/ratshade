#!/usr/bin/env python3
"""Generate dark-card vector SVG benchmark charts for README.md and docs/SHOWCASE.md.

Zero external dependencies (Python 3 stdlib only). Every number matches the verified
tables in README.md and docs/SHOWCASE.md verbatim.
"""

from __future__ import annotations

import math
from pathlib import Path
from xml.sax.saxutils import escape

REPO_ROOT = Path(__file__).resolve().parent.parent
OUT_DIR = REPO_ROOT / "docs" / "images"

FONT_SANS = "-apple-system, BlinkMacSystemFont, 'Segoe UI', Helvetica, Arial, sans-serif"
FONT_MONO = "ui-monospace, SFMono-Regular, 'SF Mono', Menlo, Consolas, monospace"

# Palette aligned with docs/images/hero_banner.jpg
BG_OUTER = "#0d1117"
BG_PANEL = "#161b22"
BORDER = "#30363d"
GRID = "#21262d"
AXIS = "#3d444d"
TEXT_TITLE = "#f0f6fc"
TEXT_BODY = "#c9d1d9"
TEXT_MUTED = "#8b949e"

CYAN = "#38bdf8"
INDIGO = "#818cf8"
ORANGE = "#f97316"
EMERALD = "#10b981"
EMERALD_BG = "#064e3b"
EMERALD_TXT = "#34d399"
EMERALD_BORDER = "#059669"
VIOLET = "#a78bfa"
SLATE_BAR = "#475569"


def tx(
    x: float,
    y: float,
    content: str,
    size: int = 12,
    fill: str = TEXT_BODY,
    weight: str = "400",
    anchor: str = "start",
    family: str = FONT_SANS,
    extra: str = "",
) -> str:
    attrs = f' {extra}' if extra else ""
    return (
        f'<text x="{x:.1f}" y="{y:.1f}" font-family="{escape(family)}" '
        f'font-size="{size}" font-weight="{weight}" fill="{fill}" '
        f'text-anchor="{anchor}"{attrs}>{escape(content)}</text>'
    )


def pill(x: float, y: float, w: float, h: float, label: str, fill: str = EMERALD_BG, stroke: str = EMERALD_BORDER, txt_fill: str = EMERALD_TXT, size: int = 11) -> str:
    r = h / 2.0
    return "\n".join([
        f'<rect x="{x:.1f}" y="{y:.1f}" width="{w:.1f}" height="{h:.1f}" rx="{r:.1f}" fill="{fill}" stroke="{stroke}" stroke-width="1"/>',
        tx(x + w / 2.0, y + h / 2.0 + size * 0.35, label, size=size, fill=txt_fill, weight="600", anchor="middle", family=FONT_MONO),
    ])


def svg_shell(width: int, height: int, title: str, body: list[str]) -> str:
    header = [
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}" width="{width}" height="{height}" role="img" aria-label="{escape(title)}">',
        f'<title>{escape(title)}</title>',
        '<defs>',
        '  <clipPath id="card-clip">',
        f'    <rect x="0.5" y="0.5" width="{width - 1}" height="{height - 1}" rx="12"/>',
        '  </clipPath>',
        '  <linearGradient id="accent-grad" x1="0" y1="0" x2="1" y2="0">',
        f'    <stop offset="0%" stop-color="{CYAN}"/>',
        f'    <stop offset="55%" stop-color="#60a5fa"/>',
        f'    <stop offset="100%" stop-color="{EMERALD}"/>',
        '  </linearGradient>',
        '  <linearGradient id="area-cyan" x1="0" y1="0" x2="0" y2="1">',
        f'    <stop offset="0%" stop-color="{CYAN}" stop-opacity="0.22"/>',
        f'    <stop offset="100%" stop-color="{CYAN}" stop-opacity="0.01"/>',
        '  </linearGradient>',
        '</defs>',
        '<g clip-path="url(#card-clip)">',
        f'  <rect x="0" y="0" width="{width}" height="{height}" fill="{BG_OUTER}"/>',
        f'  <rect x="0" y="0" width="{width}" height="4" fill="url(#accent-grad)"/>',
    ]
    footer = [
        '</g>',
        f'<rect x="0.5" y="0.5" width="{width - 1}" height="{height - 1}" rx="12" fill="none" stroke="{BORDER}" stroke-width="1"/>',
        '</svg>',
    ]
    return "\n".join(header + body + footer) + "\n"


def fmt_ms(v: float) -> str:
    return f"{v:,.1f} ms" if v < 1000 else f"{v:,.0f} ms"


def build_blender_compare_svg() -> str:
    W, H = 1200, 628
    el: list[str] = []

    # Header
    el.append(tx(32, 40, "Cold-Start Render Time: ratshade v1.1.0 vs Headless Blender 3.6.23 (CPU)", size=18, fill=TEXT_TITLE, weight="700"))
    el.append(tx(32, 62, "Lower is faster  ·  800×600 RGB PNG  ·  Single v1.1.0 ELF (1.69 MiB)  ·  AMD EPYC 7K62  ·  Workbench via Mesa llvmpipe  ·  shade_smooth() fixed", size=11, fill=TEXT_MUTED))

    # Legend (top-right, dedicated clean band above panels)
    leg_x = 768
    el.append(f'<rect x="{leg_x}" y="27" width="11" height="11" rx="2.5" fill="{CYAN}"/>')
    el.append(tx(leg_x + 16, 37, "ratshade v1.1.0 (auto)", size=11, fill=TEXT_BODY))
    el.append(f'<rect x="{leg_x + 148}" y="27" width="11" height="11" rx="2.5" fill="{ORANGE}"/>')
    el.append(tx(leg_x + 164, 37, "Cycles 1spp", size=11, fill=TEXT_BODY))
    el.append(f'<rect x="{leg_x + 244}" y="27" width="11" height="11" rx="2.5" fill="{VIOLET}"/>')
    el.append(tx(leg_x + 260, 37, "Workbench AA=OFF", size=11, fill=TEXT_BODY))

    # Panel helper for grouped 3-bar horizontal comparison
    def draw_hbar_panel(
        px: float,
        py: float,
        pw: float,
        ph: float,
        panel_title: str,
        panel_sub: str,
        rows: list[tuple[str, str, float, float, float, str]],
        x_max: float,
        ticks: list[int],
        row_step: float,
        label_w: float,
        pill_w: float = 54.0,
    ) -> None:
        el.append(f'<rect x="{px:.1f}" y="{py:.1f}" width="{pw:.1f}" height="{ph:.1f}" rx="10" fill="{BG_PANEL}" stroke="{BORDER}" stroke-width="1"/>')
        el.append(tx(px + 20, py + 28, panel_title, size=14, fill=TEXT_TITLE, weight="600"))
        el.append(tx(px + pw - 20, py + 27, panel_sub, size=11, fill=TEXT_MUTED, anchor="end"))

        chart_x = px + 20 + label_w
        chart_right = px + pw - 20 - pill_w - 10
        chart_w = chart_right - chart_x - 50  # room for value label right of bar
        axis_top = py + 50
        axis_bot = axis_top + len(rows) * row_step

        # Gridlines & ticks
        for t in ticks:
            gx = chart_x + (t / x_max) * chart_w
            el.append(f'<line x1="{gx:.1f}" y1="{axis_top - 4:.1f}" x2="{gx:.1f}" y2="{axis_bot - 6:.1f}" stroke="{GRID}" stroke-width="1"/>')
            el.append(tx(gx, axis_bot + 12, f"{t}", size=10, fill=TEXT_MUTED, anchor="middle", family=FONT_MONO))
        el.append(tx(chart_x + chart_w, axis_bot + 27, "ms (lower is faster)", size=10, fill=TEXT_MUTED, anchor="end"))
        el.append(f'<line x1="{chart_x:.1f}" y1="{axis_top - 4:.1f}" x2="{chart_x:.1f}" y2="{axis_bot - 6:.1f}" stroke="{AXIS}" stroke-width="1"/>')

        bar_h = 9.0
        bar_gap = 2.5
        stack_h = bar_h * 3.0 + bar_gap * 2.0
        for i, (name, meta, rs_ms, cyc_ms, wb_ms, vs_wb) in enumerate(rows):
            ry = axis_top + i * row_step + (row_step - stack_h - 14.0) * 0.5
            if i > 0:
                sep_y = axis_top + i * row_step - 4.0
                el.append(f'<line x1="{px + 18:.1f}" y1="{sep_y:.1f}" x2="{px + pw - 18:.1f}" y2="{sep_y:.1f}" stroke="{GRID}" stroke-width="0.8" stroke-dasharray="2,3"/>')

            mid_y = ry + stack_h * 0.5
            el.append(tx(px + 20, mid_y - 2, name, size=12, fill=TEXT_BODY, weight="600"))
            el.append(tx(px + 20, mid_y + 13, meta, size=10, fill=TEXT_MUTED, family=FONT_MONO))

            # ratshade bar
            rw = max(2.0, (rs_ms / x_max) * chart_w)
            el.append(f'<rect x="{chart_x:.1f}" y="{ry:.1f}" width="{rw:.1f}" height="{bar_h:.1f}" rx="2.5" fill="{CYAN}"/>')
            el.append(tx(chart_x + rw + 5, ry + bar_h * 0.88, f"{rs_ms:.1f}", size=9, fill=CYAN, weight="600", family=FONT_MONO))

            # Blender Cycles 1spp bar
            cw = max(2.0, (cyc_ms / x_max) * chart_w)
            cy_bar = ry + bar_h + bar_gap
            el.append(f'<rect x="{chart_x:.1f}" y="{cy_bar:.1f}" width="{cw:.1f}" height="{bar_h:.1f}" rx="2.5" fill="{ORANGE}" fill-opacity="0.92"/>')
            el.append(tx(chart_x + cw + 5, cy_bar + bar_h * 0.88, f"{cyc_ms:.1f}", size=9, fill=ORANGE, family=FONT_MONO))

            # Blender Workbench AA=OFF bar
            ww = max(2.0, (wb_ms / x_max) * chart_w)
            wy_bar = cy_bar + bar_h + bar_gap
            el.append(f'<rect x="{chart_x:.1f}" y="{wy_bar:.1f}" width="{ww:.1f}" height="{bar_h:.1f}" rx="2.5" fill="{VIOLET}" fill-opacity="0.9"/>')
            el.append(tx(chart_x + ww + 5, wy_bar + bar_h * 0.88, f"{wb_ms:.1f}", size=9, fill=VIOLET, family=FONT_MONO))

            # Speedup vs WB AA=OFF pill
            el.append(pill(px + pw - 20 - pill_w, mid_y - 10, pill_w, 20, vs_wb, size=10))

    # Left Panel: OBJ / PLY Clay (6 models incl. torus_2m)
    clay_rows = [
        ("stanford-bunny", "OBJ · 69k tris", 119.0, 662.3, 777.9, "6.5×"),
        ("nefertiti", "OBJ · 100k tris", 147.8, 670.9, 797.4, "5.4×"),
        ("armadillo", "OBJ · 100k tris", 149.6, 674.1, 805.0, "5.4×"),
        ("xyzrgb_dragon", "OBJ · 250k tris", 273.0, 732.8, 883.7, "3.2×"),
        ("torus_500k", "PLY · 501k tris", 363.5, 743.5, 920.7, "2.5×"),
        ("torus_2m", "PLY · 2.0M tris", 1224.8, 1033.1, 1491.0, "1.2×"),
    ]
    draw_hbar_panel(
        32, 82, 558, 408,
        "OBJ / PLY Clay Models",
        "pill = speedup vs WB",
        clay_rows,
        x_max=1650.0,
        ticks=[0, 300, 600, 900, 1200, 1500],
        row_step=54.0,
        label_w=124.0,
    )

    # Right Panel: glTF .glb & Blender .blend PBR (6 models)
    pbr_rows = [
        ("BoxTextured", ".glb · 1×256 PNG", 132.3, 753.3, 967.1, "7.3×"),
        ("BoxTextured 3.6", ".blend · ext tex", 141.0, 613.6, 838.0, "5.9×"),
        ("Avocado", ".glb · 3×2K PNG", 277.2, 831.6, 1052.5, "3.8×"),
        ("BoomBox", ".glb · 4×2K PNG", 325.0, 876.9, 1031.2, "3.2×"),
        ("DamagedHelmet", ".glb · 5×2K JPG", 671.7, 923.9, 1045.4, "1.6×"),
        ("Helmet 3.6 zst", ".blend · 3.6 MiB", 699.7, 756.0, 884.2, "1.3×"),
    ]
    draw_hbar_panel(
        610, 82, 558, 408,
        "glTF .glb & Blender .blend PBR",
        "pill = speedup vs WB",
        pbr_rows,
        x_max=1250.0,
        ticks=[0, 250, 500, 750, 1000, 1250],
        row_step=54.0,
        label_w=132.0,
    )

    # Bottom Strip: Static Binary Footprint (log10 comparison)
    bx, by, bw, bh = 32, 506, 1136, 102
    el.append(f'<rect x="{bx}" y="{by}" width="{bw}" height="{bh}" rx="10" fill="{BG_PANEL}" stroke="{BORDER}" stroke-width="1"/>')
    el.append(tx(bx + 20, by + 25, "Static Binary Footprint (log₁₀ scale, MiB)", size=13, fill=TEXT_TITLE, weight="600"))
    el.append(tx(bx + bw - 20, by + 25, "EEVEE 1spp (CPU no-shadow): 1.57–2.65 s cold  ·  Persistent GPU (Tesla T4): WB 39–73 ms / EEVEE 107–178 ms/frame", size=10, fill=TEXT_MUTED, anchor="end"))

    fx0 = bx + 200
    fw = 700.0
    # log10 range from 0.2 MiB to 2000 MiB (4 decades)
    lmin, lmax = math.log10(0.2), math.log10(2000.0)

    def lx(mib: float) -> float:
        return fx0 + ((math.log10(mib) - lmin) / (lmax - lmin)) * fw

    for tick in [0.5, 1, 10, 100, 1000]:
        gx = lx(tick)
        el.append(f'<line x1="{gx:.1f}" y1="{by + 37}" x2="{gx:.1f}" y2="{by + 82}" stroke="{GRID}" stroke-width="1"/>')
        lbl = f"{tick}" if tick < 1 else f"{int(tick)}"
        el.append(tx(gx, by + 94, f"{lbl} MiB", size=9, fill=TEXT_MUTED, anchor="middle", family=FONT_MONO))

    # ratshade v1.1.0 bar (1.69 MiB)
    ry1 = by + 40
    el.append(tx(bx + 20, ry1 + 11, "ratshade_o3 v1.1.0", size=11, fill=CYAN, weight="600"))
    w_rat = lx(1.69) - fx0
    el.append(f'<rect x="{fx0:.1f}" y="{ry1:.1f}" width="{w_rat:.1f}" height="14" rx="3" fill="{CYAN}"/>')
    el.append(tx(fx0 + w_rat + 8, ry1 + 11, "1.69 MiB  (1,772,496 B · 0 DT_NEEDED)", size=10, fill=CYAN, family=FONT_MONO))

    # Blender 3.6.23 bar (1,378 MiB = 1.3 GiB)
    ry2 = by + 62
    el.append(tx(bx + 20, ry2 + 11, "Headless Blender 3.6.23", size=11, fill=ORANGE, weight="600"))
    w_bl = lx(1378.0) - fx0
    el.append(f'<rect x="{fx0:.1f}" y="{ry2:.1f}" width="{w_bl:.1f}" height="14" rx="3" fill="{ORANGE}" fill-opacity="0.9"/>')
    el.append(tx(fx0 + w_bl + 8, ry2 + 11, "1.3 GiB  (1,378 MiB)", size=10, fill=ORANGE, family=FONT_MONO))

    # Callout pill on far right
    el.append(pill(bx + bw - 134, by + 47, 114, 28, "815× smaller", size=12))

    return svg_shell(W, H, "Cold-Start Render Time: ratshade vs Headless Blender 3.6.23 (Workbench, Cycles CPU)", el)


def build_scaling_crates_svg() -> str:
    W, H = 1200, 682
    el: list[str] = []

    # Header
    el.append(tx(32, 42, "Mesh Scaling Curve, v1.1.0 Throughput Gains & Proved Crate Benchmarks", size=20, fill=TEXT_TITLE, weight="700"))
    el.append(tx(32, 65, "Unified v1.1.0 run  ·  AMD EPYC 7K62  ·  7/7 crates AnTT proved = True  ·  308 #[total]  ·  0 axioms", size=12, fill=TEXT_MUTED))

    # ── Left Panel: Triangle Scaling Curve (69k -> 500k tris) ──
    lx, ly, lw, lh = 32, 86, 560, 568
    el.append(f'<rect x="{lx}" y="{ly}" width="{lw}" height="{lh}" rx="10" fill="{BG_PANEL}" stroke="{BORDER}" stroke-width="1"/>')
    el.append(tx(lx + 22, ly + 30, "Triangle Scaling Curve (OBJ / PLY Clay)", size=15, fill=TEXT_TITLE, weight="600"))
    el.append(tx(lx + 22, ly + 49, "800×600 cold-start render-only · v1.1.0 · 1w + 5r median", size=11, fill=TEXT_MUTED))

    # Legend inside left panel (clean 2x2 grid)
    lg_y1 = ly + 69
    lg_y2 = ly + 86
    el.append(f'<line x1="{lx + 22}" y1="{lg_y1}" x2="{lx + 46}" y2="{lg_y1}" stroke="{VIOLET}" stroke-width="2.5"/>')
    el.append(f'<circle cx="{lx + 34}" cy="{lg_y1}" r="3.4" fill="{VIOLET}"/>')
    el.append(tx(lx + 53, lg_y1 + 4, "Blender Workbench AA=OFF (llvmpipe)", size=11, fill=TEXT_BODY))

    el.append(f'<line x1="{lx + 305}" y1="{lg_y1}" x2="{lx + 329}" y2="{lg_y1}" stroke="{ORANGE}" stroke-width="2.5"/>')
    el.append(f'<circle cx="{lx + 317}" cy="{lg_y1}" r="3.4" fill="{ORANGE}"/>')
    el.append(tx(lx + 336, lg_y1 + 4, "Blender Cycles 1spp", size=11, fill=TEXT_BODY))

    el.append(f'<line x1="{lx + 22}" y1="{lg_y2}" x2="{lx + 46}" y2="{lg_y2}" stroke="{INDIGO}" stroke-width="2.3" stroke-dasharray="5,3"/>')
    el.append(f'<circle cx="{lx + 34}" cy="{lg_y2}" r="3.4" fill="{INDIGO}"/>')
    el.append(tx(lx + 53, lg_y2 + 4, "ratshade 1-thread", size=11, fill=TEXT_BODY))

    el.append(f'<line x1="{lx + 305}" y1="{lg_y2}" x2="{lx + 329}" y2="{lg_y2}" stroke="{CYAN}" stroke-width="3"/>')
    el.append(f'<circle cx="{lx + 317}" cy="{lg_y2}" r="3.4" fill="{CYAN}"/>')
    el.append(tx(lx + 336, lg_y2 + 4, "ratshade auto", size=11, fill=TEXT_BODY))

    # Plot box
    cx0, cy0 = lx + 62, ly + 114
    cw, ch = lw - 92, 372
    x_max = 530_000.0
    y_max = 1050.0

    def sx(tris: float) -> float:
        return cx0 + (tris / x_max) * cw

    def sy(ms: float) -> float:
        return cy0 + ch - (ms / y_max) * ch

    # Horizontal grid
    for yt in [0, 200, 400, 600, 800, 1000]:
        gy = sy(yt)
        el.append(f'<line x1="{cx0}" y1="{gy:.1f}" x2="{cx0 + cw}" y2="{gy:.1f}" stroke="{GRID}" stroke-width="1"/>')
        el.append(tx(cx0 - 10, gy + 4, f"{yt}", size=10, fill=TEXT_MUTED, anchor="end", family=FONT_MONO))
    el.append(tx(cx0 - 10, cy0 - 10, "ms", size=10, fill=TEXT_MUTED, anchor="end"))

    # Vertical grid
    for xt in [0, 100_000, 200_000, 300_000, 400_000, 500_000]:
        gx = sx(xt)
        el.append(f'<line x1="{gx:.1f}" y1="{cy0}" x2="{gx:.1f}" y2="{cy0 + ch}" stroke="{GRID}" stroke-width="1"/>')
        lbl = "0" if xt == 0 else f"{xt // 1000}k"
        el.append(tx(gx, cy0 + ch + 18, lbl, size=10, fill=TEXT_MUTED, anchor="middle", family=FONT_MONO))
    el.append(tx(cx0 + cw / 2.0, cy0 + ch + 38, "Triangle Count", size=11, fill=TEXT_MUTED, anchor="middle"))

    # Axes
    el.append(f'<line x1="{cx0}" y1="{cy0}" x2="{cx0}" y2="{cy0 + ch}" stroke="{AXIS}" stroke-width="1.2"/>')
    el.append(f'<line x1="{cx0}" y1="{cy0 + ch}" x2="{cx0 + cw}" y2="{cy0 + ch}" stroke="{AXIS}" stroke-width="1.2"/>')

    pts_wb = [(69451, 777.9), (99938, 797.4), (99976, 805.0), (249882, 883.7), (500556, 920.7)]
    pts_bl = [(69451, 662.3), (99938, 670.9), (99976, 674.1), (249882, 732.8), (500556, 743.5)]
    pts_1t = [(69451, 214.3), (99938, 254.3), (99976, 247.9), (249882, 386.3), (500556, 582.6)]
    pts_au = [(69451, 119.0), (99938, 147.8), (99976, 149.6), (249882, 273.0), (500556, 363.5)]

    def poly_str(pts: list[tuple[int, float]]) -> str:
        return " ".join(f"{sx(x):.1f},{sy(y):.1f}" for x, y in pts)

    # Shaded area under ratshade auto
    area_pts = (
        f"M {sx(pts_au[0][0]):.1f},{sy(0):.1f} "
        + " ".join(f"L {sx(x):.1f},{sy(y):.1f}" for x, y in pts_au)
        + f" L {sx(pts_au[-1][0]):.1f},{sy(0):.1f} Z"
    )
    el.append(f'<path d="{area_pts}" fill="url(#area-cyan)"/>')

    # Vertical speedup gap guide vs WB AA=OFF at bunny (69k) & torus_500k (501k)
    for tx_val, y_lo, y_hi, y_pill, badge_lbl in [
        (69451, 119.0, 777.9, 448.0, "6.5×"),
        (500556, 363.5, 920.7, 658.0, "2.5×"),
    ]:
        gx = sx(tx_val)
        el.append(f'<line x1="{gx:.1f}" y1="{sy(y_hi) + 7:.1f}" x2="{gx:.1f}" y2="{sy(y_lo) - 7:.1f}" stroke="{EMERALD}" stroke-width="1.2" stroke-dasharray="3,3" stroke-opacity="0.75"/>')
        el.append(pill(gx - 24, sy(y_pill) - 10, 48, 20, badge_lbl, size=10))

    # Lines
    el.append(f'<polyline points="{poly_str(pts_wb)}" fill="none" stroke="{VIOLET}" stroke-width="2.5" stroke-linejoin="round" stroke-linecap="round"/>')
    el.append(f'<polyline points="{poly_str(pts_bl)}" fill="none" stroke="{ORANGE}" stroke-width="2.5" stroke-linejoin="round" stroke-linecap="round"/>')
    el.append(f'<polyline points="{poly_str(pts_1t)}" fill="none" stroke="{INDIGO}" stroke-width="2.2" stroke-dasharray="6,3.5" stroke-linejoin="round" stroke-linecap="round"/>')
    el.append(f'<polyline points="{poly_str(pts_au)}" fill="none" stroke="{CYAN}" stroke-width="3" stroke-linejoin="round" stroke-linecap="round"/>')

    # Markers
    for x, y in pts_wb:
        el.append(f'<circle cx="{sx(x):.1f}" cy="{sy(y):.1f}" r="4.0" fill="{VIOLET}" stroke="{BG_PANEL}" stroke-width="1.2"/>')
    for x, y in pts_bl:
        el.append(f'<circle cx="{sx(x):.1f}" cy="{sy(y):.1f}" r="4.0" fill="{ORANGE}" stroke="{BG_PANEL}" stroke-width="1.2"/>')
    for x, y in pts_1t:
        el.append(f'<circle cx="{sx(x):.1f}" cy="{sy(y):.1f}" r="3.8" fill="{INDIGO}" stroke="{BG_PANEL}" stroke-width="1.2"/>')
    for x, y in pts_au:
        el.append(f'<circle cx="{sx(x):.1f}" cy="{sy(y):.1f}" r="4.4" fill="{CYAN}" stroke="{BG_PANEL}" stroke-width="1.4"/>')

    # Non-overlapping point value labels — WB AA=OFF (above violet line)
    el.append(tx(sx(69451) - 4, sy(777.9) - 10, "778", size=10, fill=VIOLET, weight="600", anchor="end", family=FONT_MONO))
    el.append(tx(sx(99976) - 2, sy(805.0) - 14, "797–805", size=9, fill=VIOLET, anchor="start", family=FONT_MONO))
    el.append(tx(sx(249882), sy(883.7) - 10, "884", size=10, fill=VIOLET, weight="600", anchor="middle", family=FONT_MONO))
    el.append(tx(sx(500556) - 2, sy(920.7) - 10, "921", size=10, fill=VIOLET, weight="600", anchor="end", family=FONT_MONO))

    # Cycles 1spp labels (below orange line)
    el.append(tx(sx(69451) - 6, sy(662.3) + 14, "662", size=9, fill=ORANGE, weight="600", anchor="end", family=FONT_MONO))
    el.append(tx(sx(99976) + 8, sy(674.1) + 14, "671–674", size=9, fill=ORANGE, anchor="start", family=FONT_MONO))
    el.append(tx(sx(249882), sy(732.8) + 15, "733", size=9, fill=ORANGE, weight="600", anchor="middle", family=FONT_MONO))
    el.append(tx(sx(500556) - 6, sy(743.5) + 15, "744", size=9, fill=ORANGE, weight="600", anchor="end", family=FONT_MONO))

    # ratshade 1t labels
    el.append(tx(sx(69451) - 6, sy(214.3) - 8, "214", size=9, fill=INDIGO, anchor="end", family=FONT_MONO))
    el.append(tx(sx(249882), sy(386.3) - 10, "386", size=9, fill=INDIGO, anchor="middle", family=FONT_MONO))
    el.append(tx(sx(500556) - 8, sy(582.6) + 15, "583", size=10, fill=INDIGO, weight="600", anchor="end", family=FONT_MONO))

    # ratshade auto labels
    el.append(tx(sx(69451) - 4, sy(119.0) + 16, "119", size=10, fill=CYAN, weight="600", anchor="end", family=FONT_MONO))
    el.append(tx(sx(99976) + 8, sy(149.6) + 15, "148–150", size=10, fill=CYAN, anchor="start", family=FONT_MONO))
    el.append(tx(sx(249882), sy(273.0) + 17, "273", size=10, fill=CYAN, weight="600", anchor="middle", family=FONT_MONO))
    el.append(tx(sx(500556) - 6, sy(363.5) + 17, "364", size=10, fill=CYAN, weight="600", anchor="end", family=FONT_MONO))

    # Model callouts along bottom of plot card (zero overlap with nefertiti/armadillo!)
    callout_y = ly + 540
    el.append(f'<line x1="{lx + 22}" y1="{callout_y - 16}" x2="{lx + lw - 22}" y2="{callout_y - 16}" stroke="{GRID}" stroke-width="1"/>')
    model_notes = [
        (69451, "bunny", "69k"),
        (165000, "nefertiti / armadillo", "100k each"),
        (249882, "dragon", "250k"),
        (465000, "torus_500k", "501k"),
    ]
    for mx, mname, msub in model_notes:
        px_m = sx(mx)
        el.append(tx(px_m, callout_y + 1, mname, size=10, fill=TEXT_BODY, weight="600", anchor="middle"))
        el.append(tx(px_m, callout_y + 14, msub, size=9, fill=TEXT_MUTED, anchor="middle", family=FONT_MONO))

    # ── Right-Top Panel: v1.1.0 Speedups (Normalized Baseline = 100%, ALL 7 rows) ──
    rx, ry, rw, rh = 612, 86, 556, 266
    el.append(f'<rect x="{rx}" y="{ry}" width="{rw}" height="{rh}" rx="10" fill="{BG_PANEL}" stroke="{BORDER}" stroke-width="1"/>')
    el.append(tx(rx + 20, ry + 25, "v1.1.0 Runtime & Parallel Gains", size=14, fill=TEXT_TITLE, weight="600"))
    el.append(tx(rx + rw - 20, ry + 24, "Normalized to baseline = 100%", size=10, fill=TEXT_MUTED, anchor="end"))

    v11_rows = [
        ("--batch --jobs 4 vs -j 1", "662 → 310 ms", 309.66 / 661.90, "-53.2% · 2.14×"),
        ("DamagedHelmet .glb (1t)", "3,187 → 2,810 ms", 2810.17 / 3187.20, "-11.8% · 1.13×"),
        ("stanford-bunny clay (1t)", "422 → 383 ms", 382.64 / 422.04, "-9.3% · 1.10×"),
        ("--serve-jsonl (20× bunny)", "2,380 → 2,163 ms", 2162.65 / 2379.88, "-9.1% · 1.10×"),
        ("DamagedHelmet .glb (auto)", "794 → 760 ms", 760.21 / 793.59, "-4.2% · 1.04×"),
        ("Helmet 5.2 Zstd (auto)", "816 → 786 ms", 785.57 / 816.22, "-3.8% · 1.04×"),
        ("torus_500k clay 1200×900", "420 → 408 ms", 408.08 / 419.68, "-2.8% · 1.03×"),
    ]
    v_label_w = 178.0
    v_badge_w = 100.0
    v_bar_x = rx + 20 + v_label_w
    v_bar_w = rw - 40 - v_label_w - v_badge_w - 14
    v_start_y = ry + 45
    v_step = 30.5

    # Baseline 100% dashed reference line
    el.append(f'<line x1="{v_bar_x + v_bar_w:.1f}" y1="{v_start_y - 5}" x2="{v_bar_x + v_bar_w:.1f}" y2="{v_start_y + len(v11_rows) * v_step - 6}" stroke="{SLATE_BAR}" stroke-width="1" stroke-dasharray="3,2"/>')
    for i, (label, ms_txt, ratio, badge) in enumerate(v11_rows):
        iy = v_start_y + i * v_step
        el.append(tx(rx + 20, iy + 8, label, size=11, fill=TEXT_BODY, weight="600"))
        el.append(tx(rx + 20, iy + 20, ms_txt, size=9, fill=TEXT_MUTED, family=FONT_MONO))
        # Baseline track (100%)
        el.append(f'<rect x="{v_bar_x:.1f}" y="{iy + 4:.1f}" width="{v_bar_w:.1f}" height="12" rx="3" fill="{SLATE_BAR}" fill-opacity="0.38"/>')
        # v1.1.0 filled bar
        el.append(f'<rect x="{v_bar_x:.1f}" y="{iy + 4:.1f}" width="{v_bar_w * ratio:.1f}" height="12" rx="3" fill="{CYAN}"/>')
        el.append(pill(rx + rw - 20 - v_badge_w, iy, v_badge_w, 20, badge, size=9))

    # ── Right-Bottom Panel: Standalone Proved Crates Throughput (log10) ──
    cx, cy_p, cw_p, ch_p = 612, 368, 556, 286
    el.append(f'<rect x="{cx}" y="{cy_p}" width="{cw_p}" height="{ch_p}" rx="10" fill="{BG_PANEL}" stroke="{BORDER}" stroke-width="1"/>')
    el.append(tx(cx + 20, cy_p + 26, "Standalone Proved Crates (MiB/s)", size=14, fill=TEXT_TITLE, weight="600"))
    el.append(tx(cx + cw_p - 20, cy_p + 25, "v1.1.0 · log₁₀ scale · higher is faster", size=10, fill=TEXT_MUTED, anchor="end"))

    # Small crate color legend
    cleg_y = cy_p + 43
    for ox, col, cname in [(0, EMERALD, "zstd_dec"), (84, CYAN, "img_dec"), (164, VIOLET, "png_out")]:
        el.append(f'<rect x="{cx + 20 + ox}" y="{cleg_y - 8}" width="9" height="9" rx="2" fill="{col}"/>')
        el.append(tx(cx + 33 + ox, cleg_y, cname, size=10, fill=TEXT_MUTED, family=FONT_MONO))

    crate_rows = [
        ("zstd_dec · BoomBox (4t)", 1495.8, EMERALD),
        ("img_dec · BMP 1024²", 854.9, CYAN),
        ("img_dec · TGA raw 1024²", 382.1, CYAN),
        ("img_dec · PNG 800×600", 263.7, CYAN),
        ("img_dec · JPEG SOF0 2048²", 55.8, CYAN),
        ("img_dec · HDR 1024×512", 46.8, CYAN),
        ("png_out · RGBA8 2048²", 42.1, VIOLET),
        ("png_out · RGB8 2048²", 36.9, VIOLET),
        ("img_dec · JPEG SOF2 2048²", 30.1, CYAN),
    ]
    c_lbl_w = 186.0
    c_bar_x = cx + 20 + c_lbl_w
    c_bar_w = cw_p - 40 - c_lbl_w - 72
    c_top = cy_p + 58
    c_step = 22.0
    c_bot = c_top + len(crate_rows) * c_step

    cmin, cmax = math.log10(10.0), math.log10(2000.0)

    def clx(v: float) -> float:
        return c_bar_x + ((math.log10(v) - cmin) / (cmax - cmin)) * c_bar_w

    for tk in [10, 50, 100, 500, 1500]:
        gx = clx(tk)
        el.append(f'<line x1="{gx:.1f}" y1="{c_top - 4}" x2="{gx:.1f}" y2="{c_bot - 4}" stroke="{GRID}" stroke-width="1"/>')
        el.append(tx(gx, c_bot + 12, f"{tk}", size=9, fill=TEXT_MUTED, anchor="middle", family=FONT_MONO))
    el.append(f'<line x1="{c_bar_x:.1f}" y1="{c_top - 4}" x2="{c_bar_x:.1f}" y2="{c_bot - 4}" stroke="{AXIS}" stroke-width="1"/>')

    for i, (label, val, col) in enumerate(crate_rows):
        iy = c_top + i * c_step
        bw_c = max(3.0, clx(val) - c_bar_x)
        el.append(tx(cx + 20, iy + 11, label, size=10, fill=TEXT_BODY, family=FONT_MONO))
        el.append(f'<rect x="{c_bar_x:.1f}" y="{iy + 1:.1f}" width="{bw_c:.1f}" height="13" rx="3" fill="{col}" fill-opacity="0.92"/>')
        val_txt = f"{val:,.1f} MiB/s" if val >= 1000 else f"{val:.1f} MiB/s"
        el.append(tx(c_bar_x + bw_c + 6, iy + 11, val_txt, size=9, fill=col, weight="600", family=FONT_MONO))

    return svg_shell(W, H, "Mesh Scaling Curve, v1.1.0 Throughput Gains & Proved Crate Benchmarks", el)


def main() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    p1 = OUT_DIR / "bench_blender_compare.svg"
    p2 = OUT_DIR / "bench_scaling_crates.svg"
    p1.write_text(build_blender_compare_svg(), encoding="utf-8")
    p2.write_text(build_scaling_crates_svg(), encoding="utf-8")
    print(f"Wrote {p1} ({p1.stat().st_size} B)")
    print(f"Wrote {p2} ({p2.stat().st_size} B)")


if __name__ == "__main__":
    main()
