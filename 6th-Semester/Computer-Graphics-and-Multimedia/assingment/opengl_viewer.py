"""
opengl_viewer.py - interactive OpenGL (PyOpenGL + GLUT) viewer for the assignment.

OpenGL is used ONLY to DISPLAY results.  All clipping is done by clipping.py.
OpenGL's y axis points UP, exactly like the assignment's coordinate system, so no y-flip is needed.

Keys
  1 / 2 / 3     mode: 1 = line clipping, 2 = polygon clipping, 3 = window -> viewport A/B
  n / p         next / previous line (mode 1)  or polygon (mode 2)
  a             mode 1: show ALL lines  <->  only the selected line
  c             mode 1: draw the result of Cohen-Sutherland  <->  Liang-Barsky
  g             toggle region-code guide lines
  RIGHT / LEFT  (or SPACE / BACKSPACE) mode 2: next / previous clipping stage
  f             mode 2: for P2 show the convex-pieces remedy
  s             save screenshot (PNG) into the 'outputs' folder
  ESC or q      quit
"""
import math, os, struct, sys, zlib
from OpenGL.GL import *
from OpenGL.GLUT import *

import clipping as C
import data as D

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "outputs")
os.makedirs(OUT, exist_ok=True)

XMIN, YMIN, XMAX, YMAX = D.WINDOW
LINE_IDS = list(D.LINES)
POLY_IDS = list(D.POLYGONS)
STAGES = ["input", "left", "right", "bottom", "top"]

# ------------------------------------------------------------------ state
S = dict(mode=1, line=12, show_all=True, algo="CS", poly=0, stage=4, guides=True, fix=False, w=1000, h=750)

CLASS_RGB = [("fully inside", (0.1, 0.6, 0.1)), ("on the boundary", (0.0, 0.6, 0.7)), ("outside on the same side", (0.5, 0.5, 0.5)),
             ("outside without crossing", (0.85, 0.1, 0.1)), ("partially inside", (0.1, 0.3, 0.9)), ("crossing two edges", (0.55, 0.1, 0.7)),
             ("degenerate", (0.9, 0.0, 0.8))]
CLASSES = {lid: C.classify_line(ln)[0] for lid, ln in D.LINES.items()}


def rgb_for(cls):
    for k, c in CLASS_RGB:
        if cls.startswith(k):
            return c
    return (0, 0, 0)


# ------------------------------------------------------------------ drawing helpers
def view(x, y, w, h, l, r, b, t):
    glViewport(int(x), int(y), int(w), int(h))
    glMatrixMode(GL_PROJECTION); glLoadIdentity(); glOrtho(l, r, b, t, -1, 1)
    glMatrixMode(GL_MODELVIEW); glLoadIdentity()


def seg(x1, y1, x2, y2, col=(0, 0, 0), width=1.0, dashed=False):
    glColor3f(*col); glLineWidth(width)
    if dashed:
        glEnable(GL_LINE_STIPPLE); glLineStipple(2, 0x00FF)
    glBegin(GL_LINES); glVertex2f(x1, y1); glVertex2f(x2, y2); glEnd()
    glDisable(GL_LINE_STIPPLE)


def loop(pts, col, width=2.0, mode=GL_LINE_LOOP):
    glColor3f(*col); glLineWidth(width)
    glBegin(mode)
    for x, y in pts:
        glVertex2f(x, y)
    glEnd()


def dots(pts, col, size=7.0):
    glColor3f(*col); glPointSize(size)
    glBegin(GL_POINTS)
    for x, y in pts:
        glVertex2f(x, y)
    glEnd()


def text(x, y, s, col=(0, 0, 0), font=GLUT_BITMAP_HELVETICA_12):
    glColor3f(*col); glRasterPos2f(x, y)
    for ch in s:
        glutBitmapCharacter(font, ord(ch))


def rect(x1, y1, x2, y2, col=(0, 0, 0), width=2.5):
    loop([(x1, y1), (x2, y1), (x2, y2), (x1, y2)], col, width)


def guides(l, r, b, t):
    if not S["guides"]:
        return
    for x in (XMIN, XMAX): seg(x, b, x, t, (0.75, 0.75, 0.75), 1, True)
    for y in (YMIN, YMAX): seg(l, y, r, y, (0.75, 0.75, 0.75), 1, True)
    xc = [(l + XMIN) / 2, (XMIN + XMAX) / 2, (XMAX + r) / 2]; yc = [(b + YMIN) / 2, (YMIN + YMAX) / 2, (YMAX + t) / 2]
    for i, x in enumerate(xc):
        for j, y in enumerate(yc):
            code = (C.LEFT if i == 0 else C.RIGHT if i == 2 else 0) | (C.BOTTOM if j == 0 else C.TOP if j == 2 else 0)
            text(x - 4, y, C.fmt_code(code), (0.6, 0.6, 0.6), GLUT_BITMAP_HELVETICA_10)


