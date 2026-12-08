"""figures.py - matplotlib figures for the report (matplotlib is used ONLY to display results)."""
import math
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Rectangle
import clipping as C
import data as D

XMIN, YMIN, XMAX, YMAX = D.WINDOW
CLASS_COLORS = [("fully inside", "tab:green"), ("on the boundary", "tab:cyan"),
                ("outside on the same side", "tab:gray"), ("outside without crossing", "tab:red"),
                ("partially inside", "tab:blue"), ("crossing two edges", "tab:purple"),
                ("degenerate", "magenta")]


def color_for(primary):
    for key, col in CLASS_COLORS:
        if primary.startswith(key):
            return col
    return "black"


def draw_window(ax):
    ax.add_patch(Rectangle((XMIN, YMIN), XMAX - XMIN, YMAX - YMIN, fill=False, lw=2.2, ec="black", zorder=5))


def draw_region_codes(ax, xl, yl):
    for x in (XMIN, XMAX):
        ax.axvline(x, color="0.75", ls=":", lw=0.9, zorder=0)
    for y in (YMIN, YMAX):
        ax.axhline(y, color="0.75", ls=":", lw=0.9, zorder=0)
    xc = [(xl[0] + XMIN) / 2, (XMIN + XMAX) / 2, (XMAX + xl[1]) / 2]
    yc = [(yl[0] + YMIN) / 2, (YMIN + YMAX) / 2, (YMAX + yl[1]) / 2]
    for i, x in enumerate(xc):
        for j, y in enumerate(yc):
            code = (C.LEFT if i == 0 else C.RIGHT if i == 2 else 0) | (C.BOTTOM if j == 0 else C.TOP if j == 2 else 0)
            ax.text(x, y, C.fmt_code(code), ha="center", va="center", color="0.6", fontsize=9, zorder=0, clip_on=True)


def setup_axes(ax, xl, yl, title):
    ax.set_xlim(*xl); ax.set_ylim(*yl); ax.set_aspect("equal"); ax.grid(alpha=.2)
    ax.set_title(title, fontsize=10); ax.set_xlabel("x"); ax.set_ylabel("y")


def _limits(line, pad=15):
    x1, y1, x2, y2 = line
    xs = [x1, x2, XMIN, XMAX]; ys = [y1, y2, YMIN, YMAX]
    return (min(xs) - pad, max(xs) + pad), (min(ys) - pad, max(ys) + pad)


# ---------------------------------------------------------------- Fig 1
def fig_viewport(path):
    fig, axes = plt.subplots(3, 1, figsize=(7.5, 14))
    items = [("Clipping window (world units)", None, (XMIN, XMAX, YMIN, YMAX)),
             ("Viewport A 800x480   sx=8, sy=8 (no distortion)", D.VIEWPORT_A, (0, 800, 0, 480)),
             ("Viewport B 640x480   sx=6.4, sy=8 (distorted)", D.VIEWPORT_B, (0, 640, 0, 480))]
    for ax, (title, vp, ext) in zip(axes, items):
        M = None if vp is None else C.window_to_viewport(D.WINDOW, vp)[2]
        tf = (lambda x, y: (x, y)) if M is None else (lambda x, y: C.apply_matrix(M, x, y))
        for gx in range(XMIN, XMAX + 1, 10):                         # grid lines
            (a, b), (c, d) = tf(gx, YMIN), tf(gx, YMAX); ax.plot([a, c], [b, d], color="0.8", lw=.7)
        for gy in range(YMIN, YMAX + 1, 10):
            (a, b), (c, d) = tf(XMIN, gy), tf(XMAX, gy); ax.plot([a, c], [b, d], color="0.8", lw=.7)
        pts = [tf(70 + 20 * math.cos(t * math.pi / 50), 50 + 20 * math.sin(t * math.pi / 50)) for t in range(101)]
        ax.plot(*zip(*pts), color="tab:red", lw=2, label="circle r=20 at (70,50)")
        (a, b), (c, d) = tf(40, 30), tf(90, 80)
        ax.plot([a, c], [b, d], color="tab:blue", lw=2, label="45° line")
        cx, cy = tf(70, 50); ax.plot(cx, cy, "ko"); ax.annotate(f"(70,50)→({cx:g},{cy:g})", (cx, cy), textcoords="offset points", xytext=(6, 6), fontsize=8)
        for corner in [(XMIN, YMIN), (XMAX, YMIN), (XMAX, YMAX), (XMIN, YMAX)]:
            px, py = tf(*corner); ax.plot(px, py, "s", color="black", ms=5)
            ax.annotate(f"({px:g},{py:g})", (px, py), textcoords="offset points", xytext=(4, 4), fontsize=7)
        pad_x, pad_y = (ext[1] - ext[0]) * .08, (ext[3] - ext[2]) * .08
        setup_axes(ax, (ext[0] - pad_x, ext[1] + pad_x), (ext[2] - pad_y, ext[3] + pad_y), title)
        ax.legend(fontsize=7, loc="lower right")
    fig.tight_layout(); fig.savefig(path, dpi=150); plt.close(fig)


