"""
Stage 1 - Recuperated closed Brayton cycle (CBC) design-point model, He-Xe working fluid.
PBL-CON-09, UPES. Steady state, perfect gas (valid within ~1% for He-Xe <= 2 MPa, >= 400 K;
Tournier & El-Genk 2008).

Stations:
  1 compressor inlet   2 compressor exit   3 recuperator cold exit (reactor inlet)
  4 turbine inlet      5 turbine exit      6 recuperator hot exit (radiator inlet)
"""
import csv
from dataclasses import dataclass
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

R_U = 8.314462  # J/(mol K)
M_HE, M_XE = 4.002602, 131.293  # g/mol


@dataclass
class HeXe:
    """Monatomic ideal-gas He-Xe mixture: cp = 5/2 R/M, gamma = 5/3 regardless of composition."""
    M: float = 40.0  # g/mol
    k = 0.4          # (gamma-1)/gamma for a monatomic gas

    @property
    def R(self):  return R_U / (self.M / 1000)          # J/(kg K)
    @property
    def cp(self): return 2.5 * self.R
    @property
    def x_xe(self): return (self.M - M_HE) / (M_XE - M_HE)  # Xe mole fraction

    def h(self, T, T_ref=298.15): return self.cp * (T - T_ref)
    def s(self, T, p, T_ref=298.15, p_ref=101325.0):
        return self.cp * np.log(T / T_ref) - self.R * np.log(p / p_ref)


@dataclass
class Inputs:
    P_e: float = 10e3        # W, net electrical output
    M: float = 40.0          # g/mol He-Xe
    T1: float = 400.0        # K, compressor inlet
    T4: float = 1150.0       # K, turbine inlet (superalloy limit)
    p1: float = 0.5e6        # Pa, compressor inlet pressure
    PR: float = 2.0          # compressor pressure ratio
    eta_c: float = 0.78      # compressor isentropic (measured small-machine range 0.70-0.84)
    eta_t: float = 0.88      # turbine isentropic
    eps: float = 0.95        # recuperator effectiveness
    eta_alt: float = 0.92    # alternator + power conditioning (BRU alternator 0.926)
    f_par: float = 0.04      # bearing + windage loss as fraction of turbine power (assumed, 3-6% range)
    # fractional pressure drops dp/p (total ~5%, Juhasz 2010 "well designed" <= 6%)
    dp_rec_hp: float = 0.010
    dp_heater: float = 0.015
    dp_rec_lp: float = 0.010
    dp_cooler: float = 0.015


def solve(i: Inputs):
    g = HeXe(i.M)
    p = np.zeros(7); T = np.zeros(7)  # index 1..6
    p[1] = i.p1
    p[2] = p[1] * i.PR
    p[3] = p[2] * (1 - i.dp_rec_hp)
    p[4] = p[3] * (1 - i.dp_heater)
    p[6] = p[1] / (1 - i.dp_cooler)
    p[5] = p[6] / (1 - i.dp_rec_lp)
    PR_t = p[4] / p[5]

    T[1], T[4] = i.T1, i.T4
    T[2] = T[1] * (1 + (i.PR ** g.k - 1) / i.eta_c)
    T[5] = T[4] * (1 - i.eta_t * (1 - PR_t ** -g.k))
    if i.eps > 0 and T[5] <= T[2]:
        raise ValueError("Turbine exit colder than compressor exit: recuperator cannot work (PR too high).")
    T[3] = T[2] + i.eps * (T[5] - T[2])
    T[6] = T[5] - (T[3] - T[2])  # recuperator energy balance, equal m*cp both sides

    w_c = g.cp * (T[2] - T[1]); w_t = g.cp * (T[4] - T[5])
    w_par = i.f_par * w_t
    w_net = w_t - w_par - w_c
    if w_net <= 0:
        raise ValueError("Net work <= 0 for these inputs.")
    m = i.P_e / (i.eta_alt * w_net)
    Q_in = m * g.cp * (T[4] - T[3])
    Q_rec = m * g.cp * (T[3] - T[2])
    # windage/bearing heat is carried away by the gas and leaves through the radiator too
    Q_rej = m * g.cp * (T[6] - T[1]) + m * w_par
    out = dict(
        gas=g, T=T, p=p, PR_t=PR_t, m_dot=m,
        W_c=m * w_c, W_t=m * w_t, W_par=m * w_par, W_shaft=m * w_net, P_e=i.P_e,
        Q_in=Q_in, Q_rec=Q_rec, Q_rej=Q_rej,
        eta_cycle=m * w_net / Q_in, eta_e=i.P_e / Q_in,
        eta_carnot=1 - T[1] / T[4], bwr=w_c / w_t,
    )
    # first-law closure: what goes in leaves as shaft work + rejected heat
    assert abs(Q_in - Q_rej - out["W_shaft"]) < 1e-6 * Q_in
    return out