def grid(l, r, b, t, step=10):
    for x in range(int(math.ceil(l / step) * step), int(r) + 1, step): seg(x, b, x, t, (0.93, 0.93, 0.93), 1)
    for y in range(int(math.ceil(b / step) * step), int(t) + 1, step): seg(l, y, r, y, (0.93, 0.93, 0.93), 1)


def hud(lines, y0=None):
    w, h = S["w"], S["h"]
    view(0, 0, w, h, 0, w, 0, h)
    y = h - 18 if y0 is None else y0
    for s in lines:
        text(10, y, s); y -= 16


def world_viewport():
    """largest centred 4:3 viewport (so that x and y are drawn with the SAME scale)"""
    w, h = S["w"], S["h"]
    vw = min(w, h * 4 / 3); vh = vw * 3 / 4
    return (w - vw) / 2, (h - vh) / 2, vw, vh


# ------------------------------------------------------------------ mode 1: lines
def draw_lines():
    l, r, b, t = -30, 170, -20, 130
    vx, vy, vw, vh = world_viewport(); view(vx, vy, vw, vh, l, r, b, t)
    grid(l, r, b, t); guides(l, r, b, t); rect(XMIN, YMIN, XMAX, YMAX)
    ids = LINE_IDS if S["show_all"] else [LINE_IDS[S["line"]]]
    for lid in ids:
        ln = D.LINES[lid]; col = rgb_for(CLASSES[lid]); sel = (lid == LINE_IDS[S["line"]])
        seg(*ln, col, 2 if sel else 1, True)
        res = C.cohen_sutherland(*ln) if S["algo"] == "CS" else C.liang_barsky(*ln)
        if res.accepted:
            x1, y1, x2, y2 = res.line
            if abs(x1 - x2) < 1e-12 and abs(y1 - y2) < 1e-12: dots([(x1, y1)], col, 10)
            else: seg(x1, y1, x2, y2, col, 4 if sel else 3)
        text((ln[0] + ln[2]) / 2 + 1, (ln[1] + ln[3]) / 2 + 1, lid, (0.2, 0.2, 0.2), GLUT_BITMAP_HELVETICA_10)
    lid = LINE_IDS[S["line"]]; ln = D.LINES[lid]
    cs = C.cohen_sutherland(*ln); lb = C.liang_barsky(*ln)
    dots([(ln[0], ln[1]), (ln[2], ln[3])], (0, 0, 0), 8)
    fmt = lambda res: "rejected" if not res.accepted else f"({C.clean(res.line[0]):.3f},{C.clean(res.line[1]):.3f}) to ({C.clean(res.line[2]):.3f},{C.clean(res.line[3]):.3f})"
    hud([f"MODE 1 - LINE CLIPPING  (drawn result: {S['algo']})    selected {lid}: {ln[:2]} -> {ln[2:]}   class: {CLASSES[lid]}",
         f"Cohen-Sutherland: codes {C.fmt_code(cs.code1)} / {C.fmt_code(cs.code2)} -> {cs.decision}, {cs.updates} update(s): {fmt(cs)}",
         f"Liang-Barsky    : u1={lb.u1:.4f}, u2={lb.u2:.4f} -> {fmt(lb)}",
         "keys: n/p line | a all/one | c CS/LB | g guides | 2 polygons | 3 viewports | s screenshot | q quit"])


# ------------------------------------------------------------------ mode 2: polygons
def draw_polygons():
    l, r, b, t = -10, 160, -10, 115
    vx, vy, vw, vh = world_viewport(); view(vx, vy, vw, vh, l, r, b, t)
    grid(l, r, b, t); guides(l, r, b, t); rect(XMIN, YMIN, XMAX, YMAX)
    name = POLY_IDS[S["poly"]]; stages = C.sutherland_hodgman(D.POLYGONS[name])
    st, pts = stages[S["stage"]]
    seg_ = D.POLYGONS[name]
    loop(seg_, (0.2, 0.4, 0.9), 1.5)                                    # original (blue)
    msg = ""
    if S["fix"] and name == "P2":
        for pc in D.P2_CONVEX_PIECES:
            out = C.sutherland_hodgman(pc)[S["stage"]][1]
            if out: loop(out, (0.1, 0.65, 0.1), 3); dots(out, (0.1, 0.65, 0.1))
        msg = "REMEDY: 3 convex pieces clipped separately (green) - no bridge"
    elif pts:
        loop(pts, (1.0, 0.5, 0.0), 3); dots(pts, (1.0, 0.5, 0.0))
        for i, (x, y) in enumerate(pts): text(x + 1.5, y + 1.5, str(i + 1), (0, 0, 0), GLUT_BITMAP_HELVETICA_10)
        for (a, b_, c, d) in C.overlapping_edges(pts):                  # artifact highlight
            seg(a, b_, c, d, (1, 0, 0), 7); msg = "RED = edge traversed twice (Sutherland-Hodgman artifact for concave polygon)"
    else:
        msg = "polygon is EMPTY after this stage"
    vs = " -> ".join(f"({C.clean(x):g},{C.clean(y):g})" for x, y in pts) if pts else "empty"
    hud([f"MODE 2 - POLYGON CLIPPING  {name}   stage: {st.upper()}  ({S['stage']}/4)   vertices: {len(pts)}",
         f"vertices: {vs}", msg, "keys: n/p polygon | RIGHT/LEFT stage | f P2 remedy | g guides | 1 lines | 3 viewports | s screenshot"])


