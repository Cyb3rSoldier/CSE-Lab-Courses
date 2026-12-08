"""
clipping.py - clipping algorithms written from scratch (NO graphics library used).

Contains
  * window-to-viewport transformation (3x3 homogeneous matrices)
  * Cohen-Sutherland line clipping   (region code TBRL: T=8, B=4, R=2, L=1)
  * Liang-Barsky line clipping       (parametric p/q tests)
  * Sutherland-Hodgman polygon clipping (stage by stage)
  * line classification helper
Every algorithm can be given a Counter that counts comparisons, divisions and
loop iterations (FR-04).

Counting conventions (state these in the report!)
  comparisons : every scalar  <, >, ==, &, | decision that is actually executed.
                'outcode_comparisons' is the part of it spent computing region
                codes (Cohen-Sutherland only).
  divisions   : every division used to find an intersection / parameter r = q/p.
  iterations  : Cohen-Sutherland: passes of the while loop (= updates + 1);
                Liang-Barsky: boundaries (p,q pairs) processed (max 4).
"""
from dataclasses import dataclass, field
from typing import List, Optional, Tuple

WINDOW = (20, 20, 120, 80)
INSIDE, LEFT, RIGHT, BOTTOM, TOP = 0, 1, 2, 4, 8      # TBRL bits: bit3=T bit2=B bit1=R bit0=L


def fmt_code(c: int) -> str:
    return format(c, "04b")


def clean(v: float) -> float:
    """avoid printing '-0.0'"""
    return 0.0 if v == 0 else v


@dataclass
class Counter:
    comparisons: int = 0
    outcode_comparisons: int = 0
    divisions: int = 0
    iterations: int = 0


# ============================================================================
# 1. Window -> viewport transformation
# ============================================================================
def mat_mul(A, B):
    return [[sum(A[i][k] * B[k][j] for k in range(3)) for j in range(3)] for i in range(3)]


def translation(tx, ty):
    return [[1, 0, tx], [0, 1, ty], [0, 0, 1]]


def scaling(sx, sy):
    return [[sx, 0, 0], [0, sy, 0], [0, 0, 1]]


def window_to_viewport(win, vp):
    """Return (sx, sy, M) with  M = T(xvmin,yvmin) . S(sx,sy) . T(-xmin,-ymin)."""
    xmin, ymin, xmax, ymax = win
    xvmin, yvmin, xvmax, yvmax = vp
    sx = (xvmax - xvmin) / (xmax - xmin)
    sy = (yvmax - yvmin) / (ymax - ymin)
    M = mat_mul(translation(xvmin, yvmin), mat_mul(scaling(sx, sy), translation(-xmin, -ymin)))
    return sx, sy, M


def apply_matrix(M, x, y):
    return (M[0][0] * x + M[0][1] * y + M[0][2], M[1][0] * x + M[1][1] * y + M[1][2])


# ============================================================================
# 2. Cohen-Sutherland
# ============================================================================
def outcode(x, y, win, cnt):
    xmin, ymin, xmax, ymax = win
    code = INSIDE
    cnt.comparisons += 1; cnt.outcode_comparisons += 1
    if x < xmin:
        code |= LEFT
    else:
        cnt.comparisons += 1; cnt.outcode_comparisons += 1
        if x > xmax:
            code |= RIGHT
    cnt.comparisons += 1; cnt.outcode_comparisons += 1
    if y < ymin:
        code |= BOTTOM
    else:
        cnt.comparisons += 1; cnt.outcode_comparisons += 1
        if y > ymax:
            code |= TOP
    return code


@dataclass
class CSResult:
    accepted: bool
    line: Optional[Tuple[float, float, float, float]]
    code1: int                      # INITIAL region code of P1
    code2: int                      # INITIAL region code of P2
    decision: str                   # 'accept' | 'reject' | 'clip'
    updates: int = 0                # number of boundary intersections computed
    steps: list = field(default_factory=list)   # (endpoint, boundary, (x, y), new_code)
    log: list = field(default_factory=list)     # human readable trace