def self_check():
    """Ideal limits must reproduce textbook Brayton results."""
    ideal = dict(eta_c=1, eta_t=1, eps=0, f_par=0, dp_rec_hp=0, dp_heater=0, dp_rec_lp=0, dp_cooler=0)
    r = solve(Inputs(PR=3.0, **ideal))
    assert abs(r["eta_cycle"] - (1 - 3.0 ** -0.4)) < 1e-9, "simple Brayton: eta = 1 - PR^-(g-1)/g"
    # ideal recuperated Brayton: eta = 1 - (T1/T4) * PR^((g-1)/g)
    r = solve(Inputs(PR=2.0, **{**ideal, "eps": 1.0}))
    assert abs(r["eta_cycle"] - (1 - 400 / 1150 * 2.0 ** 0.4)) < 1e-9
    assert abs(HeXe(40).cp - 519.7) < 0.5 and abs(HeXe(40).x_xe - 0.2834) < 1e-3
    print("Self-check passed: ideal Brayton limits, recuperated limit, He-Xe cp/composition.")


def summary(r):
    g = r["gas"]
    return [
        ("He-Xe molar mass", g.M, "g/mol"), ("Xe mole fraction", g.x_xe, "-"),
        ("cp", g.cp, "J/kg-K"), ("Mass flow", r["m_dot"], "kg/s"),
        ("Turbine pressure ratio", r["PR_t"], "-"),
        ("Compressor power", r["W_c"] / 1e3, "kW"), ("Turbine power", r["W_t"] / 1e3, "kW"),
        ("Bearing + windage loss", r["W_par"] / 1e3, "kW"),
        ("Net shaft power", r["W_shaft"] / 1e3, "kW"), ("Electrical output", r["P_e"] / 1e3, "kWe"),
        ("Reactor heat input", r["Q_in"] / 1e3, "kWt"), ("Recuperator duty", r["Q_rec"] / 1e3, "kWt"),
        ("Heat rejected (radiator)", r["Q_rej"] / 1e3, "kWt"),
        ("Cycle efficiency (shaft)", r["eta_cycle"], "-"), ("Electrical efficiency", r["eta_e"], "-"),
        ("Carnot efficiency", r["eta_carnot"], "-"), ("Back-work ratio", r["bwr"], "-"),
    ]


def cycle_sheet(r, title, path):
    g, T, p = r["gas"], r["T"], r["p"]
    names = {1: "Compressor inlet", 2: "Compressor exit", 3: "Reactor inlet (recup. cold exit)",
             4: "Turbine inlet", 5: "Turbine exit", 6: "Radiator inlet (recup. hot exit)"}
    rows = [(n, names[n], T[n], p[n] / 1e6, g.h(T[n]) / 1e3, g.s(T[n], p[n])) for n in range(1, 7)]
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow([title]); w.writerow([])
        w.writerow(["Station", "Location", "T [K]", "p [MPa]", "h [kJ/kg]", "s [J/kg-K]"])
        for row in rows:
            w.writerow([row[0], row[1], f"{row[2]:.1f}", f"{row[3]:.4f}", f"{row[4]:.2f}", f"{row[5]:.2f}"])
        w.writerow([])
        for k, v, u in summary(r):
            w.writerow([k, f"{v:.4g}", u])
    print(f"\n{title}\n{'St':>3} {'Location':34} {'T[K]':>8} {'p[MPa]':>8} {'h[kJ/kg]':>9} {'s[J/kgK]':>9}")
    for row in rows:
        print(f"{row[0]:>3} {row[1]:34} {row[2]:8.1f} {row[3]:8.4f} {row[4]:9.2f} {row[5]:9.2f}")
    for k, v, u in summary(r):
        print(f"  {k:34} {v:10.4g} {u}")


