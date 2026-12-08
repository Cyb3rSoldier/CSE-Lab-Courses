"""
run_all.py - runs every experiment of the assignment and writes ALL results
(CSV / TXT / PNG) into the 'outputs' folder next to this file.

    python run_all.py            # tables + figures
    python run_all.py --no-plots # tables only (if matplotlib is not installed)
"""
import csv, random, sys, time
from pathlib import Path
import clipping as C
import data as D

OUT = Path(__file__).resolve().parent / "outputs"
OUT.mkdir(exist_ok=True)
PLOTS = "--no-plots" not in sys.argv
F = lambda v, nd=3: f"{C.clean(v):.{nd}f}"
G = lambda v: f"{C.clean(v):g}"


def write_csv(name, header, rows):
    with open(OUT / name, "w", newline="") as fh:
        w = csv.writer(fh); w.writerow(header); w.writerows(rows)


# ------------------------------------------------------------------ Task 1
def task1():
    out = []
    for name, vp in (("A", D.VIEWPORT_A), ("B", D.VIEWPORT_B)):
        sx, sy, M = C.window_to_viewport(D.WINDOW, vp)
        out.append(f"Viewport {name} {vp}:  sx = {sx:g}, sy = {sy:g}")
        out.append("  M = " + str([[round(v, 6) for v in row] for row in M]))
        for lab, pt in (("(xmin,ymin)", (20, 20)), ("(xmax,ymin)", (120, 20)), ("(xmax,ymax)", (120, 80)),
                        ("(xmin,ymax)", (20, 80)), ("centre (70,50)", (70, 50))):
            out.append(f"  {lab:<15} {pt} -> {tuple(round(v, 6) for v in C.apply_matrix(M, *pt))}")
    sx, sy, _ = C.window_to_viewport(D.WINDOW, D.VIEWPORT_B)
    import math
    out.append(f"\nDistortion in B: sx/sy = {sx / sy:g} (x compressed by {100 * (1 - sx / sy):g}%); "
               f"a circle of radius r becomes an ellipse with semi-axes {sx:g}r (x) and {sy:g}r (y); "
               f"a 45-degree line becomes {math.degrees(math.atan2(sy, sx)):.2f} degrees.")
    (OUT / "task1_viewport_mapping.txt").write_text("\n".join(out))
    print("\n".join(out), "\n")


# ------------------------------------------------------------------ Task 2-4
def tasks_2_to_5():
    cs_rows, lb_rows, cl_rows, classes = [], [], [], {}
    max_diff_all, all_agree = 0.0, True
    traces = []
    for lid, ln in D.LINES.items():
        cs = C.cohen_sutherland(*ln); lb = C.liang_barsky(*ln, early_exit=False)
        cl, flags = C.classify_line(ln); classes[lid] = cl
        cl_cs = "-" if not cs.accepted else " to ".join(f"({G(cs.line[i])},{G(cs.line[i+1])})" for i in (0, 2))
        cs_rows.append([lid, *ln, C.fmt_code(cs.code1), C.fmt_code(cs.code2), cs.decision, cs.updates,
                        *( [F(v, 6) for v in cs.line] if cs.accepted else ["", "", "", ""])])
        lb_rows.append([lid, *ln, *[G(v) for pq in zip(lb.p, lb.q) for v in pq], F(lb.u1, 6), F(lb.u2, 6),
                        "accept" if lb.accepted else "reject", *( [F(v, 6) for v in lb.line] if lb.accepted else ["", "", "", ""])])
        agree = (cs.accepted == lb.accepted)
        diff = resid_cs = resid_lb = 0.0
        if agree and cs.accepted:
            diff = max(abs(a - b) for a, b in zip(cs.line, lb.line))
            agree = diff <= D.TOL
            for res, which in ((cs, "cs"), (lb, "lb")):                  # distance to nearest window edge for MOVED endpoints
                worst = 0.0
                for (x, y), (ox, oy) in zip(((res.line[0], res.line[1]), (res.line[2], res.line[3])), ((ln[0], ln[1]), (ln[2], ln[3]))):
                    if (x, y) != (ox, oy):
                        worst = max(worst, min(abs(x - D.WINDOW[0]), abs(x - D.WINDOW[2]), abs(y - D.WINDOW[1]), abs(y - D.WINDOW[3])))
                if which == "cs": resid_cs = worst
                else: resid_lb = worst
        all_agree &= agree; max_diff_all = max(max_diff_all, diff)
        cl_rows.append([lid, cl, "; ".join(flags), cs.decision, "accept" if lb.accepted else "reject", "yes" if agree else "NO",
                        f"{diff:.3e}", f"{resid_cs:.3e}", f"{resid_lb:.3e}"])
    write_csv("task2_cohen_sutherland.csv", ["ID", "x1", "y1", "x2", "y2", "code1", "code2", "decision", "updates", "cx1", "cy1", "cx2", "cy2"], cs_rows)
    write_csv("task3_liang_barsky.csv", ["ID", "x1", "y1", "x2", "y2", "pL", "qL", "pR", "qR", "pB", "qB", "pT", "qT", "u1", "u2", "decision", "cx1", "cy1", "cx2", "cy2"], lb_rows)
    write_csv("task4_classification_agreement.csv", ["ID", "class", "flags", "CS", "LB", "agree(<=1e-6)", "max|CS-LB|", "CS boundary residual", "LB boundary residual"], cl_rows)
    print(f"Agreement of CS and LB on 25 lines within {D.TOL}: {all_agree}   max difference = {max_diff_all:.3e}\n")
    # traces
    for lid in ("L13", "L17", "L19", "L10", "L25"):
        ln = D.LINES[lid]; cs = C.cohen_sutherland(*ln); lb = C.liang_barsky(*ln)
        traces.append(f"===== {lid}: {ln} =====\n-- Cohen-Sutherland\n  " + "\n  ".join(cs.log) + "\n-- Liang-Barsky\n  " + "\n  ".join(lb.log) + "\n")
    (OUT / "task5_traces.txt").write_text("\n".join(traces))
    if PLOTS:
        import figures as FG
        FG.fig_all_lines(OUT / "fig02_all_lines.png", classes)
        for lid in ("L13", "L17", "L19"):
            ln = D.LINES[lid]
            FG.fig_trace(OUT / f"fig03_trace_{lid}.png", lid, C.cohen_sutherland(*ln), C.liang_barsky(*ln))
        FG.fig_special(OUT / "fig04_special_L10_L25.png")