# ---------------------------------------------------------------- Fig 2
def fig_all_lines(path, classes):
    fig, ax = plt.subplots(figsize=(11, 8.2))
    for lid, ln in D.LINES.items():
        res = C.cohen_sutherland(*ln); col = color_for(classes[lid])
        ax.plot([ln[0], ln[2]], [ln[1], ln[3]], ls="--", color=col, lw=1, alpha=.55)
        ax.text((ln[0] + ln[2]) / 2 + 1, (ln[1] + ln[3]) / 2 + 1, lid, fontsize=7, color="0.2")
        if res.accepted:
            x1, y1, x2, y2 = res.line
            if abs(x1 - x2) < 1e-12 and abs(y1 - y2) < 1e-12:
                ax.plot(x1, y1, "o", color=col, ms=8, zorder=6)
            else:
                ax.plot([x1, x2], [y1, y2], color=col, lw=3, solid_capstyle="round", zorder=4)
    draw_window(ax)
    for key, col in CLASS_COLORS:
        ax.plot([], [], color=col, lw=3, label=key)
    ax.legend(loc="upper left", fontsize=8, ncol=2)
    setup_axes(ax, (-30, 170), (-25, 125), "L1-L25: original (dashed) and clipped (solid) segments, window [20,120]x[20,80]")
    fig.tight_layout(); fig.savefig(path, dpi=150); plt.close(fig)


# ---------------------------------------------------------------- Fig 3 (traces)
def fig_trace(path, lid, cs, lb):
    ln = D.LINES[lid]; xl, yl = _limits(ln)
    fig, axes = plt.subplots(2, 1, figsize=(8, 11.5))
    for ax in axes:
        draw_region_codes(ax, xl, yl); draw_window(ax)
        ax.plot([ln[0], ln[2]], [ln[1], ln[3]], "--", color="0.5", lw=1.2)
    ax = axes[0]
    for k, (pt, (x, y), c) in enumerate([("P1", (ln[0], ln[1]), cs.code1), ("P2", (ln[2], ln[3]), cs.code2)]):
        ax.plot(x, y, "ko"); ax.annotate(f"{pt}({x:g},{y:g}) code {C.fmt_code(c)}", (x, y), textcoords="offset points", xytext=(6, -12 if k else 6), fontsize=8)
    for k, (ep, name, (x, y), nc) in enumerate(cs.steps, 1):
        ax.plot(x, y, "o", color="tab:red", ms=8, zorder=7)
        ax.annotate(f"step {k}: {ep}→{name}\n({x:.3f},{y:.3f}) code {C.fmt_code(nc)}", (x, y), textcoords="offset points",
                    xytext=(10, 10 + 18 * k), fontsize=8, color="tab:red", arrowprops=dict(arrowstyle="-", color="tab:red", lw=.6))
    if cs.accepted:
        ax.plot([cs.line[0], cs.line[2]], [cs.line[1], cs.line[3]], color="tab:green", lw=3.5, zorder=6)
    setup_axes(ax, xl, yl, f"{lid}: Cohen-Sutherland  codes {C.fmt_code(cs.code1)} / {C.fmt_code(cs.code2)} → {cs.decision}, {cs.updates} update(s)")
    ax = axes[1]
    x1, y1, x2, y2 = ln
    for u, edge, tag in [(lb.u1, lb.u1_edge, "u1"), (lb.u2, lb.u2_edge, "u2")]:
        ax.plot(x1 + u * (x2 - x1), y1 + u * (y2 - y1), "o", color="tab:red", ms=8, zorder=7)
        ax.annotate(f"{tag}={u:.4f}" + (f" ({edge})" if edge else " (endpoint)"), (x1 + u * (x2 - x1), y1 + u * (y2 - y1)),
                    textcoords="offset points", xytext=(10, 10 if tag == "u1" else -16), fontsize=8, color="tab:red")
    if lb.accepted:
        ax.plot([lb.line[0], lb.line[2]], [lb.line[1], lb.line[3]], color="tab:green", lw=3.5, zorder=6)
    tab = "edge    p      q      r\n" + "\n".join(
        f"{n:<7}{C.clean(p):>6g} {C.clean(q):>6g} " + ("   -" if r is None else f"{r:>8.4f}")
        for n, p, q, r in zip(C.EDGE_NAMES, lb.p, lb.q, lb.r))
    ax.text(0.02, 0.02, tab, transform=ax.transAxes, family="monospace", fontsize=8, va="bottom",
            bbox=dict(fc="white", ec="0.7"))
    setup_axes(ax, xl, yl, f"{lid}: Liang-Barsky  u1={lb.u1:.4f}, u2={lb.u2:.4f} → {'accept' if lb.accepted else 'reject'}")
    fig.tight_layout(); fig.savefig(path, dpi=150); plt.close(fig)


