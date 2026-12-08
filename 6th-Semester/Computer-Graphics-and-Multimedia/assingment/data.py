"""Given data for CSE 0611327 assignment (Tables 2, 3, 4 and the random-set ranges)."""

# Table 2 -------------------------------------------------------------------
WINDOW = (20, 20, 120, 80)        # (xmin, ymin, xmax, ymax), boundary is INCLUSIVE
VIEWPORT_A = (0, 0, 800, 480)     # (xvmin, yvmin, xvmax, yvmax)  5:3, same as window
VIEWPORT_B = (0, 0, 640, 480)     # 4:3, different aspect ratio

TOL = 1e-6                        # agreement tolerance between the two line clippers
SEED = 20261206                   # documented random seed
N_RANDOM = 10000                  # lines per random set

# Table 3 -------------------------------------------------------------------
LINES = {
    "L1": (30, 30, 100, 70),   "L2": (25, 75, 115, 25),   "L3": (20, 50, 120, 50),
    "L4": (50, 20, 50, 80),    "L5": (0, 10, 15, 60),     "L6": (130, 30, 150, 70),
    "L7": (30, 90, 100, 110),  "L8": (40, 5, 110, 15),    "L9": (-10, 100, 10, 90),
    "L10": (0, 70, 30, 100),   "L11": (110, 0, 140, 30),  "L12": (60, 40, 140, 40),
    "L13": (60, 50, 80, 110),  "L14": (30, 30, 5, 0),     "L15": (0, 30, 140, 70),
    "L16": (70, 0, 70, 100),   "L17": (0, 40, 60, 100),   "L18": (100, 0, 140, 60),
    "L19": (-20, -10, 160, 110), "L20": (20, 10, 20, 90), "L21": (0, 90, 140, 90),
    "L22": (10, 0, 10, 100),   "L23": (60, 50, 60, 50),   "L24": (10, 10, 30, 30),
    "L25": (10, 30, 30, 10),
}

# Table 4 -------------------------------------------------------------------
POLYGONS = {
    "P1": [(10, 40), (70, 100), (130, 40)],
    "P2": [(30, 0), (30, 100), (50, 100), (50, 10), (90, 10), (90, 100), (110, 100), (110, 0)],
    "P3": [(0, 0), (140, 0), (140, 100), (0, 100)],
    "P4": [(130, 10), (150, 10), (140, 40)],
}

# Remedy for the P2 artifact: P2 written as the union of three CONVEX pieces
# (base bar + two arms).  Each piece is clipped on its own.
P2_CONVEX_PIECES = [
    [(30, 0), (110, 0), (110, 10), (30, 10)],      # base
    [(30, 10), (50, 10), (50, 100), (30, 100)],    # left arm
    [(90, 10), (110, 10), (110, 100), (90, 100)],  # right arm
]

# Random line sets: (x1 range, y1 range, x2 range, y2 range), uniform endpoints
RANDOM_SETS = {
    "Mostly inside":   ((15, 125), (15, 85),     (15, 125),  (15, 85)),
    "Mostly outside":  ((-200, 320), (-200, 280), (-200, 320), (-200, 280)),
    "Mostly crossing": ((-60, 20),  (-20, 100),  (120, 200), (-20, 100)),
}
