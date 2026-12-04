"""
Stage 3 - System mass model and minimum-mass optimisation for the 10 kWe He-Xe CBC.
Deep space vs lunar surface. PBL-CON-09, UPES.

Mass estimating relationships (MERs) - every number is from a cited source or flagged as assumed:
  Reactor, shield : power law through Kilopower 4.3 kWt (136 + 148 kg) and 43 kWt (235 + 547 kg)
                    (Mason 2019, NASA/TM-2019-219935). Heat-pipe reactor, not gas-cooled: see limitations.
  TAC + housing   : 12 kWe Barber-Nichols PCU 260 kg = 30 rotating unit + 30 NaK heater + 110 recuperator
                    + 35 gas cooler + ~55 housing/ducts (Mason 2023). Recuperator and gas cooler are sized here
                    and a direct gas-cooled reactor needs no NaK heater, so TAC + housing = 85 kg, scaled with
                    net power^0.7 (assumed exponent).
  Recuperator,
  gas cooler      : physics sizing, Stage 2 (cbc_sizing.size_hx).
  Radiator system : planform area x 5.5 kg/m2 incl. NaK loop, pumps, structure (rule of thumb 5-6 kg/m2;
                    JIMO HRS 5.1 kg/m2, Siamidis 2005; survey 5.9-8.8 kg/m2, El-Genk & Schriener 2025).
  PMAD            : 12 kg/kWe (600 kg at 50 kWe, NASA 2006 lunar gas-cooled Brayton study, Mason 2023).
  Margin          : 20 % (FSP 2008 practice).
"""
import csv
from dataclasses import replace
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from cbc_cycle import Inputs, calibrate_parasitic
from cbc_sizing import converge, radiator_area, turbomachinery, p1_for_Ns, ENV, PINCH, DT_HP

N_DES, NS_C = 75e3, 0.6
B_RX, B_SH = np.log(235 / 136) / np.log(10), np.log(547 / 148) / np.log(10)  # Kilopower power-law exponents
AREAL = 5.5        # kg/m2 radiator system (planform)
PMAD_SPEC = 12.0   # kg/kWe
MARGIN = 0.20
T_RAD_MIN = 300.0  # K, design minimum for the coldest radiator panel, set above the freezing points
                   # of Ti-water heat pipes (273 K) and NaK-78 (261 K)


def system_mass(inp, env, areal=AREAL, t_min=T_RAD_MIN):
    """Converge cycle + heat exchangers, size radiator for env, return mass breakdown [kg]."""
    inp = replace(inp, p1=p1_for_Ns(inp, N_DES, NS_C))  # keep compressor at its best specific speed
    inp, r, rec, gc, _ = converge(inp)
    sides, Ts, _ = ENV[env]
    Th, Tc = r["T"][6] - PINCH - DT_HP, r["T"][1] - PINCH - DT_HP
    if Tc < t_min:
        raise ValueError(f"Radiator cold end {Tc:.0f} K is below the {t_min:.0f} K design minimum "
                         "(heat pipes freeze at 273 K, NaK-78 at 261 K).")
    A = radiator_area(r["Q_rej"], Th, Tc, sides, Ts)
    Qt = r["Q_in"]
    m = {
        "Reactor": 235 * (Qt / 43e3) ** B_RX,
        "Shield": 547 * (Qt / 43e3) ** B_SH,
        "Turbo-alternator-compressor": 85 * (inp.P_e / 12e3) ** 0.7,
        "Recuperator": rec["mass"],
        "Gas cooler": gc["mass"],
        "Radiator system": A * areal,
        "PMAD": PMAD_SPEC * inp.P_e / 1e3,
    }
    m["Margin (20%)"] = MARGIN * sum(m.values())
    total = sum(m.values())
    return dict(mass=m, total=total, spec=total / (inp.P_e / 1e3), A=A, r=r, inp=inp,
                tm=turbomachinery(r, N_DES))