# ------------------------------------------------------------------ Task 6
def task6():
    rows, txt, finals = [], [], {}
    for name, poly in D.POLYGONS.items():
        stages = C.sutherland_hodgman(poly); finals[name] = stages
        txt.append(f"{name}")
        for st, pts in stages:
            s = " -> ".join(f"({G(x)},{G(y)})" for x, y in pts) if pts else "empty"
            txt.append(f"  {st:<7}: {s}"); rows.append([name, st, len(pts), s])
        ov = C.overlapping_edges(stages[-1][1])
        if ov:
            txt.append(f"  !! overlapping (double-traversed) edge pieces in final output: {ov}")
    pieces_out = [C.sutherland_hodgman(pc)[-1][1] for pc in D.P2_CONVEX_PIECES]
    txt.append("\nP2 remedy (convex pieces clipped separately): " + str([[(G(x), G(y)) for x, y in p] for p in pieces_out]))
    (OUT / "task6_polygon_stages.txt").write_text("\n".join(txt)); print("\n".join(txt), "\n")
    write_csv("task6_polygon_stages.csv", ["polygon", "stage", "n_vertices", "vertices"], rows)
    if PLOTS:
        import figures as FG
        for name, stages in finals.items():
            FG.fig_polygon_stages(OUT / f"fig05_{name}_stages.png", name, stages)
        FG.fig_p2_artifact(OUT / "fig06_P2_artifact_and_fix.png", finals["P2"][-1][1], pieces_out)


# ------------------------------------------------------------------ Task 7
def gen_set(rng, spec, n):
    (a, b, c, d) = spec
    return [(rng.uniform(*a), rng.uniform(*b), rng.uniform(*c), rng.uniform(*d)) for _ in range(n)]


