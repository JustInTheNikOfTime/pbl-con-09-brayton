"""
Single source of truth: runs Stages 1-3 and writes every number the report and poster quote
to output/results.json, plus cycle sheets for each environment's optimum and a system schematic.
"""
import json
from dataclasses import replace
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch, FancyArrowPatch
from cbc_cycle import Inputs, solve, calibrate_parasitic, cycle_sheet, plot_Ts, BPCU_TEST, JIMO, FSP25
from cbc_sizing import converge, turbomachinery, p1_for_Ns, radiator_area, transport, ENV, PINCH, DT_HP
from cbc_mass import sweep, N_DES, NS_C

cal = calibrate_parasitic()
base = Inputs(f_par=cal["fsp"])


def states(r):
    g = r["gas"]
    return [dict(st=n, T=float(r["T"][n]), p=float(r["p"][n] / 1e6), h=float(g.h(r["T"][n]) / 1e3),
                 s=float(g.s(r["T"][n], r["p"][n]))) for n in range(1, 7)]


def perf(r):
    return {k: float(r[k]) for k in ("m_dot", "W_c", "W_t", "W_par", "W_shaft", "P_e", "Q_in", "Q_rec", "Q_rej",
                                     "eta_cycle", "eta_e", "eta_carnot", "bwr", "PR_t")}


out = {"calibration": cal, "validation": []}
for name, case, pub in [("BPCU 2 kWe ground test", BPCU_TEST, 0.23), ("JIMO 100 kWe", JIMO, 0.217),
                        ("FSP 2025 11.7 kWe", FSP25, 0.17)]:
    r = solve(Inputs(**case, f_par=cal["fsp"]))
    out["validation"].append(dict(name=name, published=pub, cycle=r["eta_cycle"], electrical=r["eta_e"]))
out["radiator_check"] = dict(model_surface=2 * radiator_area(364e3, 556, 399, 2, 200, 0.9, 1.0), published=170.0)
out["properties"] = [dict(M=M, mu=transport(M, 700)[0] * 1e6, k=transport(M, 700)[1], Pr=transport(M, 700)[2])
                     for M in (4.0026, 15, 40, 50, 83.8)]

# initial (Stage 2) design at T1 = 400 K
inp0 = replace(base, p1=round(p1_for_Ns(base, N_DES, NS_C), -4))
inp0, r0, rec0, gc0, _ = converge(inp0)
out["initial"] = dict(T1=400, p1=inp0.p1 / 1e6, perf=perf(r0), states=states(r0),
                      turbo={k: float(v) for k, v in turbomachinery(r0, N_DES).items()},
                      rec=dict(mass=rec0["mass"], area=rec0["A_side"], L=rec0["L"], dp_lp=rec0["dp_hot"],
                               dp_hp=rec0["dp_cold"], Re=rec0["Re_hot"]),
                      gc=dict(mass=gc0["mass"], area=gc0["A_side"], dp=gc0["dp_hot"]),
                      rad={e: radiator_area(r0["Q_rej"], r0["T"][6] - PINCH - DT_HP, r0["T"][1] - PINCH - DT_HP,
                                            *ENV[e][:2]) for e in ENV})

# optimum per environment
T1s, PRs = np.arange(260, 561, 10.0), np.arange(1.5, 3.01, 0.1)
out["optimum"], out["curves"] = {}, {}
for env in ENV:
    res = sweep(base, env, T1s, PRs)
    out["curves"][env] = [(float(t), float(s["total"])) for t, s in res]
    T1o, so = min(res, key=lambda x: x[1]["total"])
    flat = [t for t, s in res if s["total"] <= 1.02 * so["total"]]
    r = so["r"]
    _, _, rec, gc, _ = converge(so["inp"])
    out["optimum"][env] = dict(
        T1=T1o, PR=so["inp"].PR, p1=so["inp"].p1 / 1e6, total=so["total"], spec=so["spec"], A=so["A"],
        mass=so["mass"], perf=perf(r), states=states(r), flat=[min(flat), max(flat)],
        turbo={k: float(v) for k, v in so["tm"].items()},
        rec=dict(mass=rec["mass"], area=rec["A_side"], L=rec["L"], dp_lp=rec["dp_hot"], dp_hp=rec["dp_cold"]),
        gc=dict(mass=gc["mass"], area=gc["A_side"]),
        sides=ENV[env][0], Tsink=ENV[env][1])
    fname = env.lower().replace(" ", "_").replace(".", "")
    cycle_sheet(r, f"Cycle sheet - {env} minimum-mass design (10 kWe He-Xe CBC)", f"output/cycle_sheet_{fname}.csv")
    plot_Ts(r, f"output/Ts_{fname}.png")