# ------------------------------------------------------------------ mode 3: window -> viewports
def draw_viewports():
    w, h = S["w"], S["h"]
    pw, ph = w * 0.45, w * 0.45 * 0.6                                   # 5:3 panels, 0.5625 px per unit for A and B
    panels = [("Window (world)", None, (XMIN, XMAX, YMIN, YMAX), (w * 0.03, h - ph - 100)),
              ("Viewport A 800x480 (sx=8, sy=8)", D.VIEWPORT_A, (0, 800, 0, 480), (w * 0.52, h - ph - 100)),
              ("Viewport B 640x480 (sx=6.4, sy=8)", D.VIEWPORT_B, (0, 640, 0, 480), (w * 0.03, h - 2 * ph - 175))]
    for title, vp, ext, (px, py) in panels:
        scale = pw / (ext[1] - ext[0]) if vp is None else pw / 800.0
        vw, vh = (ext[1] - ext[0]) * scale, (ext[3] - ext[2]) * scale
        view(px, py, vw, vh, *ext[:2], *ext[2:])
        M = None if vp is None else C.window_to_viewport(D.WINDOW, vp)[2]
        tf = (lambda x, y: (x, y)) if M is None else (lambda x, y, M=M: C.apply_matrix(M, x, y))
        glColor3f(1, 1, 1); glBegin(GL_QUADS)
        for (x, y) in [(ext[0], ext[2]), (ext[1], ext[2]), (ext[1], ext[3]), (ext[0], ext[3])]: glVertex2f(x, y)
        glEnd()
        for gx in range(XMIN, XMAX + 1, 10):
            a, b = tf(gx, YMIN); c, d = tf(gx, YMAX); seg(a, b, c, d, (0.85, 0.85, 0.85), 1)
        for gy in range(YMIN, YMAX + 1, 10):
            a, b = tf(XMIN, gy); c, d = tf(XMAX, gy); seg(a, b, c, d, (0.85, 0.85, 0.85), 1)
        for lid in ("L1", "L2", "L13", "L15", "L17", "L19"):                         # clipped lines, mapped
            res = C.cohen_sutherland(*D.LINES[lid])
            if res.accepted:
                a, b = tf(res.line[0], res.line[1]); c, d = tf(res.line[2], res.line[3]); seg(a, b, c, d, rgb_for(CLASSES[lid]), 3)
        circ = [tf(70 + 20 * math.cos(k * math.pi / 50), 50 + 20 * math.sin(k * math.pi / 50)) for k in range(100)]
        loop(circ, (0.85, 0.1, 0.1), 3)                                             # circle -> ellipse in B
        cx, cy = tf(70, 50); dots([(cx, cy)], (0, 0, 0), 8)
        c0 = tf(XMIN, YMIN); c1 = tf(XMAX, YMAX); rect(c0[0], c0[1], c1[0], c1[1], (0, 0, 0), 3)
        view(0, 0, w, h, 0, w, 0, h); text(px, py + vh + 6, title)
    sxB = C.window_to_viewport(D.WINDOW, D.VIEWPORT_B)[0]
    hud(["MODE 3 - WINDOW -> VIEWPORT  (red circle r=20 at (70,50); same lines drawn in all panels)",
         f"A: sx=sy=8 -> circle stays a circle.   B: sx={sxB:g}, sy=8 -> x compressed by 20%: circle becomes an ellipse (x-axis {sxB * 20:g} px, y-axis {8 * 20} px).",
         "keys: 1 lines | 2 polygons | s screenshot | q quit"])
    for k, s in enumerate(["How to read this:",
                           "- Window = 100 x 60 units (5:3).  A = 800 x 480 (5:3): sx = sy = 8.",
                           "- B = 640 x 480 (4:3): sx = 6.4 < sy = 8, so every shape is squeezed",
                           "  horizontally by 6.4/8 = 0.8 (a 45-degree line becomes 51.34 degrees).",
                           "- Fix: uniform scale min(sx,sy)=6.4 with letter-boxing, or change the window."]):
        text(w * 0.52, h * 0.30 - 18 * k, s)
    # (no y flip needed: OpenGL y points up like the assignment)