def task7():
    rng = random.Random(D.SEED)               # ONE generator, sets drawn in this fixed order
    summary, comp_rows, raw_rows, sum_rows, notes = {}, [], [], [], []
    for sname, spec in D.RANDOM_SETS.items():
        lines = gen_set(rng, spec, D.N_RANDOM)
        tot = {k: dict(comparisons=0, comparisons_excl_codes=0, divisions=0, iterations=0) for k in ("cs", "lb_full", "lb_early")}
        kinds = dict(trivial_accept=0, trivial_reject=0, nontrivial_reject=0, clipped=0)
        mism, maxd = 0, 0.0
        for i, ln in enumerate(lines):
            c1, c2, c3 = C.Counter(), C.Counter(), C.Counter()
            cs = C.cohen_sutherland(*ln, cnt=c1)
            lb = C.liang_barsky(*ln, cnt=c2, early_exit=False)
            le = C.liang_barsky(*ln, cnt=c3, early_exit=True)
            if cs.decision == "accept": kinds["trivial_accept"] += 1
            elif cs.decision == "clip": kinds["clipped"] += 1
            elif cs.updates == 0: kinds["trivial_reject"] += 1
            else: kinds["nontrivial_reject"] += 1
            if cs.accepted != lb.accepted or lb.accepted != le.accepted:
                mism += 1; notes.append(f"{sname} line {i}: accept mismatch CS={cs.accepted} LB={lb.accepted} {ln}")
            elif cs.accepted:
                maxd = max(maxd, max(abs(a - b) for a, b in zip(cs.line, lb.line)))
            for key, cn in (("cs", c1), ("lb_full", c2), ("lb_early", c3)):
                t = tot[key]; t["comparisons"] += cn.comparisons; t["comparisons_excl_codes"] += cn.comparisons - cn.outcode_comparisons
                t["divisions"] += cn.divisions; t["iterations"] += cn.iterations
            raw_rows.append([sname, i, *[f"{v:.6f}" for v in ln], cs.decision, cs.updates, c1.comparisons, c1.outcode_comparisons, c1.divisions, c1.iterations,
                             c2.comparisons, c2.divisions, c2.iterations, c3.comparisons, c3.divisions, c3.iterations, int(lb.accepted)])
        n = len(lines)
        summary[sname] = {k: {m: v / n for m, v in t.items()} for k, t in tot.items()}
        # wall-clock (Python, indicative only)
        for key, fn in (("cs", lambda l: C.cohen_sutherland(*l)), ("lb_full", lambda l: C.liang_barsky(*l)), ("lb_early", lambda l: C.liang_barsky(*l, early_exit=True))):
            t0 = time.perf_counter(); [fn(l) for l in lines]; summary[sname][key]["us_per_line"] = (time.perf_counter() - t0) / n * 1e6
        comp_rows.append([sname] + [f"{100 * v / n:.2f}" for v in kinds.values()] + [mism, f"{maxd:.3e}"])
    names = {"cs": "Cohen-Sutherland", "lb_full": "Liang-Barsky (all 4 edges)", "lb_early": "Liang-Barsky (early exit)"}
    for s, d in summary.items():
        for k, v in d.items():
            sum_rows.append([s, names[k], f"{v['comparisons']:.4f}", f"{v['comparisons_excl_codes']:.4f}", f"{v['divisions']:.4f}", f"{v['iterations']:.4f}", f"{v['us_per_line']:.2f}"])
    write_csv("task7_cost_summary.csv", ["set", "algorithm", "avg_comparisons", "avg_comparisons_excl_region_codes", "avg_divisions", "avg_iterations", "python_us_per_line(indicative)"], sum_rows)
    write_csv("task7_set_composition.csv", ["set", "% trivial accept", "% trivial reject (0 updates)", "% reject after >=1 update", "% accepted after clipping", "CS/LB accept mismatches", "max |CS-LB|"], comp_rows)
    write_csv("task7_raw_counts.csv", ["set", "idx", "x1", "y1", "x2", "y2", "CS_decision", "CS_updates", "CS_cmp_total", "CS_cmp_regioncode", "CS_div", "CS_iter",
                                       "LB_cmp", "LB_div", "LB_iter", "LBearly_cmp", "LBearly_div", "LBearly_iter", "accepted"], raw_rows)
    if notes: (OUT / "task7_mismatch_notes.txt").write_text("\n".join(notes))
    print(f"{'set':<16}{'algorithm':<28}{'cmp':>8}{'cmp-codes':>11}{'div':>8}{'iter':>8}{'us/line':>9}")
    for r in sum_rows: print(f"{r[0]:<16}{r[1]:<28}{r[2]:>8}{r[3]:>11}{r[4]:>8}{r[5]:>8}{r[6]:>9}")
    print("\nset composition:", *[str(r) for r in comp_rows], sep="\n  ")
    if PLOTS:
        import figures as FG
        FG.fig_cost(OUT / "fig07_cost_comparison.png", summary)


if __name__ == "__main__":
    task1(); tasks_2_to_5(); task6(); task7()
    if PLOTS:
        import figures as FG
        FG.fig_viewport(OUT / "fig01_viewport_mapping.png")
    print(f"\nAll results written to: {OUT}")