out["sensitivity"] = []
for lab, kw, b in [("Baseline", {}, base), ("Optimistic loss (f = 0.04)", {}, replace(base, f_par=cal["optimistic"])),
                   ("Pessimistic loss (2 kWe rig)", {}, replace(base, f_par=cal["bpcu"])),
                   ("Radiator 3.0 kg/m² (advanced)", {"areal": 3.0}, base),
                   ("Radiator 8.8 kg/m² (SP-100)", {"areal": 8.8}, base)]:
    row = dict(case=lab)
    for env in ("Deep space", "Lunar eq. vertical"):
        T1o, so = min(sweep(b, env, T1s, PRs, **kw), key=lambda x: x[1]["total"])
        row[env] = dict(total=so["total"], T1=T1o)
    out["sensitivity"].append(row)

with open("output/results.json", "w", encoding="utf-8") as f:
    json.dump(out, f, indent=1, default=float)
print("wrote output/results.json")

# ---- system schematic
fig, ax = plt.subplots(figsize=(7.2, 4.0), dpi=300)
ax.set_xlim(0, 10); ax.set_ylim(-0.4, 5.6); ax.axis("off")
box = {"Reactor": (0.3, 3.9, "#c0392b"), "Turbine": (3.6, 3.9, "#2c3e50"), "Alternator": (6.9, 3.9, "#8e44ad"),
       "Compressor": (3.6, 0.5, "#2c3e50"), "Recuperator": (6.9, 2.2, "#e67e22"), "Gas cooler": (6.9, 0.5, "#2980b9"),
       "Radiator": (0.3, 0.5, "#16a085")}
W, H = 2.6, 1.0
for name, (x, y, c) in box.items():
    ax.add_patch(FancyBboxPatch((x, y), W, H, boxstyle="round,pad=0.05", fc=c, ec="none", alpha=0.92))
    ax.text(x + W / 2, y + H / 2, name, ha="center", va="center", color="white", fontsize=9, fontweight="bold")


def arrow(p, q, label=None, color="#333", ls="-", lo=(0, 0.13)):
    ax.add_patch(FancyArrowPatch(p, q, arrowstyle="-|>", mutation_scale=11, lw=1.4, color=color, ls=ls))
    if label:
        ax.text((p[0] + q[0]) / 2 + lo[0], (p[1] + q[1]) / 2 + lo[1], label, ha="center", fontsize=7, color=color)


arrow((2.95, 4.4), (3.6, 4.4), "4")
arrow((6.25, 4.6), (6.9, 4.6), "shaft", ls="--")
arrow((4.9, 3.85), (7.6, 3.25), "5", lo=(0.15, 0.15))
arrow((8.2, 2.15), (8.2, 1.55), "6", lo=(0.2, -0.05))
arrow((6.9, 1.0), (6.25, 1.0), "1")
arrow((5.6, 1.55), (6.9, 2.4), "2", lo=(-0.15, 0.1))
arrow((6.9, 2.9), (2.0, 3.85), "3", lo=(0, 0.15))
arrow((4.9, 1.55), (4.9, 3.85), "shaft", ls="--", lo=(0.35, 0))
# NaK loop routed below the boxes: hot supply (gas cooler -> radiator) and cold return
for y, xs, col in [(0.15, (8.6, 1.2), "#c0392b"), (-0.2, (0.8, 9.0), "#2980b9")]:
    x0, x1 = xs
    ax.plot([x0, x0, x1], [0.45, y, y], color=col, lw=1.4)
    arrow((x1, y), (x1, 0.45), color=col)
ax.text(4.9, 0.2, "NaK loop (hot)", ha="center", fontsize=7, color="#c0392b")
ax.text(4.9, -0.15, "NaK loop (cold return)", ha="center", fontsize=7, color="#2980b9")
ax.text(1.6, 1.62, "heat to space / lunar sink", ha="center", fontsize=7, color="#16a085")
ax.text(0.3, 5.25, "He-Xe 40 g/mol, single shaft 75 krpm", ha="left", fontsize=8, color="#333")
fig.tight_layout(); fig.savefig("output/schematic.png"); plt.close(fig)
print("wrote output/schematic.png")