def plot_Ts(r, path, colors=("#e67e22", "#c0392b", "#2980b9", "#2c3e50")):
    """colors = (recuperator, reactor, radiator, points/compression lines)."""
    c_rec, c_rx, c_rad, c_pt = colors
    g, T, p = r["gas"], r["T"], r["p"]
    fig, ax = plt.subplots(figsize=(6.5, 4.8), dpi=300)
    # heat-exchange legs follow (near-)isobars; pressure drop interpolated linearly in T
    legs = {(2, 3): ("Recuperator (2→3 cold, 5→6 hot)", c_rec), (3, 4): ("Reactor heat input", c_rx),
            (5, 6): ("Recuperator (hot side)", c_rec), (6, 1): ("Radiator heat rejection", c_rad)}
    for (a, b), (lab, col) in legs.items():
        Tl = np.linspace(T[a], T[b], 60); pl = np.linspace(p[a], p[b], 60)
        ax.plot(g.s(Tl, pl), Tl, color=col, lw=2, label=lab if a != 5 else None)
    for a, b in [(1, 2), (4, 5)]:  # real compression / expansion shown as straight lines
        ax.plot([g.s(T[a], p[a]), g.s(T[b], p[b])], [T[a], T[b]], "--", color=c_pt, lw=1.4)
    for n in range(1, 7):
        ax.plot(g.s(T[n], p[n]), T[n], "o", color=c_pt, ms=5)
        ax.annotate(str(n), (g.s(T[n], p[n]), T[n]), textcoords="offset points", xytext=(6, 4))
    ax.set_xlabel("Specific entropy s [J/(kg·K)]"); ax.set_ylabel("Temperature T [K]")
    ax.set_title(f"Recuperated CBC, He-Xe {g.M:.0f} g/mol, {r['P_e']/1e3:.0f} kWe")
    ax.legend(fontsize=8, loc="upper left"); ax.grid(alpha=0.3)
    fig.tight_layout(); fig.savefig(path); plt.close(fig)


BPCU_TEST = dict(P_e=2e3, M=83.8, T1=277, T4=1000, PR=1.62, eta_c=0.70, eta_t=0.85, eps=0.96,
                 dp_heater=0.008, dp_rec_hp=0.014, dp_rec_lp=0.004, dp_cooler=0.004)
JIMO = dict(P_e=100e3, T1=411, T4=1150, eta_c=0.80, eta_t=0.90, eps=0.95)  # PR 2.0 assumed
FSP25 = dict(P_e=11.7e3, T1=390, T4=1100)  # our component values; NASA's are not published


def calibrate_parasitic():
    """Lumped loss f_par (bearings, windage, seal leakage, heat leak) - the model has no physics for these.
    Solved so the model reproduces published efficiencies. This is CALIBRATION, not validation.
      BPCU 2 kWe ground test, every input measured: 23 % cycle (Hervol et al. 2003)
      JIMO 100 kWe design: 21.7 % cycle (Mason 2003)
      FSP 2025 gas-cooled Brayton, 11.7 kWe converters: 17 % system (Mason, Dasari, Corbisiero 2025)
    Baseline uses FSP 2025: closest in power and a flight-design value. The BPCU rig (large relative
    heat leak) sets the pessimistic bound; f = 0.04 is the optimistic bound."""
    from scipy.optimize import brentq
    f = lambda case, target, key: brentq(lambda x: solve(Inputs(**case, f_par=x))[key] - target, 0, 0.25)
    return dict(bpcu=f(BPCU_TEST, 0.23, "eta_cycle"), jimo=f(JIMO, 0.217, "eta_cycle"),
                fsp=f(FSP25, 0.17, "eta_e"), optimistic=0.04)


def validate(cal):
    print("\nCalibration of lumped loss f_par (fraction of turbine power)")
    for k, v in cal.items():
        print(f"  {k:12} {v:.3f}")
    print("\nCross-checks (published value -> model with baseline f_par)")
    for name, case, pub in [("BPCU 2 kWe test (meas.)", BPCU_TEST, "23% cycle"),
                            ("JIMO 100 kWe", JIMO, "21.7% cycle"),
                            ("FSP 2025, 11.7 kWe", FSP25, "17% system"),
                            # BRU (Davis 1972): PR 1.9 and eps .95 assumed; published value is a lower bound
                            ("BRU", dict(M=83.8, T1=300, T4=1144, eta_c=0.745, eta_t=0.86, eta_alt=0.926, PR=1.9),
                             ">25% conversion")]:
        r = solve(Inputs(**case, f_par=cal["fsp"]))
        print(f"  {name:24} published {pub:16} model cycle {r['eta_cycle']:.1%}, electrical {r['eta_e']:.1%}")


if __name__ == "__main__":
    self_check()
    cal = calibrate_parasitic()
    base = solve(Inputs(f_par=cal["fsp"]))
    cycle_sheet(base, "Cycle sheet - 10 kWe He-Xe CBC baseline design point", "output/cycle_sheet_baseline.csv")
    plot_Ts(base, "output/Ts_baseline.png")
    validate(cal)
    print("\nEfficiency band at 10 kWe:")
    for k in ("optimistic", "fsp", "bpcu"):
        r = solve(Inputs(f_par=cal[k]))
        print(f"  {k:12} f_par {cal[k]:.3f}: electrical {r['eta_e']:.1%}, heat in {r['Q_in']/1e3:.1f} kWt,"
              f" rejected {r['Q_rej']/1e3:.1f} kWt")