def sweep(base, env, T1s, PRs, **kw):
    """For each T1, pick the PR that minimises total mass. Infeasible points are skipped."""
    best = []
    for T1 in T1s:
        cands = []
        for PR in PRs:
            try:
                cands.append(system_mass(replace(base, T1=T1, PR=PR), env, **kw))
            except ValueError:
                pass  # recuperator inversion, negative net work, or radiator below sink
        if cands:
            best.append((T1, min(cands, key=lambda s: s["total"])))
    return best


if __name__ == "__main__":
    cal = calibrate_parasitic()
    base = Inputs(f_par=cal["fsp"])
    T1s = np.arange(260, 561, 10.0)
    PRs = np.arange(1.5, 3.01, 0.1)

    results = {}
    for env in ENV:
        results[env] = sweep(base, env, T1s, PRs)
        T1o, so = min(results[env], key=lambda x: x[1]["total"])
        print(f"{env:22} optimum T1 {T1o:.0f} K, PR {so['inp'].PR:.1f}: total {so['total']:.0f} kg"
              f" ({so['spec']:.0f} kg/kWe), radiator {so['A']:.1f} m2, eta_e {so['r']['eta_e']:.1%},"
              f" T1/T4 {T1o/base.T4:.3f}")
        flat = [t for t, s in results[env] if s["total"] <= 1.02 * so["total"]]
        print(f"{'':22} within 2% of minimum for T1 = {min(flat):.0f}-{max(flat):.0f} K")

    # sensitivity of the optimum to the two least-certain inputs
    print("\nSensitivity (deep space / lunar vertical optimum total mass, kg)")
    for lab, kw, b in [("baseline", {}, base),
                       ("loss optimistic f=0.04", {}, replace(base, f_par=cal["optimistic"])),
                       ("loss pessimistic (BPCU)", {}, replace(base, f_par=cal["bpcu"])),
                       ("radiator 3.0 kg/m2 (advanced)", {"areal": 3.0}, base),
                       ("radiator 8.8 kg/m2 (SP-100 heritage)", {"areal": 8.8}, base)]:
        out = []
        for env in ("Deep space", "Lunar eq. vertical"):
            T1o, so = min(sweep(b, env, T1s, PRs, **kw), key=lambda x: x[1]["total"])
            out.append(f"{so['total']:5.0f} kg @ T1 {T1o:.0f} K")
        print(f"  {lab:38} {out[0]}  |  {out[1]}")

    # comparison with published systems (kg/kWe), not a validation - different power and technology
    print("\nPublished specific masses for comparison: SP-100 Brayton 150 kg/kWe @ 14 kWe;"
          " Mason 2019 Brayton on 43 kWt ~213-235 kg/kWe @ ~6.5 kWe;"
          " FSP 2008 Stirling ~103 (125 w/ margin) @ 40 kWe; FSP 2025 Brayton ~156 (188 w/ margin) @ ~40 kWe")

    # ---- mass estimate sheet at each environment's optimum
    opt = {env: min(results[env], key=lambda x: x[1]["total"]) for env in ENV}
    comps = list(next(iter(opt.values()))[1]["mass"])
    src = {"Reactor": "Kilopower power law (Mason 2019)", "Shield": "Kilopower power law (Mason 2019)",
           "Turbo-alternator-compressor": "12 kWe PCU minus HXs, ^0.7 (Mason 2023)",
           "Recuperator": "Stage 2 physics sizing", "Gas cooler": "Stage 2 physics sizing",
           "Radiator system": "area x 5.5 kg/m2 (Siamidis 2005; El-Genk 2025)",
           "PMAD": "12 kg/kWe (NASA 2006 lunar study)", "Margin (20%)": "FSP 2008 practice"}
    with open("output/mass_estimate.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["Component"] + [f"{e} [kg]" for e in ENV] + ["Source"])
        for c in comps:
            w.writerow([c] + [f"{opt[e][1]['mass'][c]:.0f}" for e in ENV] + [src[c]])
        w.writerow(["TOTAL"] + [f"{opt[e][1]['total']:.0f}" for e in ENV] + [""])
        w.writerow(["Specific mass [kg/kWe]"] + [f"{opt[e][1]['spec']:.0f}" for e in ENV] + [""])
        w.writerow(["Optimum T1 [K]"] + [f"{opt[e][0]:.0f}" for e in ENV] + [""])
        w.writerow(["Optimum PR"] + [f"{opt[e][1]['inp'].PR:.1f}" for e in ENV] + [""])
        w.writerow(["Radiator planform [m2]"] + [f"{opt[e][1]['A']:.1f}" for e in ENV] + [""])
        w.writerow(["Electrical efficiency"] + [f"{opt[e][1]['r']['eta_e']:.3f}" for e in ENV] + [""])
        w.writerow(["Reactor thermal power [kWt]"] + [f"{opt[e][1]['r']['Q_in']/1e3:.1f}" for e in ENV] + [""])
    print("\nMass breakdown at optimum [kg]")
    print(f"  {'Component':30}" + "".join(f"{e:>22}" for e in ENV))
    for c in comps:
        print(f"  {c:30}" + "".join(f"{opt[e][1]['mass'][c]:22.0f}" for e in ENV))
    print(f"  {'TOTAL':30}" + "".join(f"{opt[e][1]['total']:22.0f}" for e in ENV))

    # ---- key plot: total mass vs compressor inlet temperature
    colors = {"Deep space": "#2c3e50", "Lunar eq. vertical": "#c0392b", "Lunar eq. horizontal": "#e67e22"}
    fig, ax = plt.subplots(figsize=(6.5, 4.2), dpi=300)
    for env, res in results.items():
        T = [t for t, _ in res]; M = [s["total"] for _, s in res]
        T1o, so = opt[env]
        ax.plot(T, M, "-", color=colors[env], lw=2,
                label=f"{env}: min {so['total']:.0f} kg @ T1 = {T1o:.0f} K")
        ax.plot(T1o, so["total"], "o", color=colors[env], ms=7)
    T1_freeze = T_RAD_MIN + PINCH + DT_HP
    ax.axvline(T1_freeze, color="grey", ls=":", lw=1)
    ax.text(T1_freeze + 3, ax.get_ylim()[1] * 0.97, "heat-pipe\nfreeze limit", fontsize=7, color="grey", va="top")
    ax.set_xlabel("Compressor inlet temperature T1 [K]  (T4 = 1150 K)")
    ax.set_ylabel("Total system mass incl. 20% margin [kg]")
    ax.set_title("10 kWe He-Xe Brayton: minimum-mass design point", fontsize=10)
    ax.legend(fontsize=8, loc="upper center"); ax.grid(alpha=0.3)
    fig.tight_layout(); fig.savefig("output/mass_vs_T1.png"); plt.close(fig)

    # ---- stacked breakdown at optimum
    fig, ax = plt.subplots(figsize=(7.5, 4.2), dpi=300)
    bottom = np.zeros(len(ENV))
    palette = ["#34495e", "#7f8c8d", "#16a085", "#27ae60", "#2980b9", "#c0392b", "#8e44ad", "#bdc3c7"]
    for c, col in zip(comps, palette):
        v = np.array([opt[e][1]["mass"][c] for e in ENV])
        ax.bar(list(ENV), v, bottom=bottom, color=col, label=c)
        bottom += v
    for i, e in enumerate(ENV):
        ax.text(i, bottom[i] + 15, f"{opt[e][1]['total']:.0f} kg\n{opt[e][1]['spec']:.0f} kg/kWe",
                ha="center", fontsize=7)
    ax.set_ylabel("Mass [kg]"); ax.set_ylim(0, bottom.max() * 1.15)
    ax.set_title("Mass breakdown at each environment's optimum", fontsize=10)
    h, l = ax.get_legend_handles_labels()
    ax.legend(h[::-1], l[::-1], fontsize=7, loc="upper left", bbox_to_anchor=(1.01, 1)); ax.grid(axis="y", alpha=0.3)
    fig.tight_layout(); fig.savefig("output/mass_breakdown.png"); plt.close(fig)