# ---------------------------------------------------------------- Fig 4 (L10, L25)
def fig_special(path):
    fig, axes = plt.subplots(2, 1, figsize=(8, 11.5))
    # L10
    ax = axes[0]; x1, y1, x2, y2 = D.LINES["L10"]; cs = C.cohen_sutherland(x1, y1, x2, y2)
    xl, yl = (-15, 60), (0, 115)
    draw_region_codes(ax, xl, yl); draw_window(ax)
    ax.plot([-15, 45], [55, 115], ":", color="tab:red", lw=1, label="infinite line y = x + 70 (misses window)")
    ax.plot([x1, x2], [y1, y2], "--", color="0.4", lw=1.5, label="L10")
    ax.plot(x1, y1, "ko"); ax.annotate("P1 (0,70) 0001", (x1, y1), textcoords="offset points", xytext=(5, -14), fontsize=8)
    ax.plot(x2, y2, "ko"); ax.annotate("P2 (30,100) 1000", (x2, y2), textcoords="offset points", xytext=(5, 5), fontsize=8)
    for k, (ep, nm, (x, y), nc) in enumerate(cs.steps, 1):
        ax.plot(x, y, "o", color="tab:red", ms=8)
        ax.annotate(f"update {k}: x=20 → ({x:g},{y:g}), code {C.fmt_code(nc)}\nnow both codes 1000 → AND≠0 → reject",
                    (x, y), textcoords="offset points", xytext=(25, -45), fontsize=8, color="tab:red")
    ax.legend(fontsize=8, loc="lower right")
    setup_axes(ax, xl, yl, "L10: codes 0001 & 1000 → AND = 0000, so NOT trivially rejected")
    # L25
    ax = axes[1]; x1, y1, x2, y2 = D.LINES["L25"]; cs = C.cohen_sutherland(x1, y1, x2, y2); lb = C.liang_barsky(x1, y1, x2, y2)
    xl, yl = (5, 45), (5, 45)
    draw_region_codes(ax, xl, yl); draw_window(ax)
    ax.plot([x1, x2], [y1, y2], "--", color="0.4", lw=1.5)
    ax.plot(x1, y1, "ko"); ax.annotate("P1 (10,30) 0001", (x1, y1), textcoords="offset points", xytext=(5, 5), fontsize=8)
    ax.plot(x2, y2, "ko"); ax.annotate("P2 (30,10) 0100", (x2, y2), textcoords="offset points", xytext=(5, 5), fontsize=8)
    ax.plot(20, 20, "s", color="magenta", ms=11, zorder=8)
    ax.annotate(f"corner (20,20)\nCS: {cs.updates} updates → both ends = (20,20) → accept (point)\nLB: u1 = u2 = {lb.u1:g} → u1 ≤ u2 → accept (point)",
                (20, 20), textcoords="offset points", xytext=(20, 40), fontsize=8, color="magenta",
                arrowprops=dict(arrowstyle="->", color="magenta"))
    setup_axes(ax, xl, yl, "L25: touches the window only at the corner (20,20)")
    fig.tight_layout(); fig.savefig(path, dpi=150); plt.close(fig)


