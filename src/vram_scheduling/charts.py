"""Zero-dependency publication-grade English SVG chart generators."""

from __future__ import annotations

from pathlib import Path
from typing import Sequence

from .model import (
    BATCH_SWEEP_GRID,
    DEFAULT_COST_PARAMS,
    STRATEGIES,
    CostParameters,
    compute_shapley_attribution,
    run_batch_sensitivity,
    run_strategy_comparison,
)


def render_fig1_batching_svg(cost: CostParameters = DEFAULT_COST_PARAMS) -> str:
    """Render Figure 1: Batch size vs. changeover overhead & effective utilization."""
    rows = run_batch_sensitivity(BATCH_SWEEP_GRID, cost)
    W, H = 820, 440
    left, right, top, bottom = 78, 78, 58, 66
    pw = W - left - right
    ph = H - top - bottom

    x_min, x_max = 0.5, 20.8
    y1_min, y1_max = 0.0, 32.0  # Changeover overhead %
    y2_min, y2_max = 48.0, 78.0  # Effective utilization %

    def sx(b: float) -> float:
        return left + (b - x_min) / (x_max - x_min) * pw

    def sy1(val: float) -> float:
        return top + ph - (val - y1_min) / (y1_max - y1_min) * ph

    def sy2(val: float) -> float:
        return top + ph - (val - y2_min) / (y2_max - y2_min) * ph

    lines: list[str] = [
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" width="{W}" height="{H}">',
        '<style>',
        '  text { font-family: "DejaVu Sans", "Helvetica Neue", Arial, sans-serif; fill: #111111; }',
        '  .title { font-size: 14.5px; font-weight: 700; }',
        '  .subtitle { font-size: 11px; fill: #444444; }',
        '  .axis-label { font-size: 11.5px; font-weight: 600; }',
        '  .tick { font-size: 10.5px; fill: #222222; }',
        '  .annot { font-size: 9.8px; font-weight: 600; }',
        '  .legend { font-size: 10.5px; }',
        '</style>',
        f'<rect x="0" y="0" width="{W}" height="{H}" fill="#FFFFFF"/>',
        # Title
        f'<text x="{W/2:.1f}" y="24" text-anchor="middle" class="title">'
        'Effect of Homogeneous Batch Size on Changeover Overhead and Effective Utilization</text>',
        f'<text x="{W/2:.1f}" y="42" text-anchor="middle" class="subtitle">'
        'Parameterized simulation (H = 18 h/day, s = 3 min, &#964; = 8 min, k = 1.00, o = 0.02, &#961; = 0.75)</text>',
        # Practical saturation band b=5..10
        f'<rect x="{sx(5):.1f}" y="{top}" width="{sx(10)-sx(5):.1f}" height="{ph}" '
        'fill="#E8F4F8" opacity="0.75"/>',
        f'<text x="{(sx(5)+sx(10))/2:.1f}" y="{top+16}" text-anchor="middle" '
        'class="annot" fill="#0B5394">Practical Band (b = 5&#8211;10)</text>',
    ]

    # Gridlines (horizontal aligned with left axis ticks)
    for yv in [0, 5, 10, 15, 20, 25, 30]:
        yy = sy1(yv)
        lines.append(
            f'<line x1="{left}" y1="{yy:.1f}" x2="{left+pw}" y2="{yy:.1f}" '
            'stroke="#DCE2E8" stroke-dasharray="4,3" stroke-width="1"/>'
        )
        lines.append(
            f'<text x="{left-10}" y="{yy+3.5:.1f}" text-anchor="end" class="tick">{yv}%</text>'
        )

    # Right axis ticks
    for yv in [50, 55, 60, 65, 70, 75]:
        yy = sy2(yv)
        lines.append(
            f'<line x1="{left+pw}" y1="{yy:.1f}" x2="{left+pw+5}" y2="{yy:.1f}" stroke="#222222" stroke-width="1"/>'
        )
        lines.append(
            f'<text x="{left+pw+10}" y="{yy+3.5:.1f}" text-anchor="start" class="tick">{yv}%</text>'
        )

    # X-axis ticks
    for xv in [1, 2, 3, 5, 8, 10, 15, 20]:
        xx = sx(xv)
        lines.append(
            f'<line x1="{xx:.1f}" y1="{top}" x2="{xx:.1f}" y2="{top+ph}" '
            'stroke="#ECEFF2" stroke-dasharray="3,3" stroke-width="1"/>'
        )
        lines.append(
            f'<line x1="{xx:.1f}" y1="{top+ph}" x2="{xx:.1f}" y2="{top+ph+5}" stroke="#222222" stroke-width="1"/>'
        )
        lines.append(
            f'<text x="{xx:.1f}" y="{top+ph+19}" text-anchor="middle" class="tick">{xv}</text>'
        )

    # Plot frame
    lines.append(
        f'<rect x="{left}" y="{top}" width="{pw}" height="{ph}" fill="none" stroke="#222222" stroke-width="1.2"/>'
    )

    # Polyline 1: Changeover overhead (%) - burnt orange #D55E00
    pts1 = " ".join(f"{sx(r.batch_size):.1f},{sy1(r.changeover_overhead_pct):.1f}" for r in rows)
    lines.append(
        f'<polyline fill="none" stroke="#D55E00" stroke-width="2.6" points="{pts1}"/>'
    )

    # Polyline 2: Effective utilization (%) - deep blue #0072B2
    pts2 = " ".join(f"{sx(r.batch_size):.1f},{sy2(r.effective_utilization_pct):.1f}" for r in rows)
    lines.append(
        f'<polyline fill="none" stroke="#0072B2" stroke-width="2.6" points="{pts2}"/>'
    )

    # Markers and key data labels
    label_bs = {1, 5, 10, 20}
    for r in rows:
        xx = sx(r.batch_size)
        y1 = sy1(r.changeover_overhead_pct)
        y2 = sy2(r.effective_utilization_pct)
        lines.append(
            f'<circle cx="{xx:.1f}" cy="{y1:.1f}" r="4.3" fill="#D55E00" stroke="#FFFFFF" stroke-width="1.2"/>'
        )
        lines.append(
            f'<rect x="{xx-4:.1f}" y="{y2-4:.1f}" width="8" height="8" fill="#0072B2" stroke="#FFFFFF" stroke-width="1.2"/>'
        )
        if r.batch_size in label_bs:
            dx1 = 10 if r.batch_size == 1 else 0
            dy1 = -10 if r.batch_size != 1 else -9
            anchor1 = "start" if r.batch_size == 1 else "middle"
            lines.append(
                f'<text x="{xx+dx1:.1f}" y="{y1+dy1:.1f}" text-anchor="{anchor1}" '
                f'class="annot" fill="#A63F00">{r.changeover_overhead_pct:.2f}%</text>'
            )
            dx2 = 10 if r.batch_size == 1 else 0
            dy2 = 17 if r.batch_size == 1 else -11
            anchor2 = "start" if r.batch_size == 1 else "middle"
            lines.append(
                f'<text x="{xx+dx2:.1f}" y="{y2+dy2:.1f}" text-anchor="{anchor2}" '
                f'class="annot" fill="#004C78">{r.effective_utilization_pct:.2f}%</text>'
            )

    # Axis titles
    lines.append(
        f'<text x="{left+pw/2:.1f}" y="{H-14}" text-anchor="middle" class="axis-label">'
        'Homogeneous Batch Size b (consecutive same-model tasks per changeover)</text>'
    )
    lines.append(
        f'<text x="20" y="{top+ph/2:.1f}" text-anchor="middle" class="axis-label" '
        f'fill="#A63F00" transform="rotate(-90 20 {top+ph/2:.1f})">Changeover Overhead Share &#966; (%)</text>'
    )
    lines.append(
        f'<text x="{W-18}" y="{top+ph/2:.1f}" text-anchor="middle" class="axis-label" '
        f'fill="#004C78" transform="rotate(90 {W-18} {top+ph/2:.1f})">Effective Utilization &#951; (% of 24 h)</text>'
    )

    # Legend box (clean center-right area where curves are flat and well separated)
    lx, ly = left + pw - 260, top + ph * 0.45
    lines.append(
        f'<rect x="{lx:.1f}" y="{ly:.1f}" width="246" height="54" rx="4" '
        'fill="#FFFFFF" stroke="#CCCCCC" stroke-width="1"/>'
    )
    lines.append(
        f'<line x1="{lx+12:.1f}" y1="{ly+18:.1f}" x2="{lx+36:.1f}" y2="{ly+18:.1f}" stroke="#D55E00" stroke-width="2.6"/>'
    )
    lines.append(
        f'<circle cx="{lx+24:.1f}" cy="{ly+18:.1f}" r="3.8" fill="#D55E00"/>'
    )
    lines.append(
        f'<text x="{lx+44:.1f}" y="{ly+22:.1f}" class="legend">Changeover Overhead Share &#966; (%)</text>'
    )
    lines.append(
        f'<line x1="{lx+12:.1f}" y1="{ly+38:.1f}" x2="{lx+36:.1f}" y2="{ly+38:.1f}" stroke="#0072B2" stroke-width="2.6"/>'
    )
    lines.append(
        f'<rect x="{lx+20.5:.1f}" y="{ly+34.5:.1f}" width="7" height="7" fill="#0072B2"/>'
    )
    lines.append(
        f'<text x="{lx+44:.1f}" y="{ly+42:.1f}" class="legend">Effective Utilization &#951; (%)</text>'
    )

    lines.append("</svg>")
    return "\n".join(lines)


