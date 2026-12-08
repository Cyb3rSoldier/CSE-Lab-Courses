# CSE 0611327 - Line & Polygon Clipping Analysis

All clipping (Cohen-Sutherland, Liang-Barsky, Sutherland-Hodgman) and the window->viewport
transformation are written from scratch in `clipping.py`. matplotlib / OpenGL are used ONLY to display.

## Files
| file | purpose |
|---|---|
| `data.py` | the given data (window, viewports, L1-L25, P1-P4, random-set ranges, seed 20261206) |
| `clipping.py` | the algorithms + counters + line classification (no graphics library) |
| `run_all.py` | runs every task, writes all tables/traces/CSV/figures into `outputs/` |
| `figures.py` | matplotlib figures (called by run_all.py) |
| `opengl_viewer.py` | interactive OpenGL viewer (PyOpenGL + GLUT) |

## Install (Python 3.8+)
    pip install matplotlib PyOpenGL PyOpenGL_accelerate
* Windows: PyOpenGL ships freeglut. If `glutInit` is "undefined", download freeglut.dll (64-bit) and put it next to the scripts.
* Ubuntu/Debian: `sudo apt install freeglut3-dev`      * macOS: GLUT is built in.

## Run
    python run_all.py            # everything -> outputs/   (about 20-40 s)
    python run_all.py --no-plots # tables only
    python opengl_viewer.py      # interactive viewer

## OpenGL viewer keys
`1/2/3` mode (lines / polygons / viewports), `n`,`p` next/prev line or polygon, `a` all lines <-> selected line,
`c` draw CS <-> LB result, `g` region-code guides, `RIGHT`/`LEFT` polygon stage, `f` P2 remedy, `s` screenshot (PNG -> outputs/), `q` quit.

## Counting conventions (quote them in the report)
* comparisons - every scalar test actually executed; `CS_cmp_regioncode` = the part spent computing region codes.
* divisions   - every division used for an intersection (CS) or r = q/p (LB).
* iterations  - CS: while-loop passes (= updates + 1); LB: boundaries processed (max 4).
* Operation counts are NOT timings. `python_us_per_line` is indicative only (pure Python).
* Random sets: ONE generator `random.Random(20261206)`, sets drawn in the order inside, outside, crossing; 10,000 lines each.