def cohen_sutherland(x1, y1, x2, y2, win=WINDOW, cnt=None) -> CSResult:
    cnt = cnt if cnt is not None else Counter()
    xmin, ymin, xmax, ymax = win
    c1 = outcode(x1, y1, win, cnt)
    c2 = outcode(x2, y2, win, cnt)
    res = CSResult(False, None, c1, c2, "reject")
    res.log.append(f"region codes: P1({x1:g},{y1:g})={fmt_code(c1)}  P2({x2:g},{y2:g})={fmt_code(c2)}")
    while True:
        cnt.iterations += 1
        cnt.comparisons += 1
        if (c1 | c2) == 0:                                   # trivial accept
            res.accepted, res.line = True, (x1, y1, x2, y2)
            res.decision = "accept" if res.updates == 0 else "clip"
            res.log.append(f"OR = 0000 -> {'trivially accept' if res.updates == 0 else 'both ends inside now: accept'}")
            return res
        cnt.comparisons += 1
        if c1 & c2:                                          # trivial reject
            res.log.append(f"AND = {fmt_code(c1 & c2)} != 0000 -> reject")
            return res
        res.log.append(f"OR = {fmt_code(c1 | c2)}, AND = 0000 -> not decidable, clip an outside endpoint")
        cnt.comparisons += 1
        which = 1 if c1 else 2                              # pick an endpoint that is outside
        code = c1 if which == 1 else c2
        # boundary selection order: Top, Bottom, Right, Left.
        # (The dividing denominator is never 0 here: the chosen endpoint is outside this
        #  side while AND==0 guarantees the other endpoint is not.)
        cnt.comparisons += 1
        if code & TOP:
            name = "top"; cnt.divisions += 1
            nx, ny = x1 + (x2 - x1) * (ymax - y1) / (y2 - y1), ymax
        else:
            cnt.comparisons += 1
            if code & BOTTOM:
                name = "bottom"; cnt.divisions += 1
                nx, ny = x1 + (x2 - x1) * (ymin - y1) / (y2 - y1), ymin
            else:
                cnt.comparisons += 1
                if code & RIGHT:
                    name = "right"; cnt.divisions += 1
                    nx, ny = xmax, y1 + (y2 - y1) * (xmax - x1) / (x2 - x1)
                else:
                    name = "left"; cnt.divisions += 1
                    nx, ny = xmin, y1 + (y2 - y1) * (xmin - x1) / (x2 - x1)
        # the coordinate that lies on the boundary is assigned EXACTLY (no rounding drift)
        if which == 1:
            x1, y1 = nx, ny
            c1 = outcode(x1, y1, win, cnt)
            newc = c1
        else:
            x2, y2 = nx, ny
            c2 = outcode(x2, y2, win, cnt)
            newc = c2
        res.updates += 1
        res.steps.append((f"P{which}", name, (nx, ny), newc))
        res.log.append(f"update {res.updates}: P{which} is outside ({fmt_code(code)}) -> intersect with {name} edge "
                       f"-> ({clean(nx):.4f}, {clean(ny):.4f}), new code {fmt_code(newc)}")


# ============================================================================
# 3. Liang-Barsky
# ============================================================================
EDGE_NAMES = ["left", "right", "bottom", "top"]


@dataclass
class LBResult:
    accepted: bool
    line: Optional[Tuple[float, float, float, float]]
    p: list
    q: list
    r: list                         # q/p for every non-parallel boundary (None if p == 0)
    u1: float
    u2: float
    u1_edge: Optional[str]
    u2_edge: Optional[str]
    log: list = field(default_factory=list)