def render_fig2_attribution_svg(cost: CostParameters = DEFAULT_COST_PARAMS) -> str:
    """Render Figure 2: Two-panel strategy efficiency & exact Shapley attribution."""
    strats = run_strategy_comparison(STRATEGIES, cost)
    sh_ad = compute_shapley_attribution(STRATEGIES[0], STRATEGIES[3], cost, "A -> D")
    sh_bc = compute_shapley_attribution(STRATEGIES[1], STRATEGIES[2], cost, "B -> C")

    W, H = 860, 410
    lines: list[str] = [
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" width="{W}" height="{H}">',
        '<style>',
        '  text { font-family: "DejaVu Sans", "Helvetica Neue", Arial, sans-serif; fill: #111111; }',
        '  .main-title { font-size: 14px; font-weight: 700; }',
        '  .panel-title { font-size: 11.8px; font-weight: 700; }',
        '  .axis-label { font-size: 10.5px; font-weight: 600; }',
        '  .tick { font-size: 9.8px; fill: #222222; }',
        '  .val { font-size: 9.2px; font-weight: 700; }',
        '  .legend { font-size: 9.8px; }',
        '</style>',
        f'<rect x="0" y="0" width="{W}" height="{H}" fill="#FFFFFF"/>',
        f'<text x="{W/2:.1f}" y="22" text-anchor="middle" class="main-title">'
        'Calendar Utilization vs. Within-Window Efficiency and Exact Shapley Attribution</text>',
    ]

    # ---------- PANEL A (Left): Grouped bars for Strategies A-D ----------
    p1_l, p1_t, p1_w, p1_h = 56, 66, 355, 265
    lines.append(
        f'<text x="{p1_l+p1_w/2:.1f}" y="48" text-anchor="middle" class="panel-title">'
        '(a) Calendar Utilization &#951; vs. Within-Window Efficiency &#951;<tspan dy="3" font-size="8.5">win</tspan></text>'
    )

    def py1(val: float) -> float:
        return p1_t + p1_h - (val / 105.0) * p1_h

    for yv in [0, 20, 40, 60, 80, 100]:
        yy = py1(yv)
        lines.append(
            f'<line x1="{p1_l}" y1="{yy:.1f}" x2="{p1_l+p1_w}" y2="{yy:.1f}" '
            'stroke="#E2E7EC" stroke-dasharray="3,3" stroke-width="1"/>'
        )
        lines.append(
            f'<text x="{p1_l-8}" y="{yy+3.2:.1f}" text-anchor="end" class="tick">{yv}%</text>'
        )

    lines.append(
        f'<rect x="{p1_l}" y="{p1_t}" width="{p1_w}" height="{p1_h}" fill="none" stroke="#222222" stroke-width="1.1"/>'
    )

    slot = p1_w / 4.0
    bw = 28.0
    labels_short = ["A (6h)", "B (12h)", "C (16h)", "D (18h)"]
    for idx, r in enumerate(strats):
        cx = p1_l + slot * (idx + 0.5)
        # Bar 1: Calendar utilization eta (#0072B2)
        h1 = (r.effective_utilization_pct / 105.0) * p1_h
        y1 = p1_t + p1_h - h1
        lines.append(
            f'<rect x="{cx-bw-2:.1f}" y="{y1:.1f}" width="{bw:.1f}" height="{h1:.1f}" fill="#0072B2" rx="2"/>'
        )
        lines.append(
            f'<text x="{cx-bw/2-2:.1f}" y="{y1-5:.1f}" text-anchor="middle" class="val" fill="#004C78">'
            f'{r.effective_utilization_pct:.1f}%</text>'
        )
        # Bar 2: Within-window efficiency eta_win (#009E73)
        h2 = (r.within_window_efficiency_pct / 105.0) * p1_h
        y2 = p1_t + p1_h - h2
        lines.append(
            f'<rect x="{cx+2:.1f}" y="{y2:.1f}" width="{bw:.1f}" height="{h2:.1f}" fill="#009E73" rx="2"/>'
        )
        lines.append(
            f'<text x="{cx+bw/2+2:.1f}" y="{y2-5:.1f}" text-anchor="middle" class="val" fill="#00664B">'
            f'{r.within_window_efficiency_pct:.1f}%</text>'
        )
        lines.append(
            f'<text x="{cx:.1f}" y="{p1_t+p1_h+17}" text-anchor="middle" class="tick">{labels_short[idx]}</text>'
        )

    # Panel A legend
    lines.append(f'<rect x="{p1_l+12}" y="{p1_t+p1_h+34}" width="12" height="10" fill="#0072B2" rx="1.5"/>')
    lines.append(f'<text x="{p1_l+29}" y="{p1_t+p1_h+43}" class="legend">Calendar &#951; (% of 24h)</text>')
    lines.append(f'<rect x="{p1_l+165}" y="{p1_t+p1_h+34}" width="12" height="10" fill="#009E73" rx="1.5"/>')
    lines.append(f'<text x="{p1_l+182}" y="{p1_t+p1_h+43}" class="legend">Within-window &#951;<tspan dy="2.5" font-size="7.5">win</tspan><tspan dy="-2.5"> (% of H)</tspan></text>')

    # ---------- PANEL B (Right): Horizontal Shapley Attribution ----------
    p2_l, p2_t, p2_w, p2_h = 540, 66, 295, 265
    lines.append(
        f'<text x="{p2_l+p2_w/2-18:.1f}" y="48" text-anchor="middle" class="panel-title">'
        '(b) Exact Shapley Attribution of &#916;&#951; (percentage points)</text>'
    )

    x2_max = 48.0

    def px2(val: float) -> float:
        return p2_l + (val / x2_max) * p2_w

    for xv in [0, 10, 20, 30, 40]:
        xx = px2(xv)
        lines.append(
            f'<line x1="{xx:.1f}" y1="{p2_t}" x2="{xx:.1f}" y2="{p2_t+p2_h}" '
            'stroke="#E2E7EC" stroke-dasharray="3,3" stroke-width="1"/>'
        )
        lines.append(
            f'<text x="{xx:.1f}" y="{p2_t+p2_h+17}" text-anchor="middle" class="tick">+{xv}</text>'
        )

    lines.append(
        f'<rect x="{p2_l}" y="{p2_t}" width="{p2_w}" height="{p2_h}" fill="none" stroke="#222222" stroke-width="1.1"/>'
    )

    factor_meta = [
        ("H", "Window H"),
        ("o", "Eviction o"),
        ("k", "KV Buffer k"),
        ("b", "Batching b"),
    ]
    row_h = p2_h / 4.0
    bh = 20.0
    for idx, (fkey, flabel) in enumerate(factor_meta):
        cy = p2_t + row_h * (idx + 0.5)
        v_ad = sh_ad.contributions_pp[fkey]
        v_bc = sh_bc.contributions_pp[fkey]

        lines.append(
            f'<text x="{p2_l-10}" y="{cy+3.5:.1f}" text-anchor="end" class="axis-label">{flabel}</text>'
        )

        # Top bar: A -> D (+59.39 pp total) in #0072B2
        w_ad = (v_ad / x2_max) * p2_w
        lines.append(
            f'<rect x="{p2_l}" y="{cy-bh-1.5:.1f}" width="{w_ad:.1f}" height="{bh:.1f}" fill="#0072B2" rx="2"/>'
        )
        lines.append(
            f'<text x="{p2_l+w_ad+5:.1f}" y="{cy-bh/2+2:.1f}" class="val" fill="#004C78">+{v_ad:.2f} pp</text>'
        )

        # Bottom bar: B -> C (+29.86 pp total) in #D55E00
        w_bc = (v_bc / x2_max) * p2_w
        lines.append(
            f'<rect x="{p2_l}" y="{cy+1.5:.1f}" width="{w_bc:.1f}" height="{bh:.1f}" fill="#D55E00" rx="2"/>'
        )
        lines.append(
            f'<text x="{p2_l+w_bc+5:.1f}" y="{cy+bh/2+5:.1f}" class="val" fill="#A63F00">+{v_bc:.2f} pp</text>'
        )

    # Panel B legend
    lines.append(f'<rect x="{p2_l-15}" y="{p2_t+p2_h+34}" width="12" height="10" fill="#0072B2" rx="1.5"/>')
    lines.append(f'<text x="{p2_l+2}" y="{p2_t+p2_h+43}" class="legend">A &#8594; D (+59.39 pp)</text>')
    lines.append(f'<rect x="{p2_l+135}" y="{p2_t+p2_h+34}" width="12" height="10" fill="#D55E00" rx="1.5"/>')
    lines.append(f'<text x="{p2_l+152}" y="{p2_t+p2_h+43}" class="legend">B &#8594; C (+29.86 pp)</text>')

    lines.append("</svg>")
    return "\n".join(lines)


def write_all_svg_charts(
    output_dir: str | Path,
    cost: CostParameters = DEFAULT_COST_PARAMS,
) -> tuple[Path, Path]:
    """Write both English vector SVG figures to output_dir."""
    out = Path(output_dir)
    out.mkdir(parents=True, exist_ok=True)
    p1 = out / "fig1_batching_overhead_EN.svg"
    p2 = out / "fig2_strategy_attribution_EN.svg"
    p1.write_text(render_fig1_batching_svg(cost), encoding="utf-8")
    p2.write_text(render_fig2_attribution_svg(cost), encoding="utf-8")
    return p1, p2