# ---------------------------------------------------------------- Fig 5 (polygons)
def _poly_axes(ax, poly, orig, title, extra=None):
    draw_window(ax)
    ax.add_patch(plt.Polygon(orig, closed=True, fill=False, ls="--", ec="tab:blue", lw=1.2))
    if poly:
        ax.add_patch(plt.Polygon(poly, closed=True, fc="tab:orange", alpha=.25, ec="tab:orange", lw=2.2))
        for i, (x, y) in enumerate(poly):
            ax.plot(x, y, "s", color="tab:orange", ms=5)
            ax.annotate(str(i + 1), (x, y), textcoords="offset points", xytext=(4, 4), fontsize=7)
    else:
        ax.text(70, 50, "∅ (empty)", ha="center", fontsize=12)
    if extra:
        for (a, b, c, d) in extra:
            ax.plot([a, c], [b, d], color="red", lw=4, alpha=.8, zorder=8)
    setup_axes(ax, (-10, 160), (-10, 110), title)


def fig_polygon_stages(path, name, stages):
    fig, axes = plt.subplots(3, 2, figsize=(10, 11))
    orig = stages[0][1]
    for ax, (st, poly) in zip(axes.flat, stages):
        _poly_axes(ax, poly, orig, f"{name}: {'input' if st == 'input' else 'after ' + st.upper() + ' edge'} ({len(poly)} vertices)")
    axes.flat[-1].axis("off")
    fig.tight_layout(); fig.savefig(path, dpi=130); plt.close(fig)


def fig_p2_artifact(path, final, pieces_out):
    fig, axes = plt.subplots(2, 1, figsize=(8, 10))
    bridge = C.overlapping_edges(final)
    _poly_axes(axes[0], final, D.POLYGONS["P2"], "P2 Sutherland-Hodgman output: ONE contour (red = edge traversed twice)", bridge)
    axes[0].annotate("bridge along y = 20:\nedges (50,20)→(90,20) and (110,20)→(30,20) overlap", (70, 20), textcoords="offset points",
                     xytext=(0, 40), ha="center", fontsize=8, color="red", arrowprops=dict(arrowstyle="->", color="red"))
    ax = axes[1]; draw_window(ax)
    ax.add_patch(plt.Polygon(D.POLYGONS["P2"], closed=True, fill=False, ls="--", ec="tab:blue"))
    for pc in D.P2_CONVEX_PIECES:
        ax.add_patch(plt.Polygon(pc, closed=True, fill=False, ls=":", ec="tab:blue", lw=.8))
    for k, poly in enumerate(pieces_out):
        if poly:
            ax.add_patch(plt.Polygon(poly, closed=True, fc="tab:green", alpha=.35, ec="tab:green", lw=2.2))
    setup_axes(ax, (-10, 160), (-10, 110), "Remedy: clip 3 convex pieces separately → 2 clean rectangles (base piece → ∅)")
    fig.tight_layout(); fig.savefig(path, dpi=150); plt.close(fig)


# ---------------------------------------------------------------- Fig 7 (cost)
def fig_cost(path, summary):
    sets = list(summary.keys())
    panels = [("Average comparisons per line", "comparisons",
               [("CS (incl. region-code tests)", "cs", "comparisons"), ("CS (excl. region-code tests)", "cs", "comparisons_excl_codes"),
                ("LB (all 4 edges)", "lb_full", "comparisons"), ("LB (early exit)", "lb_early", "comparisons")]),
              ("Average divisions per line", "divisions", [("CS", "cs", "divisions"), ("LB (all 4 edges)", "lb_full", "divisions"), ("LB (early exit)", "lb_early", "divisions")]),
              ("Average loop iterations per line", "iterations", [("CS (loop passes)", "cs", "iterations"), ("LB (all 4 edges)", "lb_full", "iterations"), ("LB (early exit)", "lb_early", "iterations")])]
    fig, axes = plt.subplots(3, 1, figsize=(8, 11))
    for ax, (title, _, series) in zip(axes, panels):
        w = 0.8 / len(series)
        for k, (label, alg, key) in enumerate(series):
            vals = [summary[s][alg][key] for s in sets]
            bars = ax.bar([i + k * w for i in range(len(sets))], vals, w, label=label)
            for b, v in zip(bars, vals):
                ax.text(b.get_x() + b.get_width() / 2, v, f"{v:.2f}", ha="center", va="bottom", fontsize=7)
        ax.set_xticks([i + 0.4 - w / 2 for i in range(len(sets))]); ax.set_xticklabels(sets); ax.set_title(title); ax.legend(fontsize=7); ax.grid(axis="y", alpha=.3)
    fig.tight_layout(); fig.savefig(path, dpi=150); plt.close(fig)