def liang_barsky(x1, y1, x2, y2, win=WINDOW, cnt=None, early_exit=False) -> LBResult:
    """early_exit=False : always evaluates all 4 boundaries (textbook form, constant cost)
       early_exit=True  : stops as soon as p==0,q<0 or u1>u2 is detected."""
    cnt = cnt if cnt is not None else Counter()
    xmin, ymin, xmax, ymax = win
    dx, dy = x2 - x1, y2 - y1
    p = [-dx, dx, -dy, dy]
    q = [x1 - xmin, xmax - x1, y1 - ymin, ymax - y1]
    r = [None] * 4
    u1, u2 = 0.0, 1.0
    e1 = e2 = None
    rejected = False
    log = [f"dx={dx:g}, dy={dy:g}; p=[{', '.join(f'{clean(v):g}' for v in p)}]  q=[{', '.join(f'{clean(v):g}' for v in q)}]  (L,R,B,T)"]
    for i in range(4):
        cnt.iterations += 1
        cnt.comparisons += 1
        if p[i] == 0:
            cnt.comparisons += 1
            if q[i] < 0:
                rejected = True
                log.append(f"{EDGE_NAMES[i]}: p=0 and q={clean(q[i]):g}<0 -> parallel and outside -> reject")
                if early_exit:
                    break
            else:
                log.append(f"{EDGE_NAMES[i]}: p=0, q={clean(q[i]):g}>=0 -> parallel, inside this boundary, no change")
        else:
            r[i] = q[i] / p[i]
            cnt.divisions += 1
            cnt.comparisons += 1
            if p[i] < 0:                                   # entering
                cnt.comparisons += 1
                moved = r[i] > u1
                if moved:
                    u1, e1 = r[i], EDGE_NAMES[i]
                log.append(f"{EDGE_NAMES[i]}: p={clean(p[i]):g}<0 (entering) r={r[i]:.6f} -> u1={u1:.6f}{'  (updated)' if moved else ''}")
            else:                                          # leaving
                cnt.comparisons += 1
                moved = r[i] < u2
                if moved:
                    u2, e2 = r[i], EDGE_NAMES[i]
                log.append(f"{EDGE_NAMES[i]}: p={clean(p[i]):g}>0 (leaving)  r={r[i]:.6f} -> u2={u2:.6f}{'  (updated)' if moved else ''}")
            if early_exit:
                cnt.comparisons += 1
                if u1 > u2:
                    rejected = True
                    log.append(f"u1={u1:.6f} > u2={u2:.6f} -> reject (early exit)")
                    break
    if not early_exit and not rejected:
        cnt.comparisons += 1
        if u1 > u2:
            rejected = True
    if rejected:
        log.append(f"final: u1={u1:.6f}, u2={u2:.6f} -> reject")
        return LBResult(False, None, p, q, r, u1, u2, e1, e2, log)
    # keep original endpoints exactly when u is 0 or 1 (avoids x1+(x2-x1) rounding)
    ax, ay = (x1, y1) if u1 == 0 else (x1 + u1 * dx, y1 + u1 * dy)
    bx, by = (x2, y2) if u2 == 1 else (x1 + u2 * dx, y1 + u2 * dy)
    log.append(f"final: u1={u1:.6f}, u2={u2:.6f} -> ({clean(ax):.4f},{clean(ay):.4f}) to ({clean(bx):.4f},{clean(by):.4f})")
    return LBResult(True, (ax, ay, bx, by), p, q, r, u1, u2, e1, e2, log)


# ============================================================================
# 4. Sutherland-Hodgman
# ============================================================================
def clip_polygon_edge(poly, edge, win=WINDOW, cnt=None):
    """Clip a vertex list against ONE window edge ('left','right','bottom','top')."""
    cnt = cnt if cnt is not None else Counter()
    xmin, ymin, xmax, ymax = win

    def inside(pt):
        cnt.comparisons += 1
        x, y = pt
        return {"left": x >= xmin, "right": x <= xmax, "bottom": y >= ymin, "top": y <= ymax}[edge]

    def intersect(s, e):
        (sx, sy), (ex, ey) = s, e
        cnt.divisions += 1
        if edge in ("left", "right"):
            xb = xmin if edge == "left" else xmax
            return (xb, sy + (ey - sy) * (xb - sx) / (ex - sx))
        yb = ymin if edge == "bottom" else ymax
        return (sx + (ex - sx) * (yb - sy) / (ey - sy), yb)

    out = []
    if not poly:
        return out
    s = poly[-1]
    for e in poly:
        cnt.iterations += 1
        if inside(e):
            if not inside(s):
                out.append(intersect(s, e))          # outside -> inside
            out.append(e)                            # (inside -> inside) or after intersection
        elif inside(s):
            out.append(intersect(s, e))              # inside -> outside
        s = e
    return out