# ------------------------------------------------------------------ GLUT callbacks
def display():
    glClearColor(1, 1, 1, 1); glClear(GL_COLOR_BUFFER_BIT)
    glEnable(GL_POINT_SMOOTH); glEnable(GL_LINE_SMOOTH); glEnable(GL_BLEND); glBlendFunc(GL_SRC_ALPHA, GL_ONE_MINUS_SRC_ALPHA)
    {1: draw_lines, 2: draw_polygons, 3: draw_viewports}[S["mode"]]()
    glutSwapBuffers()


def reshape(w, h):
    S["w"], S["h"] = max(w, 1), max(h, 1)
    glutPostRedisplay()


def screenshot():
    w, h = S["w"], S["h"]
    glPixelStorei(GL_PACK_ALIGNMENT, 1)
    glReadBuffer(GL_BACK)
    data = glReadPixels(0, 0, w, h, GL_RGB, GL_UNSIGNED_BYTE)
    if not isinstance(data, (bytes, bytearray)):
        data = data.tobytes()
    if S["mode"] == 1:
        tag = f"lines_{LINE_IDS[S['line']] if not S['show_all'] else 'all'}_{S['algo']}"
    elif S["mode"] == 2:
        tag = f"polygon_{POLY_IDS[S['poly']]}_{STAGES[S['stage']]}{'_fix' if S['fix'] else ''}"
    else:
        tag = "viewports_A_B"
    path = os.path.join(OUT, f"opengl_{tag}.png")
    rows = b"".join(b"\x00" + data[(h - 1 - y) * w * 3:(h - y) * w * 3] for y in range(h))     # flip rows

    def chunk(t, d):
        return struct.pack(">I", len(d)) + t + d + struct.pack(">I", zlib.crc32(t + d) & 0xFFFFFFFF)
    png = b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0)) + chunk(b"IDAT", zlib.compress(rows, 9)) + chunk(b"IEND", b"")
    with open(path, "wb") as fh:
        fh.write(png)
    print("saved", path)


def keyboard(key, x, y):
    k = key.decode("latin-1").lower() if isinstance(key, bytes) else key
    if k in ("\x1b", "q"): os._exit(0)
    elif k in "123": S["mode"] = int(k)
    elif k == "n":
        if S["mode"] == 1: S["line"] = (S["line"] + 1) % len(LINE_IDS)
        else: S["poly"] = (S["poly"] + 1) % len(POLY_IDS)
    elif k == "p":
        if S["mode"] == 1: S["line"] = (S["line"] - 1) % len(LINE_IDS)
        else: S["poly"] = (S["poly"] - 1) % len(POLY_IDS)
    elif k == "a": S["show_all"] = not S["show_all"]
    elif k == "c": S["algo"] = "LB" if S["algo"] == "CS" else "CS"
    elif k == "g": S["guides"] = not S["guides"]
    elif k == "f": S["fix"] = not S["fix"]
    elif k == " ": S["stage"] = min(S["stage"] + 1, 4)
    elif k == "\x08" or k == "\x7f": S["stage"] = max(S["stage"] - 1, 0)
    elif k == "s": screenshot()
    glutPostRedisplay()


def special(key, x, y):
    if key == GLUT_KEY_RIGHT: S["stage"] = min(S["stage"] + 1, 4)
    elif key == GLUT_KEY_LEFT: S["stage"] = max(S["stage"] - 1, 0)
    elif key == GLUT_KEY_UP: S["line"] = (S["line"] + 1) % len(LINE_IDS)
    elif key == GLUT_KEY_DOWN: S["line"] = (S["line"] - 1) % len(LINE_IDS)
    glutPostRedisplay()


def main():
    glutInit(sys.argv)
    glutInitDisplayMode(GLUT_DOUBLE | GLUT_RGB)
    glutInitWindowSize(S["w"], S["h"])
    glutCreateWindow(b"CSE 0611327 - Clipping viewer (OpenGL)")
    glutDisplayFunc(display); glutReshapeFunc(reshape); glutKeyboardFunc(keyboard); glutSpecialFunc(special)
    print(__doc__)
    glutMainLoop()


if __name__ == "__main__":
    main()