def sutherland_hodgman(poly, win=WINDOW, cnt=None):
    """Return [('input', poly), ('left', ...), ('right', ...), ('bottom', ...), ('top', ...)]."""
    stages = [("input", list(poly))]
    cur = list(poly)
    for edge in ("left", "right", "bottom", "top"):
        cur = clip_polygon_edge(cur, edge, win, cnt)
        stages.append((edge, cur))
    return stages


def overlapping_edges(poly, tol=1e-9):
    """Axis-aligned edge pieces that are traversed twice (the 'bridge' artifact)."""
    n = len(poly)
    edges = [(poly[i], poly[(i + 1) % n]) for i in range(n)]
    out = []
    for i in range(n):
        for j in range(i + 1, n):
            (a, b), (c, d) = edges[i], edges[j]
            if abs(a[1] - b[1]) < tol and abs(c[1] - d[1]) < tol and abs(a[1] - c[1]) < tol:
                lo = max(min(a[0], b[0]), min(c[0], d[0])); hi = min(max(a[0], b[0]), max(c[0], d[0]))
                if hi - lo > tol:
                    out.append((lo, a[1], hi, a[1]))
            elif abs(a[0] - b[0]) < tol and abs(c[0] - d[0]) < tol and abs(a[0] - c[0]) < tol:
                lo = max(min(a[1], b[1]), min(c[1], d[1])); hi = min(max(a[1], b[1]), max(c[1], d[1]))
                if hi - lo > tol:
                    out.append((a[0], lo, a[0], hi))
    return out


# ============================================================================
# 5. Classification (independent of the algorithms' internal flow)
# ============================================================================
def classify_line(line, win=WINDOW):
    """Return (primary_class, [flags])."""
    x1, y1, x2, y2 = line
    xmin, ymin, xmax, ymax = win
    corners = {(xmin, ymin), (xmax, ymin), (xmax, ymax), (xmin, ymax)}
    dummy = Counter()
    c1, c2 = outcode(x1, y1, win, dummy), outcode(x2, y2, win, dummy)
    lb = liang_barsky(x1, y1, x2, y2, win, Counter())
    flags = []
    zero = (x1 == x2 and y1 == y2)
    if not zero and (x1 == x2 or y1 == y2):
        flags.append("parallel to an edge")

    def on_b(x, y):
        return xmin <= x <= xmax and ymin <= y <= ymax and (x in (xmin, xmax) or y in (ymin, ymax))

    if zero:
        return "degenerate (zero-length)", flags + (["on boundary"] if on_b(x1, y1) else [])
    if not lb.accepted:
        if c1 & c2:
            return "outside on the same side", flags
        return "outside without crossing the window", flags
    ax, ay, bx, by = lb.line
    if abs(lb.u1 - lb.u2) < 1e-12:
        if (ax, ay) in corners:
            return "degenerate (corner-touch)", flags + ["touches a corner"]
        return "degenerate (touch)", flags
    if (ax, ay) in corners or (bx, by) in corners:
        flags.append("passes through a corner")
    along = (x1 == x2 and x1 in (xmin, xmax)) or (y1 == y2 and y1 in (ymin, ymax))
    if along:
        return "on the boundary (lies along an edge)", flags
    if lb.u1 == 0 and lb.u2 == 1:
        if on_b(x1, y1) or on_b(x2, y2):
            return "on the boundary (endpoints on edges)", flags
        return "fully inside", flags
    if lb.u1 > 0 and lb.u2 < 1:
        return "crossing two edges", flags
    return "partially inside", flags
